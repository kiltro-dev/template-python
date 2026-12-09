"""Memoria por sesión (Bloque 22), charla sin búsqueda, camino en la traza y registros sin texto."""

import json
import logging

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableLambda

from servicio import cadena, conversacion, observabilidad
from servicio.main import app
from servicio.rag import cadenas

cliente = TestClient(app)
SESION = "sesion-de-prueba-01"
MENSAJES = [
    HumanMessage("¿Qué tamaño de chunk usar?"),
    AIMessage("Depende de tus datos.\nMide antes de decidir."),
]


@pytest.fixture(autouse=True)
def memoria_limpia():
    conversacion._historiales.clear()
    yield
    conversacion._historiales.clear()


@pytest.mark.parametrize("mensaje", ["hola", "Hola, me llamo Ignacio", "¿Qué te pasó?",
                                     "q te paso", "¿Estás alucinando?", "muchas gracias",
                                     "hola soy Ana"])
def test_charla(mensaje):
    assert conversacion.es_charla(cadena.normalizar(mensaje))


@pytest.mark.parametrize("mensaje", ["hola, ¿qué es un embedding?", "soy nuevo, ¿cómo parto?",
                                     "¿cómo me llamo?", "donde puedo ordenar una pizza"])
def test_no_es_charla(mensaje):
    assert not conversacion.es_charla(cadena.normalizar(mensaje))


def test_un_mensaje_corto_se_busca_con_la_pregunta_anterior():
    assert conversacion.consulta_de_busqueda("¿y por qué?", MENSAJES) == (
        "¿Qué tamaño de chunk usar? ¿y por qué?"
    )
    assert conversacion.consulta_de_busqueda("¿y por qué?", []) == "¿y por qué?"


def test_un_mensaje_largo_se_busca_solo():
    largo = "pero como tan charcha, como q me responde mejor chatgpt"
    assert conversacion.consulta_de_busqueda(largo, MENSAJES) == largo


def test_el_prompt_del_modulo_3_conserva_su_forma():
    fragmentos = [{"fuente": "a.md", "texto": "uno"}]
    assert cadena.construir_prompt("¿p?", fragmentos) == (
        f"{cadena.INSTRUCCION}\nContexto:\n- uno\nPregunta: ¿p?"
    )


# ---------- Memoria por sesión (Bloque 22) ----------

def test_la_misma_sesion_devuelve_el_mismo_historial():
    historial = conversacion.obtener_historial(SESION)
    historial.add_user_message("hola")
    assert conversacion.obtener_historial(SESION) is historial
    assert conversacion.obtener_historial("otra-sesion-02") is not historial


def test_sin_sesion_no_se_recuerda_nada():
    conversacion.obtener_historial(None).add_user_message("secreto")
    assert conversacion.obtener_historial(None).messages == []
    assert not conversacion._historiales


def test_borrar_olvida_la_sesion():
    conversacion.obtener_historial(SESION).add_user_message("hola")
    assert conversacion.borrar(SESION) is True
    assert conversacion.obtener_historial(SESION).messages == []
    assert conversacion.borrar("nunca-existio-01") is False


def test_la_memoria_tiene_tope_de_sesiones_y_de_mensajes(monkeypatch):
    monkeypatch.setattr(conversacion, "MAX_SESIONES", 3)
    for n in range(5):
        conversacion.obtener_historial(f"sesion-numero-{n}")
    assert list(conversacion._historiales) == [f"sesion-numero-{n}" for n in (2, 3, 4)]
    historial = conversacion.obtener_historial("sesion-larga-01")
    for n in range(30):
        historial.add_user_message(f"m{n}")
    conversacion.recortar(historial)
    assert len(historial.messages) == conversacion.MAX_MENSAJES
    assert historial.messages[-1].content == "m29"


def grabador(respuesta):
    """Modelo falso que guarda los mensajes que recibió y responde `respuesta`."""
    recibidos = []

    def modelo(valor):
        recibidos.append(valor.to_messages())
        return AIMessage(respuesta)

    return RunnableLambda(modelo), recibidos


def test_el_segundo_turno_recibe_el_primero(monkeypatch):
    modelo, recibidos = grabador("Respuesta.")
    cadenas.generar("me llamo Ana", "- dato", SESION, cadena.SIN_INFORMACION, modelo=modelo)
    cadenas.generar("¿cómo me llamo?", "- dato", SESION, cadena.SIN_INFORMACION, modelo=modelo)
    segundo = [(m.type, m.content) for m in recibidos[1]]
    assert ("human", "me llamo Ana") in segundo
    assert ("ai", "Respuesta.") in segundo
    assert segundo[-1][0] == "human" and "¿cómo me llamo?" in segundo[-1][1]
    # La memoria guarda la pregunta, no el contexto recuperado.
    assert all("Contexto:" not in m.content for m in conversacion.obtener_historial(SESION).messages)


def test_dos_sesiones_no_se_mezclan():
    modelo, recibidos = grabador("ok")
    cadenas.generar("me llamo Ana", "- x", "sesion-de-ana-01", cadena.SIN_INFORMACION, modelo=modelo)
    cadenas.generar("¿cómo me llamo?", "- x", "sesion-de-luis-1", cadena.SIN_INFORMACION, modelo=modelo)
    assert "me llamo Ana" not in [m.content for m in recibidos[1]]


class Curso:
    titulo = "Con Fuente"
    descripcion = "Un curso."


def test_la_sugerencia_reemplaza_la_frase_de_no_encuentro_en_la_memoria():
    modelo, _ = grabador("Aún no me dijiste tu nombre.")
    historial = conversacion.obtener_historial(SESION)
    historial.add_user_message("¿cómo me llamo?")
    historial.add_ai_message(cadena.SIN_INFORMACION)  # lo que dejó generar()
    texto = cadenas.sugerir("¿cómo me llamo?", Curso, ["Lección"], SESION, modelo=modelo)
    assert texto == "Aún no me dijiste tu nombre."
    assert [m.content for m in historial.messages] == ["¿cómo me llamo?", texto]


def test_la_charla_se_agrega_a_la_memoria():
    modelo, recibidos = grabador("¡Hola!")
    cadenas.sugerir("hola", Curso, ["Lección"], SESION, modelo=modelo)
    assert [m.type for m in conversacion.obtener_historial(SESION).messages] == ["human", "ai"]
    assert recibidos[0][-1].content == "Mensaje: hola"


# ---------- Camino en la traza ----------

class ModeloFijo:
    nombre = "fijo"

    def __init__(self, texto):
        self.texto = texto

    def generar(self, prompt):
        return self.texto


def caminos(monkeypatch, pregunta, modelo, fragmentos, sesion=None):
    buscadas = []

    def recuperar(consulta):
        buscadas.append(consulta)
        return fragmentos

    monkeypatch.setattr(cadena, "recuperar", recuperar)
    with observabilidad.traza("traza-camino-01") as datos:
        cadena.ejecutar(pregunta, modelo, sesion)
    return datos, buscadas


def test_la_charla_no_busca(monkeypatch):
    datos, buscadas = caminos(monkeypatch, "hola", ModeloFijo("x"), [])
    assert buscadas == []
    assert datos["camino"] == "charla"


def test_la_pregunta_de_seguimiento_busca_con_la_anterior(monkeypatch):
    conversacion.obtener_historial(SESION).add_message(MENSAJES[0])
    conversacion.obtener_historial(SESION).add_message(MENSAJES[1])
    frag = [{"fuente": "chunking.md", "texto": "Trozos."}]
    datos, buscadas = caminos(monkeypatch, "¿y por qué?", ModeloFijo("Porque sí."), frag, SESION)
    assert buscadas == ["¿Qué tamaño de chunk usar? ¿y por qué?"]
    assert datos["camino"] == "respuesta"
    assert datos["memoria_mensajes"] == 2
    assert datos["pregunta_len"] == len("¿y por qué?")


@pytest.mark.parametrize("fragmentos, camino", [
    ([], "sin_material"),
    ([{"fuente": "a.md", "texto": "x"}], "abstencion_modelo"),
])
def test_camino_de_las_abstenciones(monkeypatch, fragmentos, camino):
    datos, _ = caminos(monkeypatch, "¿algo del curso?", ModeloFijo(cadena.SIN_INFORMACION), fragmentos)
    assert datos["camino"] == camino


def test_un_modelo_con_memoria_recibe_la_sesion(monkeypatch):
    llamadas = []

    class ConMemoria(ModeloFijo):
        def responder(self, pregunta, fragmentos, sesion=None):
            llamadas.append((pregunta, fragmentos, sesion))
            return "Con memoria."

    frag = [{"fuente": "a.md", "texto": "x"}]
    monkeypatch.setattr(cadena, "recuperar", lambda consulta: frag)
    texto, fuentes = cadena.ejecutar("¿qué es un chunk?", ConMemoria("no se usa"), SESION)
    assert (texto, fuentes) == ("Con memoria.", ["a.md"])
    assert llamadas == [("¿qué es un chunk?", frag, SESION)]


# ---------- API ----------

def test_la_api_valida_la_sesion():
    for mala in ["corta", "con espacios y símbolos!", "x" * 65]:
        r = cliente.post("/consultas", json={"pregunta": "hola", "sesion": mala})
        assert r.status_code == 422, mala
    assert cliente.post("/consultas", json={"pregunta": "hola", "sesion": SESION}).status_code == 200
    assert cliente.post("/consultas", json={"pregunta": "hola"}).status_code == 200


def test_la_api_entrega_la_sesion_a_la_cadena(monkeypatch):
    recibidas = []

    def ejecutar(pregunta, modelo=None, sesion=None):
        recibidas.append(sesion)
        return cadena.SIN_INFORMACION, []

    monkeypatch.setattr(cadena, "ejecutar", ejecutar)
    cliente.post("/consultas", json={"pregunta": "¿y por qué?", "sesion": SESION})
    assert recibidas == [SESION]


def test_delete_olvida_la_sesion_y_valida_el_formato():
    conversacion.obtener_historial(SESION).add_user_message("hola")
    assert cliente.delete(f"/sesiones/{SESION}").status_code == 204
    assert conversacion.obtener_historial(SESION).messages == []
    assert cliente.delete(f"/sesiones/{SESION}").status_code == 204  # idempotente
    assert cliente.delete("/sesiones/x").status_code == 422


PREGUNTA = "¿Qué tamaño de chunk usar en mi reglamento?"


def test_los_registros_no_llevan_el_texto_ni_la_memoria(caplog):
    conversacion.obtener_historial(SESION).add_message(MENSAJES[0])
    conversacion.obtener_historial(SESION).add_message(MENSAJES[1])
    caplog.set_level(logging.INFO, logger="servicio.traza")
    r = cliente.post("/consultas", json={"pregunta": PREGUNTA, "sesion": SESION})
    assert r.status_code == 200
    lineas = [registro.getMessage() + json.dumps(getattr(registro, "datos", {}), ensure_ascii=False)
              for registro in caplog.records]
    assert lineas
    for texto in [PREGUNTA, MENSAJES[0].content, SESION]:
        assert not any(texto in linea for linea in lineas), texto
    datos = [getattr(registro, "datos", {}) for registro in caplog.records][-1]
    assert datos["pregunta_len"] == len(PREGUNTA)
    assert datos["camino"] == "respuesta"
