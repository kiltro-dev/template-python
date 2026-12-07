"""Funcionalidad del servicio, sin nada de HTTP.

Las consultas las resuelve la cadena de `servicio/cadena.py` (Bloque 39)
con el modelo que elige `servicio/respaldo.py` (Bloque 41); aquí quedan
la delegación y las lecciones, simuladas por ahora (H1).
"""

from servicio import cadena, respaldo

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


def responder(pregunta):
    """Devuelve (texto, [fuentes]) para una pregunta en lenguaje natural."""
    return cadena.ejecutar(pregunta, respaldo.elegir_modelo())


def obtener_leccion(leccion_id):
    """Devuelve {titulo, md} o None si la lección no existe."""
    entrada = LECCIONES.get(leccion_id)
    if entrada is None:
        return None
    return {"titulo": entrada["titulo"], "md": entrada["md"]}
