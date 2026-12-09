"""Parte cada lección en trozos con RecursiveCharacterTextSplitter (Bloque 24).

El divisor recursivo respeta párrafos y oraciones antes de cortar a ciegas.
Cada trozo lleva metadatos de fuente (Bloque 26) y un id predecible, para
citar, evaluar y actualizar el índice trozo a trozo (Bloque 25):

    id        "<lección>_c<n>", estable mientras no cambie el texto anterior
    fuente    el archivo que se cita ("chunking.md")
    leccion   el id de la lección

El texto del trozo empieza con el título de la lección: así su vector sabe de
qué trata aunque el párrafo diga "esto" o "aquí".
"""

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

VERSION = "recursivo-v1"
# Elegidos mirando los datos (Bloque 24), con 42 preguntas del curso (32 de
# evaluacion.jsonl y 10 de la ciega) y 10 de fuera, con gemini-embedding-001: 800 -> hit@4 0.98; 1200 -> 1.00 y el hueco entre
# preguntas del curso y de fuera es el doble de ancho.
TAMANO = 1200
SOLAPE = 150


def divisor(tamano=TAMANO, solape=SOLAPE):
    return RecursiveCharacterTextSplitter(chunk_size=tamano, chunk_overlap=solape)


def documentos_de(leccion, tamano=TAMANO, solape=SOLAPE):
    """Los trozos de una lección, con su id y su fuente."""
    titulo = leccion.metadatos.titulo
    metadatos = {"fuente": leccion.fuente, "leccion": leccion.id, "titulo": titulo}
    partes = divisor(tamano, solape).split_text(leccion.cuerpo)
    return [
        Document(
            id=f"{leccion.id}_c{n}",
            page_content=f"{titulo}\n\n{parte}",
            metadata=dict(metadatos),
        )
        for n, parte in enumerate(partes)
    ]


def documentos(curso, tamano=TAMANO, solape=SOLAPE):
    """Todos los trozos del curso, en el orden de las lecciones."""
    return [d for leccion in curso.lecciones for d in documentos_de(leccion, tamano, solape)]
