"""Capa HTTP: aplicación FastAPI y endpoints (sin lógica de negocio)."""

from fastapi import FastAPI

from servicio import logica
from servicio.esquemas import Consulta, Leccion, Respuesta

app = FastAPI(
    title="ALINEA",
    version="0.1.0",
    description="Tutor con respuestas citadas del material.",
)


@app.get("/salud", tags=["sistema"], summary="Comprobar el servicio")
def salud():
    return {"estado": "ok"}


@app.post(
    "/consultas",
    response_model=Respuesta,
    tags=["consultas"],
    summary="Consultar el material",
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
)
def consultar_leccion(leccion_id: str):
    """Devuelve el contenido de la lección en HTML."""
    leccion = logica.obtener_leccion(leccion_id)
    return Leccion(
        id=leccion_id, titulo=leccion["titulo"],
        contenido_md=leccion["md"],
    )
