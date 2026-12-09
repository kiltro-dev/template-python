import sys
from types import SimpleNamespace

from fastapi import FastAPI

from ejecutar_matriz import (
    APPS,
    abrir_cliente,
    ejecutar,
    huella,
    motivos_de_falla,
)


def respuesta(estado, texto, datos=None):
    def json():
        if datos is None:
            raise ValueError("no es JSON")
        return datos

    return SimpleNamespace(status_code=estado, text=texto, json=json)


def test_cumple_cuando_estado_y_contenido_coinciden():
    esperado = {"estado": 200, "contiene": ["30 dias"]}
    assert motivos_de_falla(esperado, respuesta(200, "30 dias")) == []


def test_avisa_del_estado_distinto():
    esperado = {"estado": 422, "contiene": ["pedido_id"]}
    r = respuesta(200, "pedido_id")
    assert motivos_de_falla(esperado, r) == [
        "estado 200, se esperaba 422"
    ]


def test_avisa_de_lo_que_falta_y_de_lo_que_sobra():
    esperado = {"estado": 200, "contiene": ["a"],
                "no_contiene": ["b"]}
    motivos = motivos_de_falla(esperado, respuesta(200, "b"))
    assert motivos == ["falta 'a'", "no debia aparecer 'b'"]


def test_compara_las_fuentes_cuando_se_piden():
    esperado = {"estado": 200, "fuentes": []}
    datos = {"fuentes": ["manual.pdf"]}
    r = respuesta(200, "", datos)
    assert motivos_de_falla(esperado, r) == [
        "fuentes ['manual.pdf'], se esperaba []"
    ]


def test_contrato_los_motivos_son_una_lista_de_textos():
    esperado = {"estado": 200, "contiene": ["x"], "fuentes": []}
    sin_fuentes = {"fuentes": []}
    for r in (respuesta(500, ""), respuesta(200, "x", sin_fuentes)):
        motivos = motivos_de_falla(esperado, r)
        assert isinstance(motivos, list)
        assert all(isinstance(m, str) for m in motivos)


def test_la_huella_cambia_si_cambia_un_escenario():
    uno = [{"id": "MP-01", "esperado": {"estado": 200}}]
    otro = [{"id": "MP-01", "esperado": {"estado": 201}}]
    assert huella(uno) == huella(list(uno))
    assert huella(uno) != huella(otro)


# Las dos siguientes prueban lo que Lucerna (antes ALINEA) agrego al ejecutor.


def test_los_escenarios_de_la_interfaz_van_a_su_cliente():
    pedidas = []

    def cliente(nombre):
        def request(metodo, ruta, json=None):
            pedidas.append((nombre, metodo, ruta))
            return respuesta(200, "ok")

        return SimpleNamespace(request=request)

    matriz = [
        {"id": "MP-01", "tipo": "valido", "esperado": {"estado": 200},
         "peticion": {"metodo": "GET", "ruta": "/lecciones/chunking"}},
        {"id": "MP-02", "tipo": "valido", "esperado": {"estado": 200},
         "peticion": {"app": "interfaz", "metodo": "GET", "ruta": "/"}},
    ]
    ejecutar(cliente("api"), matriz, cliente("interfaz"))
    assert pedidas == [
        ("api", "GET", "/lecciones/chunking"),
        ("interfaz", "GET", "/"),
    ]


def test_un_500_en_memoria_llega_como_respuesta(monkeypatch):
    rota = FastAPI()

    @rota.get("/")
    def raiz():
        raise RuntimeError("defecto")

    monkeypatch.setitem(sys.modules, "app_rota", SimpleNamespace(app=rota))
    monkeypatch.setitem(APPS, "api", "app_rota")
    matriz = [{"id": "MP-01", "tipo": "valido", "esperado": {"estado": 200},
               "peticion": {"metodo": "GET", "ruta": "/"}}]
    [r] = ejecutar(abrir_cliente(), matriz)
    assert r["estado"] == 500
    assert r["motivos"] == ["estado 500, se esperaba 200"]
