"""Contrato del servicio: qué entra y qué sale (modelos Pydantic)."""

from pydantic import BaseModel, ConfigDict, Field


class Consulta(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    pregunta: str = Field(
        min_length=3,
        max_length=500,
        description="Pregunta del usuario, entre 3 y 500 caracteres.",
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


class CampoInvalido(BaseModel):
    campo: str = Field(description="Campo que no cumple la regla.")
    problema: str = Field(description="Qué regla incumple.")


class ErrorRespuesta(BaseModel):
    codigo: str = Field(description="Código estable del error.")
    mensaje: str = Field(description="Explicación legible del error.")
    campos: list[CampoInvalido] | None = Field(
        default=None, description="Detalle por campo, si aplica."
    )
