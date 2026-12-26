"""Países donde la demo no llama a Gemini.

Los términos de su API (https://aistudio.google.com/docs/terms) solo permiten
los servicios pagos para usuarios del Espacio Económico Europeo, Suiza y el
Reino Unido, y esta demo usa el plan gratis. A quien llega desde ahí le
contesta el modelo simulado, con un aviso. El país lo pone el proxy.
"""

import contextlib
import contextvars

PAISES_SIN_MODELO_EXTERNO = frozenset(
    # Los 27 de la Unión Europea
    "AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK "
    # Resto del EEE
    "IS LI NO "
    # Territorios de la UE con código de país propio
    "GF GP MQ RE YT MF AX "
    # Suiza y Reino Unido
    "CH GB".split()
)

_restringida = contextvars.ContextVar("region_restringida", default=False)


@contextlib.contextmanager
def visitante(pais):
    """La consulta de un visitante de ese país; sin país, no hay restricción."""
    token = _restringida.set((pais or "").strip().upper() in PAISES_SIN_MODELO_EXTERNO)
    try:
        yield
    finally:
        _restringida.reset(token)


def restringida():
    """¿La consulta en curso debe quedarse sin llamar al proveedor?"""
    return _restringida.get()
