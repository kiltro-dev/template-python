"""Capa HTTP: aplicación FastAPI y endpoints (sin lógica de negocio)."""

import contextlib
import time
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Request
from fastapi.responses import JSONResponse

from servicio import claves, config, errores, logica, observabilidad, respaldo
from servicio.conversacion import FORMATO_SESION
from servicio.errores import registrar
from servicio.esquemas import (
    Consulta,
    Curso,
    ErrorRespuesta,
    Leccion,
    Respuesta,
)
from servicio.rag import recuperar


@contextlib.asynccontextmanager
async def ciclo_de_vida(app):
    observabilidad.configurar()
    config.recuperacion()  # una configuración inválida no arranca
    yield


app = FastAPI(
    title="Lucerna",
    version="0.3.0",
    description="Lector de cursos con un tutor que responde citando la lección.",
    lifespan=ciclo_de_vida,
)
registrar(app)


@app.middleware("http")
async def trazar(request: Request, call_next):
    """Abre la traza, atiende y escribe una línea JSON con lo medido."""
    inicio = time.perf_counter()
    trace_id = observabilidad.nuevo_id(request.headers.get("x-request-id"))
    with observabilidad.traza(trace_id):
        try:
            respuesta = await call_next(request)
        except Exception as error:
            # El 500 se arma aquí para que también lleve su trace_id.
            respuesta = await errores.error_interno(request, error)
        observabilidad.cerrar(
            _ruta(request), request.method, respuesta.status_code, inicio
        )
    respuesta.headers["X-Request-ID"] = trace_id
    return respuesta


def _ruta(request):
    """La plantilla de la ruta (/lecciones/{leccion_id}), nunca la URL cruda."""
    ruta = request.scope.get("route")
    return getattr(ruta, "path", "sin_ruta")

ERRORES = {
    404: {"model": ErrorRespuesta, "description": "El recurso no existe."},
    422: {"model": ErrorRespuesta, "description": "Entrada invalida."},
    503: {
        "model": ErrorRespuesta,
        "description": "El modelo o la busqueda en el material no estan disponibles.",
    },
}


@app.get(
    "/salud",
    tags=["sistema"],
    summary="Comprobar el servicio",
    responses={
        503: {
            "description": "No hay modelo o busqueda disponible: el cuerpo trae estado error y el motivo."
        }
    },
)
def salud():
    modelo = "configurado" if config.modelo_configurado() else "sin clave"
    modo = config.recuperacion()
    datos = {"entorno": config.entorno(), "modelo": modelo, "recuperacion": modo}
    if config.claves_modelo():  # solo cuántas, nunca sus valores
        datos["claves"] = {
            "configuradas": len(config.claves_modelo()),
            "en_enfriamiento": claves.en_enfriamiento(),
        }
    try:
        activo = respaldo.elegir_modelo().nombre
    except respaldo.ModeloNoDisponible as error:
        datos |= {
            "estado": "error",
            "modelo_activo": "ninguno",
            "motivo": str(error),
        }
        return JSONResponse(datos, status_code=503)
    if modo == "vectorial":
        motivo = recuperar.motivo_no_disponible()
        if motivo and config.respaldo_permitido():
            return {"estado": "ok", "modelo_activo": activo, **datos,
                    "recuperacion_activa": "palabras", "motivo": motivo}
        if motivo:
            datos |= {"estado": "error", "modelo_activo": activo, "motivo": motivo}
            return JSONResponse(datos, status_code=503)
    return {"estado": "ok", "modelo_activo": activo, **datos}


@app.post(
    "/consultas",
    response_model=Respuesta,
    response_model_exclude_none=True,
    tags=["consultas"],
    summary="Consultar el material",
    responses={422: ERRORES[422], 503: ERRORES[503]},
)
def consultar(consulta: Consulta):
    """Devuelve la respuesta y los documentos que la respaldan."""
    return Respuesta(**logica.consultar(consulta.pregunta, consulta.sesion))


@app.delete(
    "/sesiones/{sesion}",
    status_code=204,
    tags=["consultas"],
    summary="Olvidar una conversación",
    responses={422: ERRORES[422]},
)
def olvidar_sesion(
    sesion: Annotated[
        str,
        Path(
            pattern=FORMATO_SESION.pattern,
            description="Identificador de la conversación.",
            examples=["a3f9c2d1-77be"],
        ),
    ],
):
    """Borra lo que el servicio recuerda de esa conversación; si no existe, no hace nada."""
    logica.olvidar(sesion)


@app.get(
    "/curso",
    response_model=Curso,
    tags=["lecciones"],
    summary="Describir el curso",
)
def describir_curso():
    """Título, módulos y lecciones en orden, sin su contenido."""
    return logica.describir_curso()


@app.get(
    "/lecciones/{leccion_id}",
    response_model=Leccion,
    tags=["lecciones"],
    summary="Obtener una lección",
    responses=ERRORES,
)
def consultar_leccion(
    leccion_id: Annotated[
        str,
        Path(
            pattern=r"^[a-z0-9-]+$",
            max_length=60,
            description="Identificador slug en minúsculas.",
            examples=["chunking"],
        ),
    ],
):
    """Devuelve el contenido de la lección en Markdown."""
    leccion = logica.obtener_leccion(leccion_id)
    if leccion is None:
        raise HTTPException(404, f"No existe la lección {leccion_id}.")
    return Leccion(
        id=leccion_id,
        titulo=leccion["titulo"],
        contenido_md=leccion["md"],
    )
