"""La página lectora contra la API en memoria (sin red, sin contenedores)."""

import json
import re
import urllib.error

import pytest
from fastapi.testclient import TestClient

from interfaz import main as interfaz
from servicio.main import app as api

api_cliente = TestClient(api)
pagina = TestClient(interfaz.app)


@pytest.fixture(autouse=True)
def api_en_memoria(monkeypatch):
    """_leer_api habla con la API en memoria y guarda las cabeceras enviadas."""
    enviadas = []

    def leer(ruta, datos=None, metodo="GET", traza=None, timeout=30, ip=None):
        cabeceras = {"X-Request-ID": traza} if traza else {}
        enviadas.append(cabeceras)
        r = api_cliente.request(metodo, ruta, json=datos, headers=cabeceras)
        if r.status_code >= 400:
            raise urllib.error.HTTPError(ruta, r.status_code, "", {}, _Cuerpo(r.content))
        return r.json()

    monkeypatch.setattr(interfaz, "_leer_api", leer)
    return enviadas


class _Cuerpo:
    def __init__(self, contenido):
        self.contenido = contenido

    def read(self, *a):
        return self.contenido

    def close(self):
        pass


def test_al_abrir_una_leccion_se_ve_su_texto_sin_clics():
    r = pagina.get("/?leccion=chunking")
    assert r.status_code == 200
    html = r.text
    assert "Chunking: partir texto para RAG" in html
    assert "200 caracteres" in html
    assert "Lección" in html and "Chat" in html
    assert "api:8000" not in html


def test_sin_leccion_abre_la_primera_del_curso():
    primera = api_cliente.get("/curso").json()["modulos"][0]["lecciones"][0]
    r = pagina.get("/")
    assert f'data-leccion="{primera["id"]}"' in r.text


def test_la_leccion_de_chunking_se_ve_sin_clics():
    # CA-04: su texto llega ya renderizado en su propia dirección.
    r = pagina.get("/", params={"leccion": "chunking"})
    assert 'data-leccion="chunking"' in r.text
    assert "200 caracteres" in r.text


def test_una_leccion_inexistente_avisa_y_muestra_la_primera():
    r = pagina.get("/?leccion=no-existe")
    assert r.status_code == 200
    assert "No existe esa lección" in r.text


def test_un_id_con_html_no_se_inyecta():
    r = pagina.get('/?leccion=<script>alert(1)</script>')
    assert "<script>alert(1)</script>" not in r.text


def test_la_barra_lista_todas_las_lecciones_y_marca_la_actual():
    datos = api_cliente.get("/curso").json()
    ids = [l["id"] for m in datos["modulos"] for l in m["lecciones"]]
    html = pagina.get("/?leccion=embeddings").text
    for leccion_id in ids:
        assert f'href="/?leccion={leccion_id}"' in html
    assert re.search(r'data-id="embeddings" aria-current="page"', html)


def test_anterior_y_siguiente_respetan_el_orden():
    datos = api_cliente.get("/curso").json()
    ids = [l["id"] for m in datos["modulos"] for l in m["lecciones"]]
    i = ids.index("chunking")
    html = pagina.get("/?leccion=chunking").text
    assert f'rel="prev" href="/?leccion={ids[i - 1]}"' in html
    assert f'rel="next" href="/?leccion={ids[i + 1]}"' in html
    assert 'rel="prev"' not in pagina.get(f"/?leccion={ids[0]}").text
    assert 'rel="next"' not in pagina.get(f"/?leccion={ids[-1]}").text


def test_los_encabezados_tienen_el_ancla_del_indice():
    html = pagina.get("/?leccion=chunking").text
    anclas = re.findall(r'<li><a href="#([a-z0-9-]+)">', html)
    assert anclas
    for a in anclas:
        assert f'<h2 id="{a}">' in html


def test_el_curso_viaja_como_json_seguro():
    html = pagina.get("/?leccion=chunking").text
    bloque = re.search(r'<script id="datos-curso" type="application/json">(.*?)</script>', html, re.S)
    datos = json.loads(bloque.group(1))
    assert datos["modulos"]


def test_sin_api_la_pagina_responde_y_lo_explica(monkeypatch):
    def caida(*a, **k):
        raise urllib.error.URLError("sin red")

    monkeypatch.setattr(interfaz, "_leer_api", caida)
    r = pagina.get("/")
    assert r.status_code == 200
    assert "la API no responde" in r.text
    assert "Lección" in r.text and "Chat" in r.text
    assert "api:8000" not in r.text


def test_preguntar_propaga_el_trace_id(api_en_memoria):
    r = pagina.get("/preguntar", params={"texto": "¿Qué tamaño de chunk usar?"},
                   headers={"X-Request-ID": "traza-de-prueba-01"})
    assert r.status_code == 200
    assert r.json()["fuentes"] == ["chunking.md"]
    assert r.headers["X-Request-ID"] == "traza-de-prueba-01"
    assert api_en_memoria[-1] == {"X-Request-ID": "traza-de-prueba-01"}


def test_preguntar_devuelve_el_error_de_la_api():
    r = pagina.get("/preguntar", params={"texto": "a"})
    assert r.status_code == 422
    assert r.json()["codigo"] == "entrada_invalida"
    assert "X-Request-ID" in r.headers


def test_leccion_y_curso_siguen_disponibles_como_json():
    r = pagina.get("/leccion", params={"leccion_id": "chunking"})
    assert r.json()["titulo"] == "Chunking: partir texto para RAG"
    assert "<h2 id=" in r.json()["html"]
    assert pagina.get("/curso").json()["titulo"]


@pytest.mark.parametrize("archivo", ["lucerna.css", "lucerna.js", "lucerna.svg", "fuentes/inter.woff2"])
def test_los_recursos_estaticos_se_sirven(archivo):
    assert pagina.get(f"/static/{archivo}").status_code == 200


def test_el_markdown_crudo_no_pasa_como_html():
    html = interfaz.MD.render("Hola <script>x()</script>")
    assert "<script>" not in html


def test_la_pagina_pregunta_por_post_sin_poner_la_pregunta_en_la_url(api_en_memoria):
    r = pagina.post("/preguntar", json={"texto": "¿Qué tamaño de chunk usar?"},
                    headers={"X-Request-ID": "traza-de-prueba-02"})
    assert r.status_code == 200
    assert r.json()["fuentes"] == ["chunking.md"]
    assert r.headers["X-Request-ID"] == "traza-de-prueba-02"
    js = pagina.get("/static/js/componentes/chat/chat.js").text  # el chat vive en su propio módulo
    assert 'method: "POST"' in js
    assert "/preguntar?texto=" not in js


@pytest.mark.parametrize("malo", ["a b", "chunking?x=1", "../salud", "A" * 61])
def test_un_id_de_leccion_mal_formado_no_llega_a_la_api(malo, api_en_memoria):
    r = pagina.get("/leccion", params={"leccion_id": malo})
    assert r.status_code == 422
    assert api_en_memoria == []


def test_la_pagina_envia_solo_la_sesion_y_no_los_turnos(monkeypatch):
    enviados = []

    def leer(ruta, datos=None, metodo="GET", traza=None, timeout=30, ip=None):
        enviados.append(datos)
        return {"respuesta": "ok", "fuentes": []}

    monkeypatch.setattr(interfaz, "_leer_api", leer)
    r = pagina.post("/preguntar", json={"texto": "¿y por qué?", "sesion": "sesion-de-prueba-01"})
    assert r.status_code == 200
    assert enviados[-1] == {"pregunta": "¿y por qué?", "sesion": "sesion-de-prueba-01"}
    pagina.post("/preguntar", json={"texto": "hola"})
    assert enviados[-1] == {"pregunta": "hola"}
    assert pagina.post("/preguntar", json={"texto": "hola", "sesion": "corta"}).status_code == 422


def test_borrar_chat_pide_al_servicio_que_olvide_la_sesion(monkeypatch):
    pedidos = []

    class Respuesta:
        def close(self):
            pass

    def abrir(peticion, timeout=None):
        pedidos.append((peticion.method, peticion.full_url))
        return Respuesta()

    monkeypatch.setattr(interfaz.urllib.request, "urlopen", abrir)
    r = pagina.delete("/olvidar/sesion-de-prueba-01")
    assert r.status_code == 204
    assert pedidos == [("DELETE", interfaz.API_URL + "/sesiones/sesion-de-prueba-01")]
    assert pagina.delete("/olvidar/x").status_code == 422


def test_el_chat_acepta_respuestas_cortas_como_ok_sin_cambiar_el_contrato():
    js = pagina.get("/static/js/componentes/chat/chat.js").text
    assert "+ \".\"" in js and "Escribe al menos 3 caracteres." in js
