"""Pruebas parciales del modelo simulado, con prompts escritos a mano."""

from servicio.cadena import SIN_INFORMACION, ModeloSimulado

CON_CONTEXTO = "Instrucción.\nContexto:\n- Dato uno.\n- Dato dos.\nPregunta: x"
SIN_CONTEXTO = "Instrucción.\nContexto:\n\nPregunta: x"


def test_responde_con_lo_que_dice_el_contexto():
    assert ModeloSimulado().generar(CON_CONTEXTO) == "Dato uno."


def test_sin_contexto_dice_que_no_sabe():
    assert ModeloSimulado().generar(SIN_CONTEXTO) == SIN_INFORMACION


def test_contrato_devuelve_un_texto():
    for prompt in (CON_CONTEXTO, SIN_CONTEXTO, ""):
        assert isinstance(ModeloSimulado().generar(prompt), str)


def test_con_la_instruccion_de_todo_el_contexto_junta_las_lineas():
    prompt = (
        "Usa todo el contexto.\n"
        "Contexto:\n- Dato uno.\n- Dato dos.\n"
        "Pregunta: x"
    )
    assert ModeloSimulado().generar(prompt) == "Dato uno. Dato dos."
