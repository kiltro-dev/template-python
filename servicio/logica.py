"""Funcionalidad del servicio, sin nada de HTTP.

Simulada por ahora (H1): en H2 el cuerpo de `responder` se reemplaza por la
llamada al flujo RAG del Módulo 2, construido con pereza (lazy) para que el
servicio arranque y muestre su documentación sin clave ni red.
"""

MANUAL = [
    {
        "fuente": "chunking.md",
        "palabras": ("chunk",),
        "texto": "Usa chunks de 200 caracteres con solapamiento de 30.",
    },
    {
        "fuente": "embeddings.md",
        "palabras": ("embedding",),
        "texto": "Los embeddings son vectores que capturan el significado.",
    },
]

LECCIONES = {
    "chunking": {
        "titulo": "Chunking: partir texto para RAG",
        "md": (
            "# Chunking\n\n"
            "Usa chunks de 200 caracteres con solapamiento de 30. "
            "Cada chunk lleva su fuente para poder citarla."
        ),
    },
    "embeddings": {
        "titulo": "Embeddings: significado en vectores",
        "md": (
            "# Embeddings\n\n"
            "Los embeddings son vectores que capturan el significado. "
            "Textos parecidos quedan cerca en ese espacio."
        ),
    },
}

VACIA = {"titulo": "sin informacion", "md": ""}


def responder(pregunta):
    """Devuelve (texto, [fuentes]) para una pregunta en lenguaje natural."""
    texto = pregunta.lower()
    for entrada in MANUAL:
        if any(palabra in texto for palabra in entrada["palabras"]):
            return entrada["texto"], [entrada["fuente"]]
    return "No encuentro esa información en el material.", []


def obtener_leccion(leccion_id):
    """Devuelve {titulo, md} de una lección (fuente única simulada)."""
    entrada = LECCIONES.get(leccion_id, VACIA)
    return {"titulo": entrada["titulo"], "md": entrada["md"]}
