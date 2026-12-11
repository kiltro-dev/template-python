"""La sugerencia acompaña a la abstención sin cambiar el contrato."""

import pytest
from fastapi.testclient import TestClient

from servicio import cadena, respaldo
from servicio.main import app

cliente = TestClient(app)
FUERA = {"pregunta": "¿Dónde puedo ordenar una pizza?"}


class ModeloQueOrienta(respaldo.ModeloSimulado):
    nombre = "real"

    def __init__(self, texto="Pregúntame del curso.", error=None):
        self.texto, self.error, self.mensajes = texto, error, []

    def sugerir(self, mensaje, curso, titulos, sesion=None):
        self.mensajes.append(mensaje)
        self.sesiones = getattr(self, "sesiones", []) + [sesion]
        if self.error:
            raise self.error
        return self.texto


@pytest.fixture
def modelo(monkeypatch):
    def poner(m):
        monkeypatch.setattr(respaldo, "elegir_modelo", lambda: m)
        return m

    return poner


def test_la_abstencion_conserva_la_frase_y_suma_la_sugerencia(modelo):
    modelo(ModeloQueOrienta())
    r = cliente.post("/consultas", json=FUERA)
    assert r.json() == {
        "respuesta": cadena.SIN_INFORMACION,
        "fuentes": [],
        "sugerencia": "Pregúntame del curso.",
    }


def test_si_hay_respuesta_no_se_pide_sugerencia(modelo):
    espia = modelo(ModeloQueOrienta())
    r = cliente.post("/consultas", json={"pregunta": "¿Qué tamaño de chunk usar?"})
    assert set(r.json()) == {"respuesta", "fuentes"}
    assert espia.mensajes == []


def test_el_modelo_simulado_no_agrega_el_campo(monkeypatch):
    monkeypatch.setenv("MODELO", "simulado")
    r = cliente.post("/consultas", json=FUERA)
    assert r.json() == {"respuesta": cadena.SIN_INFORMACION, "fuentes": []}


def test_si_la_sugerencia_devuelve_vacio_la_consulta_responde_igual(modelo):
    modelo(ModeloQueOrienta(texto=""))
    r = cliente.post("/consultas", json=FUERA)
    assert r.status_code == 200
    assert r.json() == {"respuesta": cadena.SIN_INFORMACION, "fuentes": []}


def test_si_la_sugerencia_falla_se_avisa_sin_tumbar_la_consulta(modelo):
    """Un fallo del servicio no se disfraza de "no encuentro": se le dice al estudiante."""
    modelo(ModeloQueOrienta(error=RuntimeError("cuota agotada")))
    r = cliente.post("/consultas", json=FUERA)
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["respuesta"] == cadena.SIN_INFORMACION and cuerpo["fuentes"] == []
    assert "no pude responderte" in cuerpo["sugerencia"]
    assert "cuota" not in cuerpo["sugerencia"]  # el detalle técnico no llega al estudiante


def test_la_sugerencia_recibe_la_sesion(modelo):
    espia = modelo(ModeloQueOrienta(texto="Te llamas Ana."))
    r = cliente.post("/consultas", json={"pregunta": "¿cómo me llamo?", "sesion": "sesion-de-ana-01"})
    assert r.json()["sugerencia"] == "Te llamas Ana."
    assert espia.sesiones[-1] == "sesion-de-ana-01"
