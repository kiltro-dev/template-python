"""Trazas del servicio: una línea JSON por petición, sin texto del usuario.

Cada petición recibe un trace_id: el de la cabecera X-Request-ID si viene
de la interfaz con un formato válido, o uno nuevo. Mientras se atiende,
las etapas anotan su latencia, y el modelo sus tokens. Al terminar se
escribe una sola línea con todo, y el trace_id vuelve al cliente en la
misma cabecera para poder buscarlo.

Nunca se registran la pregunta, la respuesta, los fragmentos ni claves:
solo conteos, nombres de fuentes, tiempos y costos (RNF-02 de la ficha).

Los nombres de campo siguen las convenciones GenAI de OpenTelemetry
(gen_ai.*) sin depender de su SDK, que aún está en desarrollo.
"""

import contextlib
import contextvars
import json
import logging
import re
import sys
import time
import uuid


logger = logging.getLogger("servicio.traza")

FORMATO_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")

# USD por millón de tokens (nivel pagado). El modelo de chat: de
# https://aistudio.google.com/docs/pricing, consultado el 2026-12-08. El de
# embeddings: del anuncio de Google (developers.googleblog.com, "Gemini
# Embedding now generally available"), consultado el 2026-12-09.
# Cambian: revisar al actualizar.
PRECIOS = {
    "fecha": "2026-12-09",
    "gemini-3.5-flash-lite": {"entrada": 0.30, "salida": 2.50},
    "models/gemini-embedding-001": {"entrada": 0.15, "salida": 0.0},
}

_traza = contextvars.ContextVar("traza", default=None)


class FormatoJSON(logging.Formatter):
    def format(self, registro):
        datos = {
            "ts": self.formatTime(registro, "%Y-%m-%dT%H:%M:%S"),
            "nivel": registro.levelname.lower(),
            "evento": registro.getMessage(),
            **getattr(registro, "datos", {}),
        }
        return json.dumps(datos, ensure_ascii=False)


def configurar():
    """Deja el registrador de trazas escribiendo JSON en stdout (una vez)."""
    if any(getattr(h, "es_traza", False) for h in logger.handlers):
        return
    manejador = logging.StreamHandler(sys.stdout)
    manejador.setFormatter(FormatoJSON())
    manejador.es_traza = True
    logger.addHandler(manejador)
    logger.setLevel(logging.INFO)


def nuevo_id(propuesto=None):
    """Usa el id recibido si tiene buen formato; si no, crea uno."""
    if propuesto and FORMATO_ID.match(propuesto):
        return propuesto
    return uuid.uuid4().hex


@contextlib.contextmanager
def traza(trace_id):
    """Abre la traza de una petición; dentro, medir() y anotar() la llenan."""
    datos = {"trace_id": trace_id, "etapas_ms": {}}
    token = _traza.set(datos)
    try:
        yield datos
    finally:
        _traza.reset(token)


def actual():
    return _traza.get()


def trace_id():
    datos = _traza.get()
    return datos["trace_id"] if datos else None


@contextlib.contextmanager
def medir(etapa):
    """Suma la duración de una etapa a la traza abierta (si la hay)."""
    inicio = time.perf_counter()
    try:
        yield
    finally:
        datos = _traza.get()
        if datos is not None:
            ms = (time.perf_counter() - inicio) * 1000
            etapas = datos["etapas_ms"]
            etapas[etapa] = round(etapas.get(etapa, 0) + ms, 1)


def anotar(**campos):
    """Agrega campos a la traza abierta. Solo conteos y nombres, nunca texto."""
    datos = _traza.get()
    if datos is not None:
        datos.update(campos)


def costo_usd(modelo, entrada=0, salida=0):
    """Costo estimado con la tabla PRECIOS; None si el modelo no está en ella."""
    precio = PRECIOS.get(modelo)
    if precio is None:
        return None
    total = entrada * precio["entrada"] + salida * precio["salida"]
    return round(total / 1_000_000, 8)


def anotar_uso(operacion, modelo, entrada, salida=0, razonamiento=0):
    """Acumula tokens y costo de una llamada al proveedor en la traza."""
    datos = _traza.get()
    if datos is None:
        return
    usos = datos.setdefault("gen_ai", [])
    costo = costo_usd(modelo, entrada, salida + razonamiento)
    usos.append({
        "operation.name": operacion,
        "request.model": modelo,
        "usage.input_tokens": entrada,
        "usage.output_tokens": salida,
        "usage.reasoning_tokens": razonamiento,
        "costo_usd": costo,
    })
    if costo is not None:
        datos["costo_usd"] = round(datos.get("costo_usd", 0) + costo, 8)


def cerrar(ruta, metodo, estado, inicio):
    """Escribe la línea de la petición con lo que se anotó."""
    datos = dict(_traza.get() or {})
    datos.update({
        "http.route": ruta,
        "http.method": metodo,
        "http.status_code": estado,
        "duracion_ms": round((time.perf_counter() - inicio) * 1000, 1),
    })
    nivel = logging.ERROR if estado >= 500 else logging.INFO
    logger.log(nivel, "peticion", extra={"datos": datos})
