"""Demo pública: tope de preguntas por visitante y contactos interesados (sin red)."""

import csv
import io
import json
import sqlite3
import urllib.error

import pytest
from fastapi.testclient import TestClient

import ver_interesados
from interfaz import main as interfaz
from servicio import config, demo, logica
from servicio.config import ConfiguracionIncompleta
from servicio.main import app as api

api_cliente = TestClient(api)
pagina = TestClient(interfaz.app)

PREGUNTA = {"pregunta": "¿Qué tamaño de chunk usar?"}
CONTACTO = {
    "nombre": "Ana Pérez",
    "email": "ana@ejemplo.cl",
    "organizacion": "Academia Uno",
    "mensaje": "Me interesa para mi curso.",
    "acepta": True,
}


def preguntar(ip="203.0.113.7", cuerpo=PREGUNTA):
    return api_cliente.post("/consultas", json=cuerpo, headers={"X-Cliente-Ip": ip})


def interesar(ip="203.0.113.7", **cambios):
    return api_cliente.post(
        "/interesados", json=CONTACTO | cambios, headers={"X-Cliente-Ip": ip}
    )


def filas(sql):
    with sqlite3.connect(config.demo_db()) as base:
        return base.execute(sql).fetchall()


# --- Límite de preguntas ---


def test_sin_limite_nada_cambia_ni_se_crea_la_base():
    for _ in range(8):
        r = preguntar()
        assert r.status_code == 200 and "restantes" not in r.json()
    assert not config.demo_db().exists()


def test_al_pasar_el_tope_responde_429(monkeypatch):
    monkeypatch.setenv("LIMITE_PREGUNTAS_IP", "2")
    assert [preguntar().json()["restantes"] for _ in range(2)] == [1, 0]
    r = preguntar()
    assert r.status_code == 429
    datos = r.json()
    assert datos["limite"] is True and datos["motivo"] == "visitante"
    assert datos["maximo"] == 2 and datos["codigo"] == "limite_alcanzado"
    assert preguntar("203.0.113.8").status_code == 200  # otro visitante


def test_el_tope_diario_frena_a_todos(monkeypatch):
    monkeypatch.setenv("LIMITE_PREGUNTAS_DIA", "2")
    assert preguntar("203.0.113.1").status_code == 200
    assert preguntar("203.0.113.2").status_code == 200
    r = preguntar("203.0.113.3")
    assert r.status_code == 429 and r.json()["motivo"] == "global"


def test_restantes_no_promete_mas_que_el_tope_del_dia(monkeypatch):
    monkeypatch.setenv("LIMITE_PREGUNTAS_IP", "5")
    monkeypatch.setenv("LIMITE_PREGUNTAS_DIA", "2")
    assert preguntar().json()["restantes"] == 1


def test_al_cambiar_de_dia_utc_vuelve_a_cero(monkeypatch):
    monkeypatch.setenv("LIMITE_PREGUNTAS_IP", "1")
    monkeypatch.setattr(demo, "hoy", lambda: "2026-12-26")
    assert preguntar().status_code == 200
    assert preguntar().status_code == 429
    monkeypatch.setattr(demo, "hoy", lambda: "2026-12-27")
    assert preguntar().status_code == 200


def test_la_base_no_guarda_la_ip(monkeypatch):
    monkeypatch.setenv("LIMITE_PREGUNTAS_IP", "5")
    monkeypatch.setenv("SAL_VISITANTES", "sal-de-prueba")
    preguntar()
    interesar()
    assert b"203.0.113.7" not in config.demo_db().read_bytes()
    [(visitante,)] = filas("SELECT visitante FROM consultas")
    assert len(visitante) == 64 and visitante == demo.huella("203.0.113.7")
    monkeypatch.setenv("SAL_VISITANTES", "otra-sal")
    assert visitante != demo.huella("203.0.113.7")


def test_sin_sal_hay_una_al_azar_estable_mientras_corre(monkeypatch):
    monkeypatch.delenv("SAL_VISITANTES", raising=False)
    assert demo.huella("203.0.113.7") == demo.huella("203.0.113.7")


def test_las_direcciones_ipv6_de_una_misma_red_son_un_visitante():
    assert demo.huella("2001:db8:1:2::1") == demo.huella("2001:db8:1:2:ffff::9")
    assert demo.huella("2001:db8:1:2::1") != demo.huella("2001:db8:1:3::1")


def test_lo_rechazado_por_validacion_no_cuenta(monkeypatch):
    monkeypatch.setenv("LIMITE_PREGUNTAS_IP", "1")
    assert preguntar(cuerpo={"pregunta": "a"}).status_code == 422
    assert preguntar().status_code == 200


def test_lo_que_no_se_pudo_responder_no_cuenta(monkeypatch):
    monkeypatch.setenv("LIMITE_PREGUNTAS_IP", "1")
    monkeypatch.setenv("MODELO", "real")  # sin clave: 503
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert preguntar().status_code == 503
    monkeypatch.setenv("MODELO", "simulado")
    assert preguntar().status_code == 200


def test_una_sugerencia_fallida_no_cuenta(monkeypatch):
    monkeypatch.setenv("LIMITE_PREGUNTAS_IP", "1")
    monkeypatch.setattr(
        logica, "consultar",
        lambda *a: {"respuesta": "x", "fuentes": [],
                    "sugerencia": logica.FALLO_DE_LA_SUGERENCIA},
    )
    assert preguntar().json()["restantes"] == 1
    assert preguntar().status_code == 200


def test_un_tope_que_no_es_un_numero_no_arranca(monkeypatch):
    monkeypatch.setenv("LIMITE_PREGUNTAS_IP", "cinco")
    with pytest.raises(ConfiguracionIncompleta):
        with TestClient(api):
            pass


def test_con_tope_y_base_no_escribible_no_arranca(monkeypatch, tmp_path):
    (tmp_path / "archivo").write_text("x")
    monkeypatch.setenv("DEMO_DB", str(tmp_path / "archivo" / "demo.db"))
    monkeypatch.setenv("LIMITE_PREGUNTAS_IP", "1")
    with pytest.raises(ConfiguracionIncompleta, match="DEMO_DB"):
        with TestClient(api):
            pass


# --- Interesados ---


def test_un_contacto_se_guarda_con_fecha_utc():
    assert interesar().status_code == 200
    [(fecha, nombre, email)] = filas("SELECT fecha, nombre, email FROM interesados")
    assert fecha.endswith("+00:00")
    assert (nombre, email) == ("Ana Pérez", "ana@ejemplo.cl")


def test_organizacion_y_mensaje_son_opcionales():
    r = api_cliente.post(
        "/interesados", json={"nombre": "Ana", "email": "a@b.cl", "acepta": True}
    )
    assert r.status_code == 200
    assert filas("SELECT organizacion, mensaje FROM interesados") == [("", "")]


@pytest.mark.parametrize(
    "cambio",
    [
        {"nombre": "  "},
        {"email": "sin-arroba"},
        {"email": "a@b"},
        {"nombre": "x" * 81},
        {"email": "a" * 250 + "@b.cl"},
        {"organizacion": "x" * 121},
        {"mensaje": "x" * 1001},
        {"acepta": False},
    ],
)
def test_un_contacto_invalido_no_se_guarda(cambio):
    assert interesar(**cambio).status_code == 422
    assert not config.demo_db().exists()


def test_el_campo_trampa_responde_200_y_no_guarda():
    r = interesar(referencia="http://spam.example")
    assert r.status_code == 200 and r.json() == interesar(ip="203.0.113.9").json()
    assert len(filas("SELECT id FROM interesados")) == 1


def test_maximo_tres_envios_por_visitante_al_dia():
    assert [interesar().status_code for _ in range(4)] == [200, 200, 200, 429]
    assert interesar().json()["motivo"] == "envios"
    assert interesar(ip="203.0.113.8").status_code == 200


def test_tope_global_de_envios_aunque_cambie_la_ip(monkeypatch):
    # Quien entra directo al servidor puede inventar la IP: el tope del día lo frena igual.
    monkeypatch.setattr(demo, "ENVIOS_GLOBALES_POR_DIA", 4)
    estados = [interesar(ip=f"203.0.113.{i}").status_code for i in range(10, 16)]
    assert estados == [200, 200, 200, 200, 429, 429]
    r = interesar(ip="203.0.113.99")
    assert r.json()["motivo"] == "envios_global"
    assert len(filas("SELECT id FROM interesados")) == 4


def test_la_lista_no_existe_sin_clave_configurada():
    r = api_cliente.get("/interesados", headers={"Authorization": "Bearer x"})
    assert r.status_code == 404


def test_la_lista_pide_la_clave(monkeypatch):
    monkeypatch.setenv("INTERESADOS_CLAVE", "clave-de-prueba")
    for cabeceras in ({}, {"Authorization": "Bearer otra"}, {"Authorization": "clave-de-prueba"}):
        assert api_cliente.get("/interesados", headers=cabeceras).status_code == 401


def test_la_lista_en_json_y_csv(monkeypatch):
    monkeypatch.setenv("INTERESADOS_CLAVE", "clave-de-prueba")
    interesar(nombre="=HYPERLINK(1)")
    auth = {"Authorization": "Bearer clave-de-prueba"}
    [fila] = api_cliente.get("/interesados", headers=auth).json()["interesados"]
    assert fila["email"] == "ana@ejemplo.cl" and "visitante" not in fila
    r = api_cliente.get("/interesados?formato=csv", headers=auth)
    assert r.headers["content-type"].startswith("text/csv")
    [leida] = list(csv.DictReader(io.StringIO(r.text)))
    assert leida["nombre"] == "'=HYPERLINK(1)"  # no se ejecuta como fórmula


def test_el_script_imprime_una_tabla(capsys):
    interesar(mensaje="línea uno\nlínea dos \x1b[31m")
    assert ver_interesados.main([str(config.demo_db())]) == 0
    salida = capsys.readouterr().out
    assert "ana@ejemplo.cl" in salida and "línea uno línea dos" in salida
    assert "\x1b" not in salida and "1 interesado" in salida


def test_el_script_sin_base_lo_dice(capsys, tmp_path):
    assert ver_interesados.main([str(tmp_path / "no.db")]) == 0
    assert "Aún no hay interesados" in capsys.readouterr().out


# --- Interfaz ---


@pytest.fixture
def api_en_memoria(monkeypatch):
    def leer(ruta, datos=None, metodo="GET", traza=None, timeout=30, ip=None):
        cabeceras = {"X-Cliente-Ip": ip} if ip else {}
        r = api_cliente.request(metodo, ruta, json=datos, headers=cabeceras)
        if r.status_code >= 400:
            raise urllib.error.HTTPError(ruta, r.status_code, "", {}, io.BytesIO(r.content))
        return r.json()

    monkeypatch.setattr(interfaz, "_leer_api", leer)


@pytest.fixture
def ips(monkeypatch):
    """Las IP que la interfaz le entrega a la API."""
    vistas = []
    monkeypatch.setattr(
        interfaz, "_leer_api",
        lambda *a, ip=None, **k: vistas.append(ip) or {"ok": True},
    )
    return vistas


@pytest.mark.parametrize(
    "cabeceras, esperada",
    [
        ({"X-Vercel-Forwarded-For": "198.51.100.1, 10.0.0.1",
          "X-Forwarded-For": "10.0.0.2"}, "198.51.100.1"),
        ({"X-Forwarded-For": "1.2.3.4, 198.51.100.2"}, "198.51.100.2"),
        ({"X-Cliente-Ip": "6.6.6.6"}, "testclient"),  # la interna no se acepta de fuera
    ],
)
def test_la_ip_del_visitante(ips, cabeceras, esperada):
    pagina.post("/preguntar", json={"texto": "hola"}, headers=cabeceras)
    assert ips == [esperada]


def test_la_cabecera_de_la_ip_se_puede_configurar(ips, monkeypatch):
    monkeypatch.setenv("CABECERA_IP", "CF-Connecting-IP")
    pagina.post("/preguntar", json={"texto": "hola"},
                headers={"CF-Connecting-IP": "198.51.100.3"})
    pagina.post("/interesados", json=CONTACTO,
                headers={"CF-Connecting-IP": "198.51.100.4"})
    assert ips == ["198.51.100.3", "198.51.100.4"]


def test_la_interfaz_pasa_el_429_tal_cual(api_en_memoria, monkeypatch):
    monkeypatch.setenv("LIMITE_PREGUNTAS_IP", "1")
    assert pagina.post("/preguntar", json={"texto": "chunk"}).json()["restantes"] == 0
    r = pagina.post("/preguntar", json={"texto": "chunk"})
    assert r.status_code == 429 and r.json()["motivo"] == "visitante"


def test_el_contacto_pasa_por_la_interfaz(api_en_memoria):
    assert pagina.post("/interesados", json=CONTACTO).status_code == 200
    r = pagina.post("/interesados", json=CONTACTO | {"email": "mal"})
    assert r.status_code == 422 and r.json()["campos"][0]["campo"] == "email"
    assert len(filas("SELECT id FROM interesados")) == 1


def test_la_interfaz_no_publica_la_lista(monkeypatch):
    monkeypatch.setenv("INTERESADOS_CLAVE", "clave-de-prueba")
    r = pagina.get("/interesados", headers={"Authorization": "Bearer clave-de-prueba"})
    assert r.status_code in (404, 405)
    assert json.dumps(r.json()).count("@") == 0
