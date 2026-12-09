"""RAG real sin red: fragmentar, indexar en Chroma, buscar y servir con dobles.

Los embeddings falsos cuentan palabras en un vector de 256 posiciones
(hash de cada palabra): textos que comparten palabras quedan cerca, que
es lo único que estas pruebas necesitan del modelo de embeddings. Entran
al servicio por el mismo envoltorio que usa el real (EmbeddingsGemini).
"""

import hashlib
import json
import logging
import os
import re

import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings

from servicio import cadena, corpus, observabilidad, respaldo
from servicio.main import app
from servicio.rag import cadenas, embeddings, fragmentar, indice
from servicio.rag import recuperar as rag_recuperar

cliente = TestClient(app, raise_server_exceptions=False)


def vector_falso(texto, dims=256):
    v = [0.0] * dims
    for palabra in re.findall(r"[a-záéíóúñ0-9]{5,}", texto.lower()):
        v[int(hashlib.md5(palabra.encode()).hexdigest(), 16) % dims] += 1.0
    return v


class EmbeddingsFalsos(Embeddings):
    def __init__(self):
        self.llamadas = {"documentos": 0, "consultas": 0}

    def embed_documents(self, texts):
        self.llamadas["documentos"] += len(texts)
        return [vector_falso(t) for t in texts]

    def embed_query(self, text):
        self.llamadas["consultas"] += 1
        return vector_falso(text)


@pytest.fixture
def embeddings_falsos(monkeypatch):
    falsos = EmbeddingsFalsos()
    envoltorio = embeddings.EmbeddingsGemini(base=falsos)
    monkeypatch.setattr(embeddings, "gemini", lambda: envoltorio)
    monkeypatch.setattr(embeddings.time, "sleep", lambda s: None)
    indice.olvidar()
    yield falsos
    indice.olvidar()


@pytest.fixture
def modo_vectorial(monkeypatch, tmp_path, embeddings_falsos):
    monkeypatch.setenv("INDICE_DIR", str(tmp_path))
    monkeypatch.setenv("RECUPERACION", "vectorial")
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setenv("UMBRAL", "0.2")
    monkeypatch.delenv("MODELO", raising=False)
    return embeddings_falsos


@pytest.fixture(scope="module")
def curso():
    return corpus.curso_activo()


def pregunta_de_chunking(curso):
    """Una pregunta hecha con palabras de la lección de chunking."""
    trozo = fragmentar.documentos_de(curso.leccion("chunking"))[1]
    return trozo.page_content[:400]


# --- Fragmentar (Bloque 24) ---


def test_cada_trozo_lleva_id_estable_y_su_fuente(curso):
    trozos = fragmentar.documentos(curso)
    ids = [t.id for t in trozos]
    assert len(ids) == len(set(ids))
    for t in trozos:
        assert re.match(r"^[a-z0-9-]+_c\d+$", t.id)
        assert t.page_content.startswith(f"{t.metadata['titulo']}\n\n")
        assert t.metadata["fuente"] == f"{t.metadata['leccion']}.md"
    assert [t.id for t in fragmentar.documentos(curso)] == ids


def test_ningun_trozo_pasa_del_tamano(curso):
    for t in fragmentar.documentos(curso):
        cuerpo = t.page_content.split("\n\n", 1)[1]
        assert len(cuerpo) <= fragmentar.TAMANO, t.id


# --- Índice en Chroma (Bloques 24 y 25) ---


def test_construir_y_cargar_el_indice(modo_vectorial, curso):
    resumen = indice.actualizar(curso)
    esperados = len(fragmentar.documentos(curso))
    assert resumen == {"nuevos": esperados, "cambiados": 0, "borrados": 0, "total": esperados}
    assert len(indice.cargar(curso).get()["ids"]) == esperados


def test_actualizar_de_nuevo_no_recalcula_nada(modo_vectorial, curso):
    indice.actualizar(curso)
    calculados = modo_vectorial.llamadas["documentos"]
    resumen = indice.actualizar(curso)
    assert (resumen["nuevos"], resumen["cambiados"], resumen["borrados"]) == (0, 0, 0)
    assert modo_vectorial.llamadas["documentos"] == calculados


def test_la_actualizacion_incremental_solo_toca_lo_que_cambio(modo_vectorial, curso, monkeypatch):
    indice.actualizar(curso)
    originales = fragmentar.documentos(curso)
    cambiado = originales[0].model_copy(update={"page_content": originales[0].page_content + " Texto nuevo."})
    nuevo = originales[1].model_copy(update={"id": "leccion-nueva_c0"})
    monkeypatch.setattr(fragmentar, "documentos", lambda c: [cambiado, nuevo] + originales[3:])
    calculados = modo_vectorial.llamadas["documentos"]
    resumen = indice.actualizar(curso)
    # nuevo (1) + cambiado (1) se calculan; los ids 1 y 2 originales sobran.
    assert (resumen["nuevos"], resumen["cambiados"], resumen["borrados"]) == (1, 1, 2)
    assert modo_vectorial.llamadas["documentos"] - calculados == 2
    assert len(indice.abrir(curso).get()["ids"]) == len(originales) - 2 + 1


def test_sin_indice_el_motivo_dice_como_construirlo(modo_vectorial, curso):
    with pytest.raises(indice.IndiceNoDisponible, match="python -m servicio.rag.indice"):
        indice.cargar(curso)


def test_un_indice_de_otro_modelo_esta_desactualizado(modo_vectorial, curso, monkeypatch):
    indice.actualizar(curso)
    indice.olvidar()
    monkeypatch.setenv("MODELO_EMBEDDING", "otro-modelo")
    with pytest.raises(indice.IndiceNoDisponible, match="desactualizado"):
        indice.cargar(curso)


def test_un_corpus_cambiado_deja_el_indice_desactualizado(modo_vectorial, curso, monkeypatch):
    indice.actualizar(curso)
    indice.olvidar()
    original = fragmentar.documentos(curso)
    monkeypatch.setattr(fragmentar, "documentos", lambda c: original[:-1])
    with pytest.raises(indice.IndiceNoDisponible, match="1 obsoletos"):
        indice.cargar(curso)


def test_un_indice_de_solo_lectura_se_abre_sobre_una_copia(modo_vectorial, curso, tmp_path):
    indice.actualizar(curso)
    indice.olvidar()
    indice._directorio_de_trabajo.cache_clear()
    carpeta = indice.ruta(curso)
    os.chmod(carpeta, 0o555)
    try:
        assert len(indice.cargar(curso).get()["ids"]) == len(fragmentar.documentos(curso))
    finally:
        os.chmod(carpeta, 0o755)


# --- Recuperación vectorial a través de la cadena y la API ---


def test_recuperar_vectorial_cumple_el_contrato(modo_vectorial, curso):
    indice.actualizar(curso)
    fragmentos = cadena.recuperar(pregunta_de_chunking(curso))
    assert fragmentos
    assert all(set(f) == {"fuente", "texto"} for f in fragmentos)
    assert "chunking.md" in [f["fuente"] for f in fragmentos]


def test_la_similitud_es_uno_menos_la_distancia_coseno(modo_vectorial, curso):
    indice.actualizar(curso)
    almacen = indice.cargar(curso)
    vector = vector_falso("tamaño de chunk para partir el reglamento", 256)
    (doc, similitud), *_ = rag_recuperar.buscar(almacen, vector, 3)
    (_, distancia), *_ = almacen.similarity_search_by_vector_with_relevance_scores(vector, k=3)
    assert similitud == pytest.approx(1.0 - distancia)
    sims = [s for _, s in rag_recuperar.buscar(almacen, vector, 3)]
    assert sims == sorted(sims, reverse=True)
    assert all(-1.0 <= s <= 1.0 for s in sims)


def test_la_traza_de_la_recuperacion_lleva_ids_y_similitudes(modo_vectorial, curso):
    indice.actualizar(curso)
    with observabilidad.traza("traza-recuperar-01") as datos:
        cadena.recuperar(pregunta_de_chunking(curso))
    assert datos["trozos"] and all(re.match(r"^[a-z0-9-]+_c\d+$", i) for i in datos["trozos"])
    assert len(datos["similitudes"]) == len(datos["trozos"])
    assert {"embed_consulta", "buscar"} <= set(datos["etapas_ms"])


def test_vectorial_sin_indice_responde_503_claro(modo_vectorial):
    r = cliente.post("/consultas", json={"pregunta": "¿Qué es un embedding?"})
    assert r.status_code == 503
    assert r.json()["codigo"] == "recuperacion_no_disponible"
    salud = cliente.get("/salud")
    assert salud.status_code == 503
    assert salud.json()["recuperacion"] == "vectorial"
    assert "no hay índice" in salud.json()["motivo"]


def test_vectorial_sin_clave_no_atiende(modo_vectorial, monkeypatch, curso):
    indice.actualizar(curso)
    monkeypatch.delenv("GEMINI_API_KEY")
    assert "GEMINI_API_KEY" in rag_recuperar.motivo_no_disponible()


def test_vectorial_con_indice_responde_y_cita(modo_vectorial, curso):
    indice.actualizar(curso)
    r = cliente.post("/consultas", json={"pregunta": pregunta_de_chunking(curso)})
    assert r.status_code == 200
    assert "chunking.md" in r.json()["fuentes"]
    assert cliente.get("/salud").json()["estado"] == "ok"


def test_bajo_el_umbral_se_abstiene(modo_vectorial, curso, monkeypatch):
    indice.actualizar(curso)
    monkeypatch.setenv("UMBRAL", "0.99")
    r = cliente.post("/consultas", json={"pregunta": "¿Qué tamaño de chunk usar?"})
    assert r.json() == {"respuesta": cadena.SIN_INFORMACION, "fuentes": []}


def test_modo_desconocido_es_un_error_de_configuracion(monkeypatch):
    monkeypatch.setenv("RECUPERACION", "magia")
    from servicio import config

    with pytest.raises(config.ConfiguracionIncompleta, match="RECUPERACION"):
        config.recuperacion()


def fallar_al_embeber(monkeypatch):
    class Limitado(Embeddings):
        def embed_documents(self, texts):
            return [vector_falso(t) for t in texts]

        def embed_query(self, text):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

    envoltorio = embeddings.EmbeddingsGemini(base=Limitado())
    monkeypatch.setattr(embeddings, "gemini", lambda: envoltorio)


def test_un_429_al_consultar_da_503_rapido_sin_respaldo(modo_vectorial, curso, monkeypatch):
    indice.actualizar(curso)
    fallar_al_embeber(monkeypatch)
    esperas = []
    monkeypatch.setattr(embeddings.time, "sleep", esperas.append)
    r = cliente.post("/consultas", json={"pregunta": "¿Qué tamaño de chunk usar?"})
    assert r.status_code == 503 and r.json()["codigo"] == "recuperacion_no_disponible"
    assert esperas == []


def test_con_respaldo_permitido_la_consulta_cae_a_palabras_a_la_vista(modo_vectorial, curso, monkeypatch):
    indice.actualizar(curso)
    fallar_al_embeber(monkeypatch)
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    with observabilidad.traza("traza-respaldo-01") as datos:
        fragmentos = cadena.recuperar("¿Qué tamaño de chunk usar?")
    assert fragmentos
    assert datos["recuperacion_activa"] == "palabras"
    assert datos["motivo_respaldo"] == "embeddings: RuntimeError"


def test_con_respaldo_permitido_y_sin_indice_salud_lo_dice(modo_vectorial, monkeypatch):
    monkeypatch.setenv("PERMITIR_RESPALDO", "1")
    salud = cliente.get("/salud")
    assert salud.status_code == 200
    assert salud.json()["recuperacion_activa"] == "palabras"
    assert "no hay índice" in salud.json()["motivo"]
    r = cliente.post("/consultas", json={"pregunta": "¿Qué tamaño de chunk usar?"})
    assert r.status_code == 200 and r.json()["fuentes"]


def test_con_el_indice_sano_la_traza_dice_vectorial(modo_vectorial, curso):
    indice.actualizar(curso)
    with observabilidad.traza("traza-vectorial-01") as datos:
        cadena.recuperar(pregunta_de_chunking(curso))
    assert datos["recuperacion_activa"] == "vectorial" and "motivo_respaldo" not in datos


# --- Embeddings: uso estimado y límite del plan gratuito ---


def test_embeber_anota_tiempo_y_uso_estimado(embeddings_falsos):
    with observabilidad.traza("traza-embeber-01") as datos:
        embeddings.gemini().embed_query("¿Qué es un embedding en este curso?")
    assert "embed_consulta" in datos["etapas_ms"]
    (uso,) = datos["gen_ai"]
    assert uso["operation.name"] == "embeddings" and uso["usage.input_tokens"] > 0


def test_los_documentos_se_embeben_en_tandas_con_pausa(embeddings_falsos, monkeypatch):
    pausas = []
    monkeypatch.setattr(embeddings.time, "sleep", pausas.append)
    textos = [f"texto numero {i}" for i in range(embeddings.LOTE * 2 + 1)]
    assert len(embeddings.gemini().embed_documents(textos)) == len(textos)
    assert len(pausas) == 2 and all(p > 0 for p in pausas)


def test_al_indexar_un_429_se_espera_y_se_reintenta(monkeypatch):
    esperas = []
    monkeypatch.setattr(embeddings.time, "sleep", esperas.append)

    class Limitado(Embeddings):
        intentos = 0

        def embed_documents(self, texts):
            Limitado.intentos += 1
            if Limitado.intentos < 3:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return [[1.0]] * len(texts)

        def embed_query(self, text):
            return [1.0]

    assert embeddings.EmbeddingsGemini(base=Limitado()).embed_documents(["hola"]) == [[1.0]]
    assert esperas == [embeddings.ESPERA_429_S] * 2


def test_la_cuota_diaria_no_se_espera(monkeypatch):
    esperas = []
    monkeypatch.setattr(embeddings.time, "sleep", esperas.append)

    class SinCuotaDiaria(Embeddings):
        def embed_documents(self, texts):
            raise RuntimeError("429 RESOURCE_EXHAUSTED EmbedContentRequestsPerDayPerUserPerProjectPerModel-FreeTier")

        def embed_query(self, text):
            raise RuntimeError("429 RESOURCE_EXHAUSTED EmbedContentRequestsPerDayPerUserPerProjectPerModel-FreeTier")

    with pytest.raises(RuntimeError, match="PerDay"):
        embeddings.EmbeddingsGemini(base=SinCuotaDiaria()).embed_query("hola")
    assert esperas == []


def test_una_consulta_no_espera_ante_un_429(monkeypatch):
    esperas = []
    monkeypatch.setattr(embeddings.time, "sleep", esperas.append)

    class Siempre429(Embeddings):
        def embed_documents(self, texts):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

        def embed_query(self, text):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

    with pytest.raises(RuntimeError, match="429"):
        embeddings.EmbeddingsGemini(base=Siempre429()).embed_query("hola")
    assert esperas == []


def test_un_error_que_no_es_429_no_se_reintenta(monkeypatch):
    class Roto(Embeddings):
        def embed_documents(self, texts):
            raise RuntimeError("400 clave inválida")

        def embed_query(self, text):
            raise RuntimeError("400 clave inválida")

    with pytest.raises(RuntimeError, match="400"):
        embeddings.EmbeddingsGemini(base=Roto()).embed_query("hola")


# --- Modelo real con doble ---


def test_el_modelo_real_sin_contexto_no_llama_al_proveedor(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")

    def no_llamar(*a, **k):
        raise AssertionError("no debía llamar al proveedor")

    monkeypatch.setattr(cadenas, "generar", no_llamar)
    vacio = "Instrucción.\nContexto:\n\nPregunta: x"
    assert respaldo.ModeloReal().generar(vacio) == cadena.SIN_INFORMACION
    assert respaldo.ModeloReal().responder("x", [], "sesion-de-prueba-01") == cadena.SIN_INFORMACION


def test_el_modelo_real_usa_langchain_y_traduce_sus_fallas(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    prompt = cadena.construir_prompt("x", [{"fuente": "a.md", "texto": "Dato."}])
    recibidos = []

    def generar(pregunta, contexto, sesion, sin_informacion):
        recibidos.append((pregunta, contexto, sesion))
        return "respuesta real"

    monkeypatch.setattr(cadenas, "generar", generar)
    assert respaldo.ModeloReal().generar(prompt) == "respuesta real"
    assert recibidos == [("x", "- Dato.", None)]
    fragmentos = [{"fuente": "a.md", "texto": "Dato."}]
    assert respaldo.ModeloReal().responder("y", fragmentos, "sesion-de-prueba-01") == "respuesta real"
    assert recibidos[-1] == ("y", "- Dato.", "sesion-de-prueba-01")

    def caido(*a, **k):
        raise cadenas.ErrorProveedor("chat: ServiceUnavailable")

    monkeypatch.setattr(cadenas, "generar", caido)
    with pytest.raises(respaldo.ModeloNoDisponible, match="ServiceUnavailable"):
        respaldo.ModeloReal().generar(prompt)


def test_un_fragmento_de_varias_lineas_queda_bajo_su_guion():
    prompt = cadena.construir_prompt("x", [{"fuente": "a.md", "texto": "Uno\n- dos"}])
    assert "- Uno\n  - dos" in prompt
    assert cadena.ModeloSimulado().generar(prompt) == "Uno"


# --- Observabilidad ---


def lineas_de_traza(caplog):
    return [r for r in caplog.records if r.name == "servicio.traza"]


def test_cada_peticion_deja_una_linea_con_su_trace_id(caplog):
    caplog.set_level(logging.INFO, logger="servicio.traza")
    r = cliente.post(
        "/consultas",
        json={"pregunta": "¿Qué tamaño de chunk usar?"},
        headers={"X-Request-ID": "prueba-trace-0001"},
    )
    assert r.headers["X-Request-ID"] == "prueba-trace-0001"
    (registro,) = lineas_de_traza(caplog)
    datos = registro.datos
    assert datos["trace_id"] == "prueba-trace-0001"
    assert datos["http.route"] == "/consultas"
    assert datos["http.status_code"] == 200
    assert datos["fuentes"] == ["chunking.md"]
    assert "recuperar" in datos["etapas_ms"]


def test_un_id_mal_formado_se_reemplaza():
    r = cliente.get("/salud", headers={"X-Request-ID": "<script>"})
    assert re.match(r"^[0-9a-f]{32}$", r.headers["X-Request-ID"])


def test_la_traza_no_guarda_texto_de_preguntas_ni_respuestas(caplog):
    caplog.set_level(logging.DEBUG)
    preguntas = ["¿Qué tamaño de chunk usar?", "¿Qué es un embedding?", "texto secreto xyz"]
    respuestas = [cliente.post("/consultas", json={"pregunta": p}).json() for p in preguntas]
    lineas = [observabilidad.FormatoJSON().format(r) for r in caplog.records]
    assert lineas
    for linea in lineas:
        for p in preguntas:
            assert p not in linea
        for r in respuestas:
            assert r["respuesta"] not in linea


def test_la_ruta_se_registra_como_plantilla(caplog):
    caplog.set_level(logging.INFO, logger="servicio.traza")
    cliente.get("/lecciones/chunking")
    cliente.get("/no-existe-esta-ruta-con-datos")
    rutas = [r.datos["http.route"] for r in lineas_de_traza(caplog)]
    assert rutas == ["/lecciones/{leccion_id}", "sin_ruta"]


def test_el_costo_usa_la_tabla_fechada():
    assert observabilidad.costo_usd("gemini-3.5-flash-lite", 1_000_000, 0) == 0.30
    assert observabilidad.costo_usd("gemini-3.5-flash-lite", 0, 1_000_000) == 2.50
    assert observabilidad.costo_usd("modelo-sin-precio", 10, 10) is None


def test_anotar_uso_acumula_tokens_y_costo():
    with observabilidad.traza("t-12345678") as datos:
        observabilidad.anotar_uso("chat", "gemini-3.5-flash-lite", 1000, 200, 50)
        observabilidad.anotar_uso("embeddings", "models/gemini-embedding-001", 10)
    assert [u["operation.name"] for u in datos["gen_ai"]] == ["chat", "embeddings"]
    assert datos["costo_usd"] == pytest.approx((1000 * 0.30 + 250 * 2.50 + 10 * 0.15) / 1e6)


def test_el_formato_es_json_de_una_linea():
    registro = logging.LogRecord("servicio.traza", logging.INFO, "", 0, "peticion", None, None)
    registro.datos = {"trace_id": "abc", "costo_usd": 0.0001}
    linea = observabilidad.FormatoJSON().format(registro)
    assert "\n" not in linea
    assert json.loads(linea)["trace_id"] == "abc"


# --- Caminos de falla (hallazgos de la prueba de caja negra) ---


def test_un_500_tambien_lleva_su_trace_id(monkeypatch, caplog):
    from servicio import logica

    def rota(pregunta):
        raise RuntimeError("detalle interno con datos")

    monkeypatch.setattr(logica, "responder", rota)
    caplog.set_level(logging.INFO, logger="servicio.traza")
    r = cliente.post("/consultas", json={"pregunta": "¿Qué es un embedding?"},
                     headers={"X-Request-ID": "traza-del-500-01"})
    assert r.status_code == 500
    assert r.json()["codigo"] == "error_interno"
    assert "detalle interno" not in r.text
    assert r.headers["X-Request-ID"] == "traza-del-500-01"
    (registro,) = lineas_de_traza(caplog)
    assert registro.datos["http.status_code"] == 500


def test_una_recuperacion_mal_configurada_da_503_con_motivo(monkeypatch):
    monkeypatch.setenv("RECUPERACION", "magia")
    r = cliente.get("/salud")
    assert r.status_code == 503
    assert r.json()["codigo"] == "configuracion_invalida"
    assert "RECUPERACION" in r.json()["mensaje"]


def test_una_recuperacion_mal_configurada_no_arranca(monkeypatch):
    monkeypatch.setenv("RECUPERACION", "magia")
    from servicio import config

    with pytest.raises(config.ConfiguracionIncompleta):
        with TestClient(app):
            pass


def test_un_indice_ilegible_da_503_no_500(modo_vectorial, curso):
    carpeta = indice.ruta(curso)
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "chroma.sqlite3").write_bytes(b"esto no es una base de datos")
    with pytest.raises(indice.IndiceNoDisponible, match="no se pudo leer"):
        indice.cargar(curso)
    r = cliente.post("/consultas", json={"pregunta": "¿Qué es un embedding?"})
    assert r.status_code == 503


def test_un_id_de_leccion_largo_es_entrada_invalida():
    r = cliente.get("/lecciones/" + "a" * 61)
    assert r.status_code == 422
    assert "a" * 61 not in r.text


def test_un_405_dice_que_metodos_se_aceptan():
    r = cliente.delete("/consultas")
    assert r.status_code == 405
    assert r.headers["Allow"] == "POST"
    assert r.json()["codigo"] == "metodo_no_permitido"
