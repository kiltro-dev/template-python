"""Eleccion del modelo y su componente de respaldo.

El respaldo cumple el mismo contrato que la pieza real, se activa
solo si alguien lo permite y siempre se ve en /salud. Cuando contesta, la
respuesta lleva un aviso para quien pregunta. También entra en ejecución, si
todas las claves de Gemini se agotan o si el proveedor falla con todas las
claves y todos los modelos de respaldo.
"""

import contextlib
import contextvars

from servicio import claves, config, conversacion, observabilidad, region
from servicio.cadena import SIN_INFORMACION, ModeloSimulado

# Integrado y probado contra Gemini (servicio/rag/cadenas.py, 2026-12-09).
CLIENTE_INTEGRADO = True


class ModeloNoDisponible(Exception):
    """El modelo pedido no puede responder ahora."""


AVISO_SIN_MODELO = (
    "El modelo real no está disponible: esta respuesta la dio el modelo simulado, "
    "que copia pasajes del curso."
)
_CIERRE = "esta respuesta la dio el modelo simulado, que copia el pasaje más relevante de la lección."
AVISO_REGION = "En tu región, esta demo responde con el modelo simulado, que copia pasajes del curso."
AVISOS = {
    "cuota_diaria": f"Se agotó la cuota del modelo por hoy: {_CIERRE}",
    "cuota_minuto": (
        f"El modelo llegó a su límite por ahora: {_CIERRE} "
        "Puedes volver a intentarlo en un minuto."
    ),
    "clave_invalida": f"El modelo no está disponible en este momento: {_CIERRE}",
    "proveedor": (
        f"El modelo no está disponible en este momento: {_CIERRE} "
        "Puedes volver a intentarlo en un rato."
    ),
}


class ProveedorCaido(Exception):
    """Todas las claves y modelos fallaron por el proveedor (no por cuota)."""

    motivo = "proveedor"

_avisos = contextvars.ContextVar("avisos", default=None)


@contextlib.contextmanager
def recoger_avisos():
    """Junta los avisos de respaldo de una consulta."""
    avisos = []
    token = _avisos.set(avisos)
    try:
        yield avisos
    finally:
        _avisos.reset(token)


def avisar(texto):
    avisos = _avisos.get()
    if avisos is not None:
        avisos.append(texto)


class ModeloReal:
    """La pieza real: Gemini por LangChain, con reintentos, timeout y memoria."""

    nombre = "real"

    @staticmethod
    def motivo_no_disponible():
        """Devuelve por que no se puede usar, o None si se puede."""
        if not config.modelo_configurado():
            return "falta GEMINI_API_KEY"
        if not CLIENTE_INTEGRADO:
            return "el cliente de Gemini aun no esta integrado"
        return None

    def generar(self, prompt):
        """El contrato del Módulo 3: un texto entra, un texto sale (sin memoria)."""
        instruccion, _, resto = prompt.partition("Contexto:\n")
        contexto, _, pregunta = resto.partition("\nPregunta:")
        try:
            return self._responder(pregunta.strip(), contexto, None)
        except (claves.ClavesAgotadas, ProveedorCaido) as error:
            self._ceder(error)
            return ModeloSimulado().generar(prompt)

    def responder(self, pregunta, fragmentos, sesion=None):
        """Con memoria: la cadena de LangChain recuerda los turnos de la sesión."""
        from servicio.cadena import formatear_contexto

        try:
            return self._responder(pregunta, formatear_contexto(fragmentos), sesion)
        except (claves.ClavesAgotadas, ProveedorCaido) as error:
            self._ceder(error)
        # El respaldo en ejecución copia un solo pasaje y cita solo ese.
        self.fragmentos_usados = fragmentos[:1]
        texto = fragmentos[0]["texto"] if fragmentos else SIN_INFORMACION
        if sesion:  # que la conversación siga cuando vuelva la cuota
            historial = conversacion.obtener_historial(sesion)
            historial.add_user_message(pregunta)
            historial.add_ai_message(texto)
            conversacion.recortar(historial)
        return texto

    def _ceder(self, error):
        """Deja pasar al respaldo si está permitido; si no, falla a la vista."""
        if not config.respaldo_permitido():
            raise ModeloNoDisponible(str(error)) from None
        self.nombre = "respaldo"
        observabilidad.anotar(motivo_respaldo=str(error))
        avisar(AVISOS[error.motivo])

    def _responder(self, pregunta, contexto, sesion):
        motivo = self.motivo_no_disponible()
        if motivo:
            raise ModeloNoDisponible(motivo)
        if not contexto.strip():
            # Sin material no se llama al modelo: no hay nada que citar.
            return SIN_INFORMACION
        from servicio.rag import cadenas

        try:
            return cadenas.generar(pregunta, contexto, sesion, SIN_INFORMACION)
        except cadenas.ErrorProveedor as error:
            raise ProveedorCaido(str(error)) from None

    @staticmethod
    def instrucciones():
        """Los textos internos que la limpieza de salida no deja salir."""
        from servicio.rag import cadenas

        return [cadenas.INSTRUCCION_SISTEMA, cadenas.INSTRUCCION_SUGERENCIA]

    def sugerir(self, mensaje, curso, titulos, sesion=None):
        """Solo la pieza real conversa cuando no hay material."""
        from servicio.rag import cadenas

        return cadenas.sugerir(mensaje, curso, titulos, sesion)


class ModeloRespaldo(ModeloSimulado):
    """Reemplaza a la pieza real mientras esta incompleta."""

    nombre = "respaldo"

    def generar(self, prompt):
        avisar(AVISO_SIN_MODELO)
        return super().generar(prompt)


class ModeloRegion(ModeloSimulado):
    """Atiende donde no se puede llamar al proveedor; el aviso lo pone logica."""

    nombre = "respaldo"


def elegir_modelo():
    """Devuelve el modelo que atiende ahora, o falla a la vista."""
    if region.restringida():
        return ModeloRegion()
    if config.modelo_pedido() != "real":
        return ModeloSimulado()
    motivo = ModeloReal.motivo_no_disponible()
    if motivo is None:
        return ModeloReal()
    if config.respaldo_permitido():
        return ModeloRespaldo()
    raise ModeloNoDisponible(motivo)
