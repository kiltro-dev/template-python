"""Pruebas parciales de recuperar: sin red, sin clave, sin Docker."""

from servicio.cadena import recuperar


def test_chunking_trae_el_fragmento_de_chunking():
    fragmentos = recuperar("¿Qué tamaño de chunk usar?")
    textos = [f["texto"] for f in fragmentos]
    assert textos == ["Usa chunks de 200 caracteres con solapamiento de 30."]


def test_embeddings_trae_el_fragmento_de_embeddings():
    fragmentos = recuperar("¿Qué es un embedding?")
    assert [f["texto"] for f in fragmentos] == [
        "Los embeddings son vectores que capturan el significado."
    ]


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
    assert [f["texto"] for f in fragmentos] == [
        "Usa chunks de 200 caracteres con solapamiento de 30."
    ]


def test_trozos_trae_el_fragmento_de_chunking():
    fragmentos = recuperar("¿En trozos de qué tamaño divido el texto?")
    assert [f["texto"] for f in fragmentos] == [
        "Usa chunks de 200 caracteres con solapamiento de 30."
    ]
