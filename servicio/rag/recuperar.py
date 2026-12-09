"""Recuperación vectorial: embeber la pregunta y buscar en el índice de Chroma.

Devuelve fragmentos con el mismo contrato que la recuperación por
palabras ({"fuente", "texto"}), así la cadena no sabe cuál se usó.
Bajo el umbral no devuelve nada, y la cadena responde que no encuentra
la información en vez de inventar con contexto que no sirve.
"""

from servicio import config, corpus, observabilidad
from servicio.rag import embeddings, indice


class RecuperacionNoDisponible(Exception):
    """El modo vectorial no puede atender: falta clave o índice."""


def motivo_no_disponible():
    """Por qué el modo vectorial no puede atender, o None si puede."""
    if not config.modelo_configurado():
        return "falta GEMINI_API_KEY para embeber la consulta"
    try:
        indice.cargar(corpus.curso_activo())
    except indice.IndiceNoDisponible as error:
        return str(error)
    return None


def buscar(almacen, vector, k):
    """Los k trozos más cercanos con su similitud coseno, de mayor a menor.

    Pese a su nombre, similarity_search_by_vector_with_relevance_scores de
    langchain-chroma devuelve la distancia coseno (0 = idéntico); el índice
    se crea siempre con espacio coseno, así que similitud = 1 - distancia.
    """
    return [
        (doc, 1.0 - distancia)
        for doc, distancia in almacen.similarity_search_by_vector_with_relevance_scores(vector, k=k)
    ]


def vectorial(pregunta):
    motivo = motivo_no_disponible()
    if motivo:
        raise RecuperacionNoDisponible(motivo)
    almacen = indice.cargar(corpus.curso_activo())
    try:
        vector = embeddings.gemini().embed_query(pregunta)
    except Exception as error:
        raise RecuperacionNoDisponible(f"embeddings: {type(error).__name__}") from None
    with observabilidad.medir("buscar"):
        hallados = [
            (doc, similitud)
            for doc, similitud in buscar(almacen, vector, config.top_k())
            if similitud >= config.umbral()
        ]
    observabilidad.anotar(**{
        "gen_ai.retrieval.top_k": config.top_k(),
        "umbral": config.umbral(),
        "similitudes": [round(s, 3) for _, s in hallados],
        "trozos": [d.id for d, _ in hallados],
    })
    return [{"fuente": d.metadata["fuente"], "texto": d.page_content} for d, _ in hallados]
