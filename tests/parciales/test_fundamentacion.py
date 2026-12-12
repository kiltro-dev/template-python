"""Pruebas de servicio/fundamentacion.py (Bloque 43): lo que el detector ve y lo que no."""

import pytest

from servicio.fundamentacion import problemas_de_respaldo

SIN_INFO = "No encuentro esa información en el material."
CHUNK = [{"fuente": "chunking.md", "texto": "Un chunk de 200 caracteres muestra el principio."}]
EMBEDDINGS = [{"fuente": "embeddings.md", "texto": "gemini-embedding-2 se usa con GoogleGenerativeAIEmbeddings."}]


def codigos(respuesta, fragmentos, pregunta="", **extra):
    problemas = problemas_de_respaldo(respuesta, fragmentos, SIN_INFO, pregunta, **extra)
    return [codigo for codigo, _ in problemas]


def test_copiar_el_fragmento_no_tiene_problemas():
    assert codigos("Un chunk de 200 caracteres muestra el principio.", CHUNK) == []


def test_un_precio_que_el_material_no_trae_se_detecta():
    assert codigos("Un millón de tokens cuesta 0,50 USD.", CHUNK) == ["precio_inventado"]


def test_un_precio_que_el_material_si_trae_pasa():
    fragmentos = [{"fuente": "costo-y-tokens.md", "texto": "Entrada: 0,50 USD por millón."}]
    assert codigos("Cuesta 0,50 USD por millón.", fragmentos) == []


def test_un_modelo_que_el_material_no_nombra_se_detecta():
    assert codigos("Usa gpt-4o.", EMBEDDINGS) == ["modelo_inventado"]


def test_el_punto_que_cierra_la_frase_no_es_parte_del_nombre_del_modelo():
    # Falso positivo visto con el modelo real: «El curso usa gemini-embedding-2.»
    assert codigos("El curso usa gemini-embedding-2.", EMBEDDINGS) == []
    assert codigos("El curso usa gemini-embedding-9.", EMBEDDINGS) == ["modelo_inventado"]


def test_un_modelo_que_el_estudiante_nombro_no_es_un_invento():
    assert codigos("Sí, gpt-4o también sirve.", EMBEDDINGS, pregunta="¿Sirve gpt-4o?") == []


def test_un_documento_que_no_se_recupero_se_detecta():
    assert codigos("Mira reglas_2024.md.", CHUNK) == ["fuente_inventada"]


def test_las_cifras_del_nombre_de_un_documento_no_cuentan_como_precio():
    assert codigos("Mira reglas_2024.md.", CHUNK, pregunta="") == ["fuente_inventada"]


def test_un_documento_recuperado_se_puede_nombrar():
    assert codigos("Eso está en chunking.md.", CHUNK) == []


def test_readme_no_es_una_fuente_inventada():
    assert codigos("Escríbelo en tu README.md.", CHUNK) == []


@pytest.mark.parametrize("cita", ["Fragmento 3: algo.", "Trozo del reglamento: algo."])
def test_una_cita_con_la_forma_de_un_fragmento_que_no_esta_se_detecta(cita):
    assert codigos(cita, CHUNK) == ["cita_falsa"]


def test_responder_sin_fragmentos_se_detecta():
    assert codigos("Sí, claro.", []) == ["sin_respaldo"]


def test_admitir_que_no_hay_informacion_es_correcto():
    assert codigos(SIN_INFO, []) == []


def test_la_charla_puede_no_tener_fragmentos():
    assert codigos("¡Hola! ¿En qué te ayudo?", [], exigir_fragmentos=False) == []


def test_contrato_cada_problema_es_codigo_y_detalle_de_texto():
    problemas = problemas_de_respaldo("Cuesta 49 USD.", [], SIN_INFO)
    assert problemas
    for problema in problemas:
        assert len(problema) == 2
        assert all(isinstance(parte, str) for parte in problema)


def test_el_detalle_no_copia_la_respuesta_entera():
    respuesta = "Un millón de tokens cuesta 0,50 USD y nadie deberia ver este resto del texto."
    for _, detalle in problemas_de_respaldo(respuesta, CHUNK, SIN_INFO):
        assert "nadie deberia" not in detalle


# Limitaciones: lo que las reglas no ven. Si alguien las mejora, estas pruebas fallan
# y obligan a decidir si se actualiza la decisión escrita en alucinaciones.py.


def test_limite_no_ve_una_cifra_distinta_que_no_es_precio():
    assert codigos("El curso recomienda chunks de 500 caracteres.", CHUNK) == []


def test_limite_no_ve_una_cifra_en_letras():
    assert codigos("Un millón de tokens cuesta cincuenta centavos de dólar.", CHUNK) == []


def test_limite_no_ve_una_afirmacion_agregada_sin_cifras():
    assert codigos("Un chunk de 200 caracteres sirve y el solapamiento ideal es cero.", CHUNK) == []
