"""Pruebas parciales de obtener_leccion: datos simulados, sin dobles."""

from servicio.logica import obtener_leccion


def test_leccion_chunking():
    leccion = obtener_leccion("chunking")
    assert leccion["titulo"] == "Chunking: partir texto para RAG"
    assert leccion["md"].startswith("# Chunking")


def test_leccion_embeddings():
    leccion = obtener_leccion("embeddings")
    assert leccion["titulo"] == "Embeddings: significado en vectores"


def test_leccion_inexistente_devuelve_none():
    assert obtener_leccion("transformers") is None


def test_no_corrige_identificadores_mal_escritos():
    assert obtener_leccion("Chunking") is None


def test_contrato_la_leccion_es_titulo_y_md_o_none():
    for leccion_id in ("chunking", "embeddings", "transformers", ""):
        leccion = obtener_leccion(leccion_id)
        if leccion is not None:
            assert set(leccion) == {"titulo", "md"}
            assert all(isinstance(v, str) for v in leccion.values())
