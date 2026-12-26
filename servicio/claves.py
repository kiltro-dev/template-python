"""Varias claves de Gemini: cuál se usa y cuáles descansan (BL-1 / R-11).

Ante cualquier fallo se pasa a la siguiente clave y se repite la misma
llamada, hasta que fallen todas. Si el fallo es de la clave (cuota agotada,
429, o clave inválida), además queda en enfriamiento para no golpearla en
cada consulta:

- cuota por minuto: 65 s, la ventana del límite más un margen;
- cuota diaria: 1 hora. Google la repone a medianoche del Pacífico; probar
  cada hora evita depender de zonas horarias y cuesta un intento rechazado;
- clave inválida (o proyecto sin plan gratis): 24 horas, no se arregla sola.

Un fallo del proveedor (sobrecarga 5xx, red, tiempo agotado) no enfría: la
clave sigue sirviendo y la próxima consulta la vuelve a probar.

La cuota se lleva por uso (chat o embeddings), porque cada modelo tiene la
suya; una clave inválida queda fuera para ambos. Todo vive en memoria del
proceso. De una clave solo se anota su posición (1, 2, 3...), nunca su valor.
"""

import threading
import time

from servicio import config, observabilidad

USOS = ("chat", "embeddings")
ENFRIAMIENTO_S = {"cuota_minuto": 65, "cuota_diaria": 3600, "clave_invalida": 86400}
SENAL_CUOTA = ("429", "RESOURCE_EXHAUSTED")
SENAL_CLAVE = (
    "API_KEY_INVALID", "API key not valid", "API key expired", "reported as leaked",
    "PERMISSION_DENIED", "UNAUTHENTICATED",
)
DESCRIPCION = {
    "cuota_minuto": "cuota por minuto agotada en todas las claves",
    "cuota_diaria": "cuota diaria agotada en todas las claves",
    "clave_invalida": "ninguna clave es válida",
}

reloj = time.monotonic
_enfriadas = {}  # (clave, uso) -> (hasta, motivo)
_candado = threading.Lock()


class ClavesAgotadas(Exception):
    """No queda una clave que pueda atender; el mensaje no lleva datos."""

    def __init__(self, uso, motivo):
        super().__init__(f"{uso}: {DESCRIPCION[motivo]}")
        self.motivo = motivo


def clasificar(error):
    """El motivo por el que conviene cambiar de clave, o None si el fallo es otro."""
    mensaje = str(error)
    if any(senal in mensaje for senal in SENAL_CUOTA):
        return "cuota_diaria" if "PerDay" in mensaje else "cuota_minuto"
    if any(senal in mensaje for senal in SENAL_CLAVE):
        return "clave_invalida"
    return None


def _motivo_vigente(clave, uso):
    with _candado:
        hasta, motivo = _enfriadas.get((clave, uso), (0, None))
    return motivo if reloj() < hasta else None


def _enfriar(indice, clave, uso, motivo):
    usos = USOS if motivo == "clave_invalida" else (uso,)
    with _candado:
        for afectado in usos:
            _enfriadas[clave, afectado] = (reloj() + ENFRIAMIENTO_S[motivo], motivo)
    datos = observabilidad.actual()
    if datos is not None:
        datos.setdefault("claves_enfriadas", []).append(
            {"indice": indice, "uso": uso, "motivo": motivo}
        )


def _anotar_fallo(indice, uso, error):
    datos = observabilidad.actual()
    if datos is not None:
        datos.setdefault("claves_fallidas", []).append(
            {"indice": indice, "uso": uso, "error": type(error).__name__}
        )


def rotar(uso, llamar, ultimo_inicio=None):
    """Devuelve llamar(clave) con la primera clave que responda; prueba todas.

    Si fallan todas y alguna por un fallo del proveedor, sale ese fallo; si
    todas estaban agotadas o eran inválidas, ClavesAgotadas. ultimo_inicio (en
    unidades de reloj): pasado ese momento no se empieza otra llamada.
    """
    claves = config.claves_modelo() or (config.clave_modelo(),)  # sin claves, dice cuál falta
    del_proveedor = None
    intentos = 0
    for indice, clave in enumerate(claves, start=1):
        if _motivo_vigente(clave, uso):
            continue
        if intentos and ultimo_inicio is not None and reloj() > ultimo_inicio:
            break
        intentos += 1
        try:
            return llamar(clave)
        except Exception as error:
            motivo = clasificar(error)
            if motivo is None:
                del_proveedor = error
                _anotar_fallo(indice, uso, error)
                continue
            _enfriar(indice, clave, uso, motivo)
    if del_proveedor is not None:
        raise del_proveedor
    motivos = {_motivo_vigente(clave, uso) for clave in claves}
    # Se informa el que antes se recupera.
    motivo = next((m for m in ENFRIAMIENTO_S if m in motivos), "cuota_minuto")
    raise ClavesAgotadas(uso, motivo)


def rotar_sin_enfriar(llamar):
    """Para indexar, que sí puede esperar: prueba todas y, si ninguna puede,
    devuelve el error del proveedor para que quien llama decida si espera."""
    errores = []
    for clave in config.claves_modelo() or (config.clave_modelo(),):
        try:
            return llamar(clave)
        except Exception as error:
            if clasificar(error) is None:
                raise
            errores.append(error)
    # Si alguna clave solo está limitada por minuto, vale la pena esperar por ella.
    raise next((e for e in errores if clasificar(e) == "cuota_minuto"), errores[-1])


def en_enfriamiento():
    """Cuántas de las claves configuradas descansan ahora, para algún uso."""
    return sum(
        any(_motivo_vigente(clave, uso) for uso in USOS) for clave in config.claves_modelo()
    )


def olvidar():
    """Borra los enfriamientos (cada prueba empieza de cero)."""
    with _candado:
        _enfriadas.clear()
