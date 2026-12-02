"""Contrato del servicio: qué entra y qué sale (modelos Pydantic)."""

from pydantic import BaseModel, Field


class Consulta(BaseModel):
    pregunta: str = Field(
        description="Pregunta del usuario, en lenguaje natural.",
        examples=["¿Qué tamaño de chunk usar?"],
    )


class Respuesta(BaseModel):
    respuesta: str = Field(description="Texto de la respuesta.")
    fuentes: list[str] = Field(
        description="Documentos que la respaldan; vacía si no hay."
    )


class Leccion(BaseModel):
    id: str = Field(description="Identificador de la lección.")
    titulo: str = Field(description="Título de la lección.")
    contenido_md: str = Field(description="Contenido en Markdown crudo.")
