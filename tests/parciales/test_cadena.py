"""Pruebas de par y de cadena: se escriben cuando las parciales pasan."""

from servicio.cadena import construir_prompt, ejecutar, recuperar


class ModeloEspia:
    """Guarda el prompt que recibe y devuelve una respuesta fija."""

    def __init__(self):
        self.prompts = []

    def generar(self, prompt):
        self.prompts.append(prompt)
        return "respuesta fija"


def test_recuperar_y_construir_prompt_se_entienden():
    pregunta = "¿Qué tamaño de chunk usar?"
    prompt = construir_prompt(pregunta, recuperar(pregunta))
    assert "Usa chunks de 200 caracteres" in prompt


def test_el_modelo_recibe_el_contexto_recuperado():
    espia = ModeloEspia()
    ejecutar("¿Qué es un embedding?", modelo=espia)
    assert (
        "Los embeddings son vectores que capturan el significado."
        in espia.prompts[0]
    )


def test_cadena_completa_con_el_modelo_simulado():
    texto, fuentes = ejecutar("¿Qué tamaño de chunk usar?")
    assert texto == "Usa chunks de 200 caracteres con solapamiento de 30."
    assert fuentes == ["chunking.md"]


def test_una_pregunta_compuesta_recibe_las_dos_respuestas():
    texto, fuentes = ejecutar("¿Qué tamaño de chunk uso y qué es un embedding?")
    assert "200 caracteres" in texto
    assert "vectores" in texto
