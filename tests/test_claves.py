"""Varias claves de Gemini, enfriamiento y respaldo en ejecución (BL-1 / R-11).

Sin red ni claves reales: el proveedor es un doble que falla como Gemini.
"""

import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from servicio import claves, config, observabilidad, respaldo, seguridad
from servicio.main import app
from servicio.rag import cadenas, embeddings

cliente = TestClient(app, raise_server_exceptions=False)

PREGUNTA = "¿Qué tamaño de chunk usar?"
UNA, DOS = "clave-de-prueba-uno", "clave-de-prueba-dos"
DIARIA = "429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier"
POR_MINUTO = "429 RESOURCE_EXHAUSTED quotaId: GenerateRequestsPerMinutePerProjectPerModel-FreeTier"
INVALIDA = "400 INVALID_ARGUMENT API key not valid. Please pass a valid API key. API_KEY_INVALID"


class Reloj:
    ahora = 1000.0

    def __call__(self):
        return self.ahora


@pytest.fixture
def reloj(monkeypatch):
    falso = Reloj()
    monkeypatch.setattr(claves, "reloj", falso)
    return falso


@pytest.fixture
def dos_claves(monkeypatch):
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEYS", f"{UNA}, {DOS}")
    monkeypatch.delenv("PERMITIR_RESPALDO", raising=False)


def proveedor(monkeypatch, fallos, texto="Usa trozos medianos."):
    """Gemini de mentira: `fallos` dice con qué mensaje falla cada clave."""
    llamadas = []

    def modelo(clave, nombre=None):
        def invocar(_):
            llamadas.append(clave)
            if clave in fallos:
                raise RuntimeError(fallos[clave])
            return AIMessage(content=texto)

        return RunnableLambda(invocar)

    monkeypatch.setattr(cadenas, "modelo_chat", modelo)
    return llamadas


def preguntar(**extra):
    return cliente.post("/consultas", json={"pregunta": PREGUNTA, **extra})


# --- Configuración ------------------------------------------------------


def test_con_una_sola_clave_todo_sigue_igual(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", UNA)
    assert config.claves_modelo() == (UNA,)
    assert config.clave_modelo() == UNA and config.modelo_configurado()


def test_las_dos_variables_se_suman_sin_repetir(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEYS", f" {UNA},{DOS},, ")
    monkeypatch.setenv("GEMINI_API_KEY", DOS)
    assert config.claves_modelo() == (UNA, DOS)


def test_solo_la_lista_ya_cuenta_como_configurado(dos_claves):
    assert config.modelo_configurado()
    assert respaldo.elegir_modelo().nombre == "real"


# --- Rotación y enfriamiento --------------------------------------------


@pytest.mark.parametrize("fallo", [DIARIA, POR_MINUTO, INVALIDA])
def test_una_clave_que_falla_pasa_a_la_siguiente(dos_claves, monkeypatch, fallo):
    llamadas = proveedor(monkeypatch, {UNA: fallo})
    r = preguntar()
    assert r.status_code == 200 and r.json()["respuesta"] == "Usa trozos medianos."
    assert llamadas == [UNA, DOS]
    assert "aviso" not in r.json() and "modelo" not in r.json()


def test_la_clave_enfriada_no_se_golpea_y_vuelve_al_pasar_el_plazo(dos_claves, monkeypatch, reloj):
    llamadas = proveedor(monkeypatch, {UNA: POR_MINUTO})
    preguntar()
    preguntar()
    assert llamadas == [UNA, DOS, DOS]
    reloj.ahora += claves.ENFRIAMIENTO_S["cuota_minuto"] + 1
    preguntar()
    assert llamadas[-2:] == [UNA, DOS]


def test_un_fallo_del_proveedor_tambien_rota_pero_no_enfria(dos_claves, monkeypatch):
    llamadas = proveedor(monkeypatch, {UNA: "503 UNAVAILABLE"})
    r = preguntar()
    assert r.status_code == 200 and r.json()["respuesta"] == "Usa trozos medianos."
    assert llamadas == [UNA, DOS]
    assert claves.en_enfriamiento() == 0
    preguntar()
    assert llamadas[-2:] == [UNA, DOS]  # la próxima consulta la vuelve a probar


def modelos_falsos(monkeypatch, falla):
    """Gemini de mentira por modelo: `falla(clave, nombre)` da el mensaje de error o None."""
    llamadas = []

    def modelo(clave, nombre=None):
        def invocar(_):
            llamadas.append((clave, nombre))
            mensaje = falla(clave, nombre)
            if mensaje:
                raise RuntimeError(mensaje)
            return AIMessage(content=f"Responde {nombre}.")

        return RunnableLambda(invocar)

    monkeypatch.setattr(cadenas, "modelo_chat", modelo)
    return llamadas


def test_si_el_proveedor_falla_con_todas_las_claves_pasa_al_modelo_de_respaldo(dos_claves, monkeypatch):
    monkeypatch.setenv("MODELOS_RESPALDO", "respaldo-a,respaldo-b")
    llamadas = modelos_falsos(
        monkeypatch, lambda clave, nombre: "503 UNAVAILABLE" if nombre == config.modelo_generacion() else None
    )
    r = preguntar().json()
    assert r["respuesta"] == "Responde respaldo-a." and "aviso" not in r
    principal = config.modelo_generacion()
    assert llamadas == [(UNA, principal), (DOS, principal), (UNA, "respaldo-a")]


def test_si_todo_falla_por_el_proveedor_entra_el_respaldo_con_su_aviso(dos_claves, monkeypatch):
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    monkeypatch.setenv("MODELOS_RESPALDO", "respaldo-a")
    llamadas = modelos_falsos(monkeypatch, lambda clave, nombre: "503 UNAVAILABLE")
    r = preguntar().json()
    assert r["modelo"] == "respaldo" and "no está disponible" in r["aviso"]
    assert len(llamadas) == 4  # 2 claves x 2 modelos
    assert claves.en_enfriamiento() == 0


def test_si_todo_falla_por_el_proveedor_sin_respaldo_es_503(dos_claves, monkeypatch):
    modelos_falsos(monkeypatch, lambda clave, nombre: "503 UNAVAILABLE")
    r = preguntar()
    assert r.status_code == 503 and r.json()["codigo"] == "modelo_no_disponible"


def test_la_cuota_agotada_no_pasa_a_los_modelos_de_respaldo(dos_claves, monkeypatch):
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    llamadas = modelos_falsos(monkeypatch, lambda clave, nombre: DIARIA)
    r = preguntar().json()
    assert r["modelo"] == "respaldo" and "por hoy" in r["aviso"]
    assert len(llamadas) == 2  # la cuota ya está dicha: no se gastan intentos en otros modelos


def test_no_se_empieza_otro_intento_pasado_el_plazo(dos_claves, monkeypatch, reloj):
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")

    def lento(clave, nombre):
        reloj.ahora += cadenas.TIMEOUT_S  # cada intento se demora el máximo
        return "504 DEADLINE_EXCEEDED"

    llamadas = modelos_falsos(monkeypatch, lento)
    assert preguntar().json()["modelo"] == "respaldo"
    assert len(llamadas) == 2  # 0 s y 10 s; a los 20 s ya no cabe otro antes del corte


def test_la_cuota_de_chat_no_enfria_los_embeddings(dos_claves, monkeypatch):
    proveedor(monkeypatch, {UNA: DIARIA})
    preguntar()
    assert claves.rotar("embeddings", lambda clave: clave) == UNA


def test_una_clave_invalida_queda_fuera_para_todo(dos_claves, monkeypatch):
    proveedor(monkeypatch, {UNA: INVALIDA})
    preguntar()
    assert claves.rotar("embeddings", lambda clave: clave) == DOS


# --- Todas agotadas -----------------------------------------------------


def test_todas_agotadas_sin_respaldo_sigue_siendo_503(dos_claves, monkeypatch):
    proveedor(monkeypatch, {UNA: DIARIA, DOS: DIARIA})
    r = preguntar()
    assert r.status_code == 503 and r.json()["codigo"] == "modelo_no_disponible"
    assert UNA not in r.text and DOS not in r.text


@pytest.mark.parametrize("fallo, frase", [
    (DIARIA, "por hoy"), (POR_MINUTO, "en un minuto"), (INVALIDA, "no está disponible"),
])
def test_todas_agotadas_con_respaldo_copia_el_pasaje_y_avisa(dos_claves, monkeypatch, fallo, frase):
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    llamadas = proveedor(monkeypatch, {UNA: fallo, DOS: fallo})
    r = preguntar()
    datos = r.json()
    assert r.status_code == 200 and datos["modelo"] == "respaldo"
    assert frase in datos["aviso"] and "modelo simulado" in datos["aviso"]
    from servicio import cadena

    pasaje = next(e for e in cadena.MANUAL if e["fuente"] == datos["fuentes"][0])
    assert datos["respuesta"] == pasaje["texto"] and len(datos["fuentes"]) == 1
    preguntar()
    assert llamadas == [UNA, DOS]  # la segunda consulta no golpea claves enfriadas


def test_el_respaldo_queda_en_la_memoria(dos_claves, monkeypatch):
    from servicio import conversacion

    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    proveedor(monkeypatch, {UNA: DIARIA, DOS: DIARIA})
    respuesta = preguntar(sesion="sesion-respaldo-01").json()["respuesta"]
    mensajes = conversacion.obtener_historial("sesion-respaldo-01").messages
    assert [m.content for m in mensajes] == [PREGUNTA, respuesta]


def test_si_solo_la_orientacion_se_queda_sin_cuota_se_avisa(dos_claves, monkeypatch):
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    proveedor(monkeypatch, {UNA: DIARIA, DOS: DIARIA})
    r = cliente.post("/consultas", json={"pregunta": "hola"}).json()
    assert r["fuentes"] == [] and "sugerencia" not in r
    assert r["modelo"] == "respaldo" and "por hoy" in r["aviso"]


def test_sin_clave_y_con_respaldo_tambien_avisa(monkeypatch):
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    r = preguntar().json()
    assert r["modelo"] == "respaldo" and "modelo simulado" in r["aviso"]


def test_el_modelo_simulado_pedido_no_avisa():
    r = preguntar().json()
    assert "aviso" not in r and "modelo" not in r


# --- Embeddings ---------------------------------------------------------


class Embebedor:
    def __init__(self, clave, fallos, llamadas):
        self.clave, self.fallos, self.llamadas = clave, fallos, llamadas

    def embed_query(self, texto):
        self.llamadas.append(self.clave)
        if self.clave in self.fallos:
            raise RuntimeError(self.fallos[self.clave])
        return [1.0]

    def embed_documents(self, textos):
        return [self.embed_query(t) for t in textos]


def embebedor(monkeypatch, fallos):
    llamadas = []
    monkeypatch.setattr(embeddings, "cliente_gemini",
                        lambda clave: Embebedor(clave, fallos, llamadas))
    return llamadas


def test_la_consulta_se_embebe_con_la_siguiente_clave(dos_claves, monkeypatch):
    llamadas = embebedor(monkeypatch, {UNA: DIARIA})
    assert embeddings.EmbeddingsGemini().embed_query("hola") == [1.0]
    assert embeddings.EmbeddingsGemini().embed_query("hola") == [1.0]
    assert llamadas == [UNA, DOS, DOS]


def test_al_indexar_se_rota_antes_de_esperar(dos_claves, monkeypatch):
    esperas = []
    monkeypatch.setattr(embeddings.time, "sleep", esperas.append)
    embebedor(monkeypatch, {UNA: POR_MINUTO})
    assert embeddings.EmbeddingsGemini().embed_documents(["hola"]) == [[1.0]]
    assert esperas == []


def test_al_indexar_con_todas_limitadas_se_espera_como_antes(dos_claves, monkeypatch):
    esperas, fallos = [], {UNA: POR_MINUTO, DOS: POR_MINUTO}
    monkeypatch.setattr(embeddings.time, "sleep", lambda s: (esperas.append(s), fallos.clear()))
    embebedor(monkeypatch, fallos)
    assert embeddings.EmbeddingsGemini().embed_documents(["hola"]) == [[1.0]]
    assert esperas == [embeddings.ESPERA_429_S]


def test_sin_cuota_de_embeddings_la_recuperacion_cae_a_palabras(dos_claves, monkeypatch, tmp_path):
    from servicio import cadena
    from servicio.rag import recuperar

    monkeypatch.setenv("RECUPERACION", "vectorial")
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    embebedor(monkeypatch, {UNA: DIARIA, DOS: DIARIA})
    monkeypatch.setattr(recuperar, "motivo_no_disponible", lambda: None)
    monkeypatch.setattr(recuperar.indice, "cargar", lambda curso: None)
    with observabilidad.traza("traza-claves-01") as datos:
        assert cadena.recuperar(PREGUNTA)
    assert datos["recuperacion_activa"] == "palabras"
    assert datos["motivo_respaldo"] == "embeddings: ClavesAgotadas"


# --- Lo que se ve y lo que nunca sale -------------------------------------


def test_salud_cuenta_claves_y_enfriadas_sin_mostrarlas(dos_claves, monkeypatch):
    assert cliente.get("/salud").json()["claves"] == {"configuradas": 2, "en_enfriamiento": 0}
    proveedor(monkeypatch, {UNA: DIARIA})
    preguntar()
    r = cliente.get("/salud")
    assert r.json()["claves"] == {"configuradas": 2, "en_enfriamiento": 1}
    assert UNA not in r.text and DOS not in r.text


def test_sin_claves_salud_no_agrega_nada(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    assert "claves" not in cliente.get("/salud").json()


def test_la_traza_anota_el_indice_y_nunca_la_clave_ni_el_texto(dos_claves, monkeypatch):
    proveedor(monkeypatch, {UNA: DIARIA})
    with observabilidad.traza("traza-claves-02") as datos:
        claves.rotar("chat", lambda c: cadenas.modelo_chat(c).invoke("x"))
    assert datos["claves_enfriadas"] == [{"indice": 1, "uso": "chat", "motivo": "cuota_diaria"}]
    linea = json.dumps(datos)
    assert UNA not in linea and DOS not in linea


def test_ninguna_clave_de_la_lista_sale_en_una_respuesta(dos_claves):
    limpio = seguridad.limpiar_salida(f"a {UNA} b {DOS}")
    assert UNA not in limpio and DOS not in limpio


def test_compose_entrega_la_lista_al_contenedor():
    from pathlib import Path

    assert "GEMINI_API_KEYS: ${GEMINI_API_KEYS:-}" in Path("compose.yaml").read_text(encoding="utf-8")


def test_la_interfaz_pinta_el_aviso():
    from pathlib import Path

    js = Path("interfaz/static/js/componentes/chat/chat.js").read_text(encoding="utf-8")
    assert "res.datos.aviso" in js and "aviso-respaldo" in js
    assert ".aviso-respaldo" in Path("interfaz/static/css/chat.css").read_text(encoding="utf-8")
