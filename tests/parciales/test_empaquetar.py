"""Pruebas parciales de empaquetar, con fragmentos escritos a mano."""

from servicio.cadena import SIN_INFORMACION, empaquetar

A = {"fuente": "a.md", "texto": "uno"}
B = {"fuente": "b.md", "texto": "dos"}
A2 = {"fuente": "a.md", "texto": "tres"}


def test_devuelve_el_texto_y_las_fuentes():
    assert empaquetar("respuesta", [A, B]) == ("respuesta", ["a.md", "b.md"])


def test_no_repite_fuentes():
    _, fuentes = empaquetar("respuesta", [A, A2, B])
    assert fuentes == ["a.md", "b.md"]


def test_sin_fragmentos_no_hay_fuentes():
    assert empaquetar("No encuentro nada.", []) == ("No encuentro nada.", [])


def test_contrato_las_fuentes_son_una_lista_de_textos():
    for fragmentos in ([], [A], [A, A2, B]):
        texto, fuentes = empaquetar("respuesta", fragmentos)
        assert isinstance(texto, str)
        assert isinstance(fuentes, list)
        assert all(isinstance(f, str) for f in fuentes)


def test_una_abstencion_no_cita_fuentes():
    fragmentos = [{"fuente": "chunking.md", "texto": "Dato."}]
    assert empaquetar(SIN_INFORMACION, fragmentos) == (SIN_INFORMACION, [])
