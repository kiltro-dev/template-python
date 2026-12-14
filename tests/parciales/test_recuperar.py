"""Pruebas parciales de recuperar: sin red, sin clave, sin Docker."""

from servicio.cadena import MANUAL, recuperar

# El texto de cada lección sale del corpus (corpus/con-fuente): es su resumen.
TEXTO = {e["fuente"]: e["texto"] for e in MANUAL}
CHUNKING = TEXTO["chunking.md"]
EMBEDDINGS = TEXTO["embeddings.md"]


def test_chunking_trae_el_fragmento_de_chunking():
    fragmentos = recuperar("¿Qué tamaño de chunk usar?")
    textos = [f["texto"] for f in fragmentos]
    assert textos == [CHUNKING]
    assert "200 caracteres" in CHUNKING


def test_embeddings_trae_el_fragmento_de_embeddings():
    fragmentos = recuperar("¿Qué es un embedding?")
    assert [f["texto"] for f in fragmentos] == [EMBEDDINGS]
    assert "vectores" in EMBEDDINGS


def test_pregunta_fuera_del_material_no_trae_nada():
    assert recuperar("¿Cuánto cuesta el envío a Isla de Pascua?") == []


def test_no_distingue_mayusculas():
    assert recuperar("CHUNKING") == recuperar("chunking") != []


def test_contrato_cada_fragmento_tiene_fuente_y_texto():
    for pregunta in ("chunk", "embedding", "chunk y embedding", "nada"):
        for fragmento in recuperar(pregunta):
            assert set(fragmento) == {"fuente", "texto"}
            assert all(isinstance(v, str) for v in fragmento.values())


def test_fragmentos_trae_el_fragmento_de_chunking():
    fragmentos = recuperar("¿De qué tamaño corto los fragmentos?")
    assert [f["texto"] for f in fragmentos] == [CHUNKING]


def test_trozos_trae_el_fragmento_de_chunking():
    fragmentos = recuperar("¿En trozos de qué tamaño divido el texto?")
    assert [f["texto"] for f in fragmentos] == [CHUNKING]


def test_limitacion_lim_02_preguntas_sin_las_palabras_del_curso():
    """Documenta lo que no hace: ver LIM-02 en docs/limitaciones.md."""
    assert recuperar("hola") == []
    assert recuperar("de qué trata este curso") == []
