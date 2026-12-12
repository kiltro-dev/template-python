"""Pruebas parciales de la configuración: nunca leen el entorno real."""

import pytest

from servicio import config


def test_entorno_por_omision_es_desarrollo(monkeypatch):
    monkeypatch.delenv("ENTORNO", raising=False)
    assert config.entorno() == "desarrollo"


def test_entorno_toma_el_valor_de_la_variable(monkeypatch):
    monkeypatch.setenv("ENTORNO", "produccion")
    assert config.entorno() == "produccion"


def test_sin_clave_el_modelo_no_esta_configurado(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert config.modelo_configurado() is False


def test_con_clave_el_modelo_esta_configurado(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    assert config.modelo_configurado() is True


def test_clave_vacia_cuenta_como_ausente(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    assert config.modelo_configurado() is False


def test_sin_clave_pedirla_falla_nombrando_la_variable(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(config.ConfiguracionIncompleta) as error:
        config.clave_modelo()
    assert "GEMINI_API_KEY" in str(error.value)


def test_contrato_la_clave_es_un_texto_y_no_se_filtra_al_error(
    monkeypatch,
):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    assert isinstance(config.clave_modelo(), str)
    monkeypatch.delenv("GEMINI_API_KEY")
    with pytest.raises(config.ConfiguracionIncompleta) as error:
        config.clave_modelo()
    assert "clave-de-prueba" not in str(error.value)


@pytest.mark.parametrize(
    "variable, lectura, esperado",
    [
        ("TOP_K", config.top_k, 4),
        ("UMBRAL", config.umbral, 0.66),
        ("MODELO_GENERACION", config.modelo_generacion, "gemini-3.5-flash-lite"),
        ("MODELO_EMBEDDING", config.modelo_embedding, "models/gemini-embedding-001"),
    ],
)
def test_una_variable_opcional_vacia_vale_lo_mismo_que_ausente(
    monkeypatch, variable, lectura, esperado
):
    monkeypatch.delenv(variable, raising=False)
    assert lectura() == esperado
    monkeypatch.setenv(variable, "")
    assert lectura() == esperado


def test_las_carpetas_vacias_usan_las_de_omision(monkeypatch):
    monkeypatch.delenv("CORPUS_DIR", raising=False)
    monkeypatch.delenv("INDICE_DIR", raising=False)
    corpus, indice = config.corpus_dir(), config.indice_dir()
    monkeypatch.setenv("CORPUS_DIR", "")
    monkeypatch.setenv("INDICE_DIR", "")
    assert config.corpus_dir() == corpus
    assert config.indice_dir() == indice


def test_un_valor_explicito_sigue_mandando(monkeypatch):
    monkeypatch.setenv("TOP_K", "7")
    monkeypatch.setenv("UMBRAL", "0.5")
    assert config.top_k() == 7
    assert config.umbral() == 0.5
