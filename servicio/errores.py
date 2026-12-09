"""Formato único de errores + manejadores (422, 404/405, 503, 500)."""

import logging

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from servicio.config import ConfiguracionIncompleta
from servicio.contratos import ContratoIncumplido
from servicio.rag.recuperar import RecuperacionNoDisponible
from servicio.respaldo import ModeloNoDisponible

logger = logging.getLogger("servicio")

CODIGOS = {404: "no_encontrado", 405: "metodo_no_permitido"}


def error(estado, codigo, mensaje, **extra):
    contenido = {"codigo": codigo, "mensaje": mensaje, **extra}
    return JSONResponse(status_code=estado, content=contenido)


async def entrada_invalida(request, exc):
    campos = []
    for e in exc.errors():
        partes = [p for p in e["loc"][1:] if isinstance(p, str)]
        campos.append(
            {
                "campo": ".".join(partes) or "cuerpo",
                "problema": e["msg"],
            }
        )
    return error(
        422,
        "entrada_invalida",
        "La peticion no cumple el formato esperado.",
        campos=campos,
    )


async def error_http(request, exc):
    codigo = CODIGOS.get(exc.status_code, f"http_{exc.status_code}")
    respuesta = error(exc.status_code, codigo, str(exc.detail))
    respuesta.headers.update(getattr(exc, "headers", None) or {})  # p. ej. Allow en un 405
    return respuesta


async def configuracion_invalida(request, exc):
    return error(503, "configuracion_invalida", f"Configuracion invalida: {exc}")


async def modelo_no_disponible(request, exc):
    return error(
        503,
        "modelo_no_disponible",
        f"El modelo no esta disponible: {exc}.",
    )


async def recuperacion_no_disponible(request, exc):
    return error(
        503,
        "recuperacion_no_disponible",
        f"La busqueda en el material no esta disponible: {exc}.",
    )


async def error_interno(request, exc):
    # El mensaje de un contrato es seguro: nombra campos, nunca valores.
    if isinstance(exc, ContratoIncumplido):
        detalle = str(exc)
    else:
        detalle = type(exc).__name__
    logger.error(
        "error interno en %s %s: %s",
        request.method,
        request.url.path,
        detalle,
    )
    return error(500, "error_interno", "Ocurrio un error inesperado.")


def registrar(app):
    app.add_exception_handler(RequestValidationError, entrada_invalida)
    app.add_exception_handler(StarletteHTTPException, error_http)
    app.add_exception_handler(ModeloNoDisponible, modelo_no_disponible)
    app.add_exception_handler(ConfiguracionIncompleta, configuracion_invalida)
    app.add_exception_handler(
        RecuperacionNoDisponible, recuperacion_no_disponible
    )
    app.add_exception_handler(Exception, error_interno)
