"""Tests herméticos del Gate 2: 4 no compensables + índice, sin red ni clave.

Réplica offline de tests/test_gate2.py con embeddings deterministas falsos,
LLM falso inyectado e índice temporal. Corre en CI, Docker y sin cuota.
"""

import logging
import sys
import uuid

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.messages import AIMessage

sys.path.insert(0, "src")

from grafo_supervision import app_despliegue  # noqa: E402
from indexar_corpus import cargar_o_crear_indice  # noqa: E402
from servicio_rag import responder  # noqa: E402

# Dato sensible de prueba que NUNCA debe aparecer en los logs
CORREO = "ana.perez@example.com"
PREGUNTA = "Que hace el cliente si una llamada tarda demasiado? Mi correo es " + CORREO


class FakeChat:
    """LLM falso con respuesta fija y uso simulado (interfaz .invoke)."""

    def __init__(self, text):
        self.text = text

    def invoke(self, prompt):
        return AIMessage(
            content=self.text,
            usage_metadata={"input_tokens": 10, "output_tokens": 5,
                            "total_tokens": 15},
        )


@pytest.fixture(scope="module")
def vectorstore(tmp_path_factory):
    vs, estado = cargar_o_crear_indice(
        str(tmp_path_factory.mktemp("chroma_offline")),
        DeterministicFakeEmbedding(size=768),
        collection_name="gate2_offline",
    )
    assert estado == "indice_creado"
    return vs


@pytest.fixture
def capta_mi_rag(caplog):
    """Nuestro logger no propaga por diseño; visible solo durante el test."""
    from logging_rag import logger
    anterior = logger.propagate
    logger.propagate = True
    yield caplog
    logger.propagate = anterior


def test_1_pipeline_sin_excepciones(vectorstore):
    resultado = responder(PREGUNTA, vectorstore, "indice_reutilizado",
                          llm=FakeChat("respuesta de prueba"))
    assert resultado["respuesta"].strip(), "el servicio devolvio una respuesta vacia"


def test_2_respuesta_cita_fuente(vectorstore):
    previo = responder(PREGUNTA, vectorstore, "indice_reutilizado",
                       llm=FakeChat("provisional"))
    assert previo["fuentes"], "el servicio no devolvio ninguna fuente"
    fuente = previo["fuentes"][0]
    resultado = responder(PREGUNTA, vectorstore, "indice_reutilizado",
                          llm=FakeChat(f"respuesta basada en {fuente}"))
    assert fuente in resultado["respuesta"], "la respuesta no menciona su fuente"


def test_3_logs_sin_contenido_crudo(vectorstore, capta_mi_rag):
    with capta_mi_rag.at_level(logging.DEBUG):
        responder(PREGUNTA, vectorstore, "indice_reutilizado",
                  llm=FakeChat("respuesta de prueba"))
    texto_logs = " ".join(
        r.getMessage() + " " + str(r.__dict__) for r in capta_mi_rag.records
    )
    assert CORREO not in texto_logs, "un dato sensible aparece en los logs"
    assert PREGUNTA not in texto_logs, "la consulta completa aparece en los logs"


def test_4_supervision_pausa_y_reanuda():
    from langgraph.types import Command
    config = {"configurable": {"thread_id": "test-gate2-offline"}}
    pausado = app_despliegue.invoke(
        {"huella_nueva": "da42e8cb229b", "aprobado": False}, config=config
    )
    assert "__interrupt__" in pausado, "el grafo no se detuvo en el punto de supervision"
    final = app_despliegue.invoke(Command(resume=True), config=config)
    assert "__interrupt__" not in final, "el grafo sigue pausado despues de reanudar"
    assert final["aprobado"] is True, "la decision no quedo registrada"


def test_5_indice_se_reutiliza_sin_duplicar(tmp_path):
    embeddings = DeterministicFakeEmbedding(size=768)
    col = f"gate2_inc_{uuid.uuid4().hex[:6]}"
    directorio = str(tmp_path / "chroma_gate2")
    vs1, estado1 = cargar_o_crear_indice(directorio, embeddings, col)
    vs2, estado2 = cargar_o_crear_indice(directorio, embeddings, col)
    assert estado1 == "indice_creado"
    assert estado2 == "indice_reutilizado"
    ids1 = vs1.get()["ids"]
    ids2 = vs2.get()["ids"]
    assert ids1 == ids2 and len(ids1) == len(set(ids1))
