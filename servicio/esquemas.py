"""Contrato del servicio: qué entra y qué sale (modelos Pydantic)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from servicio.conversacion import FORMATO_SESION


class Consulta(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    pregunta: str = Field(
        min_length=3,
        max_length=500,
        description="Pregunta del usuario, entre 3 y 500 caracteres.",
        examples=["¿Qué tamaño de chunk usar?"],
    )
    sesion: str | None = Field(
        default=None,
        pattern=FORMATO_SESION.pattern,
        description=(
            "Identifica la conversación (8 a 64 caracteres: letras, números, - y _). "
            "Con ella el servicio recuerda los turnos anteriores; sin ella, no."
        ),
        examples=["a3f9c2d1-77be"],
    )


class Respuesta(BaseModel):
    respuesta: str = Field(description="Texto de la respuesta.")
    fuentes: list[str] = Field(
        description="Documentos que la respaldan; vacía si no hay."
    )
    sugerencia: str | None = Field(
        default=None,
        description="Solo si no hay respuesta y atiende el modelo real: cómo seguir.",
    )
    modelo: str | None = Field(
        default=None, description="Solo si contestó el respaldo: \"respaldo\"."
    )
    aviso: str | None = Field(
        default=None, description="Solo si contestó el respaldo: qué decirle a quien pregunta."
    )
    restantes: int | None = Field(
        default=None, description="Solo con tope por visitante: preguntas que le quedan hoy."
    )


class Interesado(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    nombre: str = Field(min_length=1, max_length=80)
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
    organizacion: str = Field(default="", max_length=120)
    mensaje: str = Field(default="", max_length=1000)
    acepta: Literal[True] = Field(description="Aceptó el aviso de uso de los datos.")
    referencia: str = Field(
        default="", max_length=2000,
        description="Campo trampa: oculto en la página; si viene lleno, es un robot.",
    )


class Leccion(BaseModel):
    id: str = Field(description="Identificador de la lección.")
    titulo: str = Field(description="Título de la lección.")
    contenido_md: str = Field(description="Contenido en Markdown crudo.")


class LeccionResumida(BaseModel):
    id: str = Field(description="Identificador de la lección.")
    titulo: str = Field(description="Título de la lección.")
    orden: int = Field(description="Posición en el curso, desde 1.")
    resumen: str = Field(description="De qué trata, en una o dos frases.")


class Modulo(BaseModel):
    id: str = Field(description="Identificador del módulo.")
    titulo: str = Field(description="Título del módulo.")
    lecciones: list[LeccionResumida] = Field(description="Lecciones en orden.")


class Curso(BaseModel):
    id: str = Field(description="Identificador del curso.")
    titulo: str = Field(description="Título del curso.")
    subtitulo: str = Field(description="Una línea que lo presenta.")
    descripcion: str = Field(description="Para quién es y qué se construye.")
    portada: str = Field(description="Lección que se abre al entrar.")
    modulos: list[Modulo] = Field(description="Módulos en orden.")


class CampoInvalido(BaseModel):
    campo: str = Field(description="Campo que no cumple la regla.")
    problema: str = Field(description="Qué regla incumple.")


class ErrorRespuesta(BaseModel):
    codigo: str = Field(description="Código estable del error.")
    mensaje: str = Field(description="Explicación legible del error.")
    campos: list[CampoInvalido] | None = Field(
        default=None, description="Detalle por campo, si aplica."
    )
