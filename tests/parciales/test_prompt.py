"""Pruebas parciales de construir_prompt, con fragmentos escritos a mano."""

from servicio.cadena import construir_prompt

UNO = [{"fuente": "a.md", "texto": "Primer dato."}]
DOS = UNO + [{"fuente": "b.md", "texto": "Segundo dato."}]


def test_el_prompt_incluye_la_pregunta_y_el_contexto():
    prompt = construir_prompt("¿Cuál es el dato?", UNO)
    assert "Pregunta: ¿Cuál es el dato?" in prompt
    assert "- Primer dato." in prompt


def test_varios_fragmentos_van_uno_por_linea():
    prompt = construir_prompt("pregunta", DOS)
    assert "Contexto:\n- Primer dato.\n- Segundo dato.\n" in prompt


def test_sin_fragmentos_el_contexto_queda_vacio():
    prompt = construir_prompt("pregunta", [])
    assert "Contexto:\n\nPregunta: pregunta" in prompt


def test_contrato_el_prompt_es_un_texto():
    for fragmentos in ([], UNO, DOS):
        assert isinstance(construir_prompt("pregunta", fragmentos), str)
