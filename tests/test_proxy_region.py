"""Proxy de la demo, región sin modelo externo y aviso del chat (sin red)."""

import io
import json
import urllib.error

import pytest
from fastapi.testclient import TestClient

from interfaz import main as interfaz
from servicio import cadena, conversacion, region, respaldo
from servicio.main import app as api
from servicio.rag import cadenas, recuperar

api_cliente = TestClient(api)
pagina = TestClient(interfaz.app)

PREGUNTA = "¿Qué tamaño de chunk usar?"
CLAVE = "clave-de-prueba"
UE = "AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split()


def consultar(pais=None, **cuerpo):
    cabeceras = {"X-Cliente-Pais": pais} if pais else {}
    return api_cliente.post("/consultas", json={"pregunta": PREGUNTA} | cuerpo, headers=cabeceras)


@pytest.fixture
def gemini_prohibido(monkeypatch):
    """El modelo real en vectorial; cualquier llamada a Gemini hace fallar la prueba."""
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.setenv("GEMINI_API_KEY", "clave-falsa")
    monkeypatch.setenv("RECUPERACION", "vectorial")

    def llamada(*args, **kwargs):
        raise AssertionError("se llamó a Gemini")

    for modulo, nombre in ((cadenas, "generar"), (cadenas, "sugerir"), (recuperar, "vectorial")):
        monkeypatch.setattr(modulo, nombre, llamada)


# --- Región ---


def test_la_lista_es_el_eee_suiza_y_el_reino_unido():
    otros = "IS LI NO GF GP MQ RE YT MF AX CH GB".split()
    assert len(UE) == 27
    assert region.PAISES_SIN_MODELO_EXTERNO == set(UE + otros)


@pytest.mark.parametrize("pais", ["DE", "es", "NO", "RE", "AX", "CH", "GB"])
def test_en_region_restringida_no_se_llama_a_gemini(gemini_prohibido, pais):
    r = consultar(pais, sesion="sesion-region-1")
    assert r.status_code == 200
    datos = r.json()
    assert datos["modelo"] == "respaldo" and datos["aviso"] == respaldo.AVISO_REGION
    assert datos["aviso"].startswith("En tu región, esta demo responde con el modelo simulado")
    assert datos["fuentes"]
    assert conversacion.obtener_historial("sesion-region-1").messages == []


def test_sin_material_tampoco_se_pide_sugerencia_a_gemini(gemini_prohibido):
    datos = consultar("FR", pregunta="¿Dónde compro una bicicleta?").json()
    assert datos["respuesta"] == cadena.SIN_INFORMACION and "sugerencia" not in datos
    assert datos["aviso"] == respaldo.AVISO_REGION


@pytest.mark.parametrize("pais", [None, "CL", "US", "XX"])
def test_fuera_de_la_lista_o_sin_pais_no_cambia_nada(pais):
    datos = consultar(pais).json()
    assert "aviso" not in datos and "modelo" not in datos


def test_la_restriccion_no_pasa_a_la_siguiente_consulta():
    consultar("DE")
    assert not region.restringida()
    assert "aviso" not in consultar("CL").json()


# --- Proxy ---


@pytest.fixture
def api_en_memoria(monkeypatch):
    """La interfaz llama a la API en memoria; devuelve lo que le entregó."""
    enviado = []

    def leer(ruta, datos=None, metodo="GET", traza=None, timeout=30, ip=None, pais=None):
        enviado.append((ip, pais))
        cabeceras = {"X-Cliente-Ip": ip or ""} | ({"X-Cliente-Pais": pais} if pais else {})
        r = api_cliente.request(metodo, ruta, json=datos, headers=cabeceras)
        if r.status_code >= 400:
            raise urllib.error.HTTPError(ruta, r.status_code, "", {}, io.BytesIO(r.content))
        return r.json()

    monkeypatch.setattr(interfaz, "_leer_api", leer)
    return enviado


def desde_vercel(pais="DE", clave=CLAVE):
    return {"X-Proxy-Clave": clave, "X-Visitante-IP": "198.51.100.7", "X-Visitante-Pais": pais}


@pytest.mark.parametrize("cabeceras", [{}, desde_vercel(clave="otra"), desde_vercel(clave="")])
def test_con_clave_no_se_atiende_una_llamada_directa(monkeypatch, api_en_memoria, cabeceras):
    monkeypatch.setenv("PROXY_CLAVE", CLAVE)
    respuestas = [
        pagina.post("/preguntar", json={"texto": PREGUNTA}, headers=cabeceras),
        pagina.get("/preguntar", params={"texto": PREGUNTA}, headers=cabeceras),
    ]
    for r in respuestas:
        assert r.status_code == 403 and r.json() == {"codigo": "directo"}
    assert api_en_memoria == []


def test_con_la_clave_llegan_la_ip_y_el_pais_del_visitante(monkeypatch, api_en_memoria):
    monkeypatch.setenv("PROXY_CLAVE", CLAVE)
    r = pagina.post("/preguntar", json={"texto": PREGUNTA}, headers=desde_vercel())
    assert r.status_code == 200 and r.json()["aviso"] == respaldo.AVISO_REGION
    assert api_en_memoria == [("198.51.100.7", "DE")]


def test_sin_clave_se_ignoran_las_cabeceras_del_visitante(monkeypatch, api_en_memoria):
    monkeypatch.delenv("PROXY_CLAVE", raising=False)
    r = pagina.post("/preguntar", json={"texto": PREGUNTA}, headers=desde_vercel())
    assert r.status_code == 200 and "aviso" not in r.json()
    assert api_en_memoria == [("testclient", None)]


def test_la_interfaz_manda_el_pais_en_su_cabecera(monkeypatch):
    peticiones = []

    def abrir(peticion, timeout):
        peticiones.append(peticion)
        return io.BytesIO(json.dumps({}).encode())

    monkeypatch.setattr(interfaz.urllib.request, "urlopen", abrir)
    interfaz._leer_api("/consultas", {}, "POST", ip="198.51.100.7", pais="DE")
    assert peticiones[0].get_header("X-cliente-pais") == "DE"
    assert peticiones[0].get_header("X-cliente-ip") == "198.51.100.7"


# --- Aviso del chat ---


def test_el_chat_advierte_sin_nombrar_al_proveedor():
    html = interfaz.PLANTILLA.template
    inicio = html.index('class="chat-aviso"')
    aviso = html[inicio:html.index("</p>", inicio)]
    assert "No escribas datos personales ni información confidencial." in aviso
    assert "Gemini" not in aviso and "Google" not in aviso
