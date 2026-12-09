"""Fuente única de verdad: el curso en Markdown, validado con Pydantic.

Cada lección es `corpus/<curso>/NN-<id>.md` con un encabezado YAML
(id, titulo, orden, modulo, resumen, palabras) y el cuerpo en Markdown.
`curso.yaml` declara el título del curso y sus módulos. De estos mismos
archivos salen las lecciones de la API (frontend) y el material del bot
(palabras clave e índice). Cambiar de curso es cambiar CORPUS_DIR.

Si un archivo no cumple, la carga falla nombrando el archivo y el campo,
para que el servicio no arranque con un curso a medias.
"""

import functools
import re
from pathlib import Path

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    StrictStr,
    ValidationError,
)

from servicio import config

SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"
NOMBRE_ARCHIVO = re.compile(r"^(\d{2})-([a-z0-9-]+)\.md$")
PALABRA = r"^[a-z0-9 _-]+$"


class CorpusInvalido(Exception):
    """Un archivo del corpus no cumple el formato."""


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Modulo(Estricto):
    id: StrictStr = Field(pattern=SLUG)
    titulo: StrictStr = Field(min_length=3, max_length=80)


class Metadatos(Estricto):
    """Encabezado de una lección. Strict: `id: 01` o `orden: "2"` fallan."""

    id: StrictStr = Field(pattern=SLUG, max_length=60)
    titulo: StrictStr = Field(min_length=3, max_length=120)
    orden: StrictInt = Field(ge=1, le=99)
    modulo: StrictStr = Field(pattern=SLUG)
    resumen: StrictStr = Field(min_length=20, max_length=400)
    palabras: list[StrictStr] = Field(min_length=1, max_length=12)


class Leccion(Estricto):
    metadatos: Metadatos
    cuerpo: StrictStr = Field(min_length=1)
    archivo: StrictStr

    @property
    def id(self):
        return self.metadatos.id

    @property
    def fuente(self):
        """Nombre con que el bot cita la lección."""
        return f"{self.metadatos.id}.md"

    @property
    def markdown(self):
        """Contenido completo: el título como encabezado y el cuerpo."""
        return f"# {self.metadatos.titulo}\n\n{self.cuerpo}"


class Curso(Estricto):
    id: StrictStr = Field(pattern=SLUG)
    titulo: StrictStr = Field(min_length=3, max_length=80)
    subtitulo: StrictStr = Field(default="", max_length=160)
    descripcion: StrictStr = Field(default="", max_length=600)
    portada: StrictStr | None = Field(default=None, pattern=SLUG)
    modulos: list[Modulo] = Field(min_length=1)
    lecciones: list[Leccion] = Field(default_factory=list)

    def leccion(self, leccion_id):
        return next((l for l in self.lecciones if l.id == leccion_id), None)


def _errores(error):
    return "; ".join(
        f"{'.'.join(str(p) for p in e['loc']) or 'valor'}: {e['msg']}"
        for e in error.errors()
    )


def lineas_fuera_de_codigo(markdown):
    """Las líneas que no están dentro de un bloque ``` (allí # es un comentario)."""
    dentro = False
    for linea in markdown.splitlines():
        if linea.lstrip().startswith("```"):
            dentro = not dentro
            continue
        if not dentro:
            yield linea


def separar_encabezado(texto, archivo):
    """Devuelve (dict del encabezado YAML, cuerpo Markdown)."""
    if not texto.startswith("---\n"):
        raise CorpusInvalido(f"{archivo}: debe empezar con '---'")
    fin = texto.find("\n---\n", 4)
    if fin == -1:
        raise CorpusInvalido(f"{archivo}: falta el '---' que cierra el encabezado")
    try:
        datos = yaml.safe_load(texto[4:fin])
    except yaml.YAMLError as error:
        marca = getattr(error, "problem_mark", None)
        linea = f" (línea {marca.line + 2})" if marca else ""
        raise CorpusInvalido(f"{archivo}: YAML ilegible{linea}") from None
    if not isinstance(datos, dict):
        raise CorpusInvalido(f"{archivo}: el encabezado debe ser un mapa clave: valor")
    return datos, texto[fin + 5:].strip() + "\n"


def leer_leccion(ruta):
    nombre = ruta.name
    coincide = NOMBRE_ARCHIVO.match(nombre)
    if not coincide:
        raise CorpusInvalido(f"{nombre}: el nombre debe ser NN-id.md")
    datos, cuerpo = separar_encabezado(ruta.read_text(encoding="utf-8"), nombre)
    try:
        metadatos = Metadatos.model_validate(datos)
        for palabra in metadatos.palabras:
            if not re.match(PALABRA, palabra):
                raise CorpusInvalido(
                    f"{nombre}: palabras: '{palabra}' debe ir en minúsculas y sin tildes"
                )
    except ValidationError as error:
        raise CorpusInvalido(f"{nombre}: {_errores(error)}") from None
    if metadatos.id != coincide.group(2):
        raise CorpusInvalido(f"{nombre}: el id '{metadatos.id}' no coincide con el nombre")
    if metadatos.orden != int(coincide.group(1)):
        raise CorpusInvalido(f"{nombre}: el orden {metadatos.orden} no coincide con el nombre")
    if any(linea.startswith("# ") for linea in lineas_fuera_de_codigo(cuerpo)):
        raise CorpusInvalido(f"{nombre}: el cuerpo no lleva '# ': el título sale del encabezado")
    return Leccion(metadatos=metadatos, cuerpo=cuerpo, archivo=nombre)


def cargar(directorio):
    """Lee y valida un curso completo desde su carpeta."""
    directorio = Path(directorio)
    manifiesto = directorio / "curso.yaml"
    if not manifiesto.is_file():
        raise CorpusInvalido(f"{directorio}: falta curso.yaml")
    try:
        datos = yaml.safe_load(manifiesto.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        raise CorpusInvalido("curso.yaml: YAML ilegible") from None
    lecciones = [leer_leccion(r) for r in sorted(directorio.glob("*.md"))]
    if not lecciones:
        raise CorpusInvalido(f"{directorio}: no hay lecciones")
    try:
        curso = Curso.model_validate({**(datos or {}), "lecciones": lecciones})
    except ValidationError as error:
        raise CorpusInvalido(f"curso.yaml: {_errores(error)}") from None
    _comprobar_conjunto(curso)
    return curso


def _comprobar_conjunto(curso):
    """Reglas entre archivos: ids y orden únicos, módulos declarados."""
    modulos = {m.id for m in curso.modulos}
    if curso.portada and curso.leccion(curso.portada) is None:
        raise CorpusInvalido(f"curso.yaml: portada: no existe la lección '{curso.portada}'")
    vistos = {}
    for leccion in curso.lecciones:
        m = leccion.metadatos
        if m.modulo not in modulos:
            raise CorpusInvalido(f"{leccion.archivo}: el módulo '{m.modulo}' no está en curso.yaml")
        for clave in (("id", m.id), ("orden", m.orden)):
            if clave in vistos:
                raise CorpusInvalido(
                    f"{leccion.archivo}: {clave[0]} '{clave[1]}' repetido en {vistos[clave]}"
                )
            vistos[clave] = leccion.archivo


@functools.cache
def _cargar_en_cache(directorio):
    return cargar(directorio)


def curso_activo():
    """El curso de CORPUS_DIR, leído una sola vez por proceso."""
    return _cargar_en_cache(str(config.corpus_dir()))
