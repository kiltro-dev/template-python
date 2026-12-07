"""Capa HTTP: aplicación FastAPI y endpoints (sin lógica de negocio)."""

from typing import Annotated

from fastapi import FastAPI, HTTPException, Path
from fastapi.responses import JSONResponse

from servicio import config, logica, respaldo
from servicio.errores import registrar
from servicio.esquemas import Consulta, ErrorRespuesta, Leccion, Respuesta

app = FastAPI(
    title="ALINEA",
    version="0.2.0",
    description="Tutor con respuestas citadas del material.",
)
registrar(app)

ERRORES = {
    404: {"model": ErrorRespuesta, "description": "El recurso no existe."},
    422: {"model": ErrorRespuesta, "description": "Entrada invalida."},
}


@app.get("/salud", tags=["sistema"], summary="Comprobar el servicio")
def salud():
    modelo = "configurado" if config.modelo_configurado() else "sin clave"
    datos = {"entorno": config.entorno(), "modelo": modelo}
    try:
        activo = respaldo.elegir_modelo().nombre
    except respaldo.ModeloNoDisponible as error:
        datos |= {
            "estado": "error",
            "modelo_activo": "ninguno",
            "motivo": str(error),
        }
        return JSONResponse(datos, status_code=503)
    return {"estado": "ok", "modelo_activo": activo, **datos}


@app.post(
    "/consultas",
    response_model=Respuesta,
    tags=["consultas"],
    summary="Consultar el material",
    responses={422: ERRORES[422]},
)
def consultar(consulta: Consulta):
    """Devuelve la respuesta y los documentos que la respaldan."""
    texto, fuentes = logica.responder(consulta.pregunta)
    return Respuesta(respuesta=texto, fuentes=fuentes)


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
