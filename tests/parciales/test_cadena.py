"""Pruebas de par y de cadena: se escriben cuando las parciales pasan."""

from servicio.cadena import MANUAL, construir_prompt, ejecutar, recuperar

# El texto de cada lección sale del corpus (corpus/con-fuente): es su resumen.
TEXTO = {e["fuente"]: e["texto"] for e in MANUAL}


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
    assert TEXTO["chunking.md"] in prompt
    assert "200 caracteres" in prompt


def test_el_modelo_recibe_el_contexto_recuperado():
    espia = ModeloEspia()
    ejecutar("¿Qué es un embedding?", modelo=espia)
    assert TEXTO["embeddings.md"] in espia.prompts[0]


def test_cadena_completa_con_el_modelo_simulado():
    texto, fuentes = ejecutar("¿Qué tamaño de chunk usar?")
    assert texto == TEXTO["chunking.md"]
    assert fuentes == ["chunking.md"]


def test_una_pregunta_compuesta_recibe_las_dos_respuestas():
    texto, fuentes = ejecutar("¿Qué tamaño de chunk uso y qué es un embedding?")
    assert "200 caracteres" in texto
    assert "vectores" in texto
