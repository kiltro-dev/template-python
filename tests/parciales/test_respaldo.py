"""Eleccion del modelo, contrato de cada implementacion y su efecto
en /salud y /consultas (Bloque 41).

Aislamiento: cada prueba parte sin MODELO ni PERMITIR_RESPALDO. La
clave no se borra en todas, para que las pruebas de contrato del
modelo real se ejecuten el dia en que este disponible; se borra solo
donde la prueba exige que falte (test_gate2 carga .env al importarse
y la deja en el entorno de toda la sesion).
"""

import pytest
from fastapi.testclient import TestClient

from servicio import respaldo
from servicio.cadena import SIN_INFORMACION, ModeloSimulado
from servicio.main import app
from servicio.respaldo import (
    ModeloNoDisponible,
    ModeloReal,
    ModeloRespaldo,
    elegir_modelo,
)

PROMPT = "Instrucción.\nContexto:\n- Dato uno.\nPregunta: x"
VACIO = "Instrucción.\nContexto:\n\nPregunta: x"

cliente = TestClient(app)


@pytest.fixture(autouse=True)
def sin_configuracion_heredada(monkeypatch):
    monkeypatch.delenv("MODELO", raising=False)
    monkeypatch.delenv("PERMITIR_RESPALDO", raising=False)


# --- Eleccion del modelo ---


def test_por_omision_atiende_el_modelo_simulado():
    assert elegir_modelo().nombre == "simulado"


def test_modelo_real_sin_clave_y_sin_permiso_falla_a_la_vista(
    monkeypatch,
):
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ModeloNoDisponible) as error:
        elegir_modelo()
    assert "GEMINI_API_KEY" in str(error.value)


def test_el_respaldo_solo_entra_si_alguien_lo_permite(monkeypatch):
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    assert elegir_modelo().nombre == "respaldo"


def test_permitir_el_respaldo_no_afecta_si_no_se_pide_el_real(
    monkeypatch,
):
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    assert elegir_modelo().nombre == "simulado"


def test_con_clave_pero_sin_cliente_integrado_sigue_sin_estar_listo(
    monkeypatch,
):
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(respaldo, "CLIENTE_INTEGRADO", False)
    with pytest.raises(ModeloNoDisponible) as error:
        elegir_modelo()
    assert "cliente" in str(error.value)
    assert "clave-de-prueba" not in str(error.value)


def test_con_cliente_integrado_y_clave_atiende_el_real(monkeypatch):
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(respaldo, "CLIENTE_INTEGRADO", True)
    assert elegir_modelo().nombre == "real"


# --- Contrato: las mismas pruebas para cada implementacion ---


def implementaciones():
    return [
        pytest.param(ModeloSimulado, id="simulado"),
        pytest.param(ModeloRespaldo, id="respaldo"),
        pytest.param(ModeloReal, id="real"),
    ]


@pytest.fixture
def modelo(request):
    clase = request.param
    if clase is ModeloReal:
        motivo = ModeloReal.motivo_no_disponible()
        if motivo:
            pytest.skip(f"modelo real no disponible: {motivo}")
    return clase()


@pytest.mark.parametrize("modelo", implementaciones(), indirect=True)
def test_contrato_devuelve_un_texto(modelo):
    assert isinstance(modelo.generar(PROMPT), str)


@pytest.mark.parametrize("modelo", implementaciones(), indirect=True)
def test_contrato_sin_contexto_dice_que_no_sabe(modelo):
    assert modelo.generar(VACIO) == SIN_INFORMACION


@pytest.mark.parametrize("modelo", implementaciones(), indirect=True)
def test_contrato_tiene_un_nombre_que_se_puede_mostrar(modelo):
    assert modelo.nombre in {"simulado", "respaldo", "real"}


# --- Salud y error 503 ---


def test_salud_dice_que_modelo_atiende():
    r = cliente.get("/salud")
    assert r.status_code == 200
    assert r.json()["estado"] == "ok"
    assert r.json()["modelo_activo"] == "simulado"


def test_salud_marca_el_respaldo_cuando_atiende(monkeypatch):
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    r = cliente.get("/salud")
    assert r.status_code == 200
    assert r.json()["modelo_activo"] == "respaldo"


def test_salud_falla_con_503_si_no_hay_modelo_ni_permiso(monkeypatch):
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    r = cliente.get("/salud")
    assert r.status_code == 503
    assert r.json()["estado"] == "error"
    assert r.json()["modelo_activo"] == "ninguno"
    assert r.json()["motivo"] == "falta GEMINI_API_KEY"


def test_consultar_sin_modelo_ni_permiso_responde_503_claro(monkeypatch):
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    r = cliente.post("/consultas", json={"pregunta": "¿Qué es un embedding?"})
    assert r.status_code == 503
    assert r.json()["codigo"] == "modelo_no_disponible"
    assert r.json()["mensaje"].startswith("El modelo no esta disponible: ")
