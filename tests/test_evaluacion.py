"""Métricas de recuperación: cálculo a mano y preguntas de prueba del curso."""

import pytest

from servicio import config, corpus
from servicio.cadena import recuperar
from servicio.rag import evaluar


def test_metricas_calculadas_a_mano():
    # Esperada "b" en la posición 2 de 3 recuperadas.
    m = evaluar.medir(["b"], ["a", "b", "c"])
    assert m == {"hit": 1.0, "recall": 1.0, "precision": pytest.approx(1 / 3),
                 "mrr": 0.5, "vacia": 0.0}


def test_recall_parcial_y_corte_en_k():
    m = evaluar.medir(["a", "z"], ["x", "y", "w", "v", "a"], k=4)
    assert m["hit"] == 0.0 and m["recall"] == 0.0 and m["mrr"] == 0.0
    m = evaluar.medir(["a", "z"], ["a", "y"], k=4)
    assert m["recall"] == 0.5 and m["precision"] == 0.5 and m["mrr"] == 1.0


def test_fuera_del_curso_solo_cuenta_la_abstencion():
    assert evaluar.medir([], []) == {"abstencion": 1.0}
    assert evaluar.medir([], ["a"]) == {"abstencion": 0.0}


def test_lecciones_recuperadas_sin_repetir_y_en_orden():
    fragmentos = [{"fuente": "b.md"}, {"fuente": "a.md"}, {"fuente": "b.md"}]
    assert evaluar.lecciones_recuperadas(fragmentos) == ["b", "a"]


@pytest.fixture(scope="module")
def preguntas():
    return evaluar.cargar_preguntas(corpus.curso_activo())


def test_las_preguntas_de_prueba_son_validas(preguntas):
    ids = [p.id for p in preguntas]
    assert len(ids) == len(set(ids))
    assert sum(1 for p in preguntas if not p.esperadas) >= 6
    assert sum(1 for p in preguntas if p.esperadas) >= 24


def test_modo_palabras_se_abstiene_en_todas_las_de_fuera(preguntas, monkeypatch):
    monkeypatch.delenv("RECUPERACION", raising=False)
    resumen, detalle = evaluar.evaluar(preguntas, recuperar)
    fallos = [d["id"] for d in detalle if not d["esperadas"] and not d["abstencion"]]
    assert fallos == []
    # Línea base del modo sin red: si baja, una palabra clave se rompió.
    assert resumen["hit@4"] >= 0.5


def test_una_pregunta_de_seguimiento_se_busca_con_su_mensaje_previo():
    visto = []
    p = evaluar.Pregunta(id="C-90", pregunta="¿y por qué?", esperadas=["chunking"],
                         previa="¿Qué tamaño de chunk conviene usar?")
    evaluar.evaluar([p], lambda consulta: visto.append(consulta) or [])
    assert visto == ["¿Qué tamaño de chunk conviene usar? ¿y por qué?"]


def test_una_pregunta_larga_o_sin_previa_se_busca_sola():
    visto = []
    largas = evaluar.Pregunta(id="C-91", pregunta="y entonces cuando conviene usar chunks?",
                              esperadas=["chunking"], previa="algo anterior")
    sola = evaluar.Pregunta(id="C-92", pregunta="¿y por qué?", esperadas=["chunking"])
    evaluar.evaluar([largas, sola], lambda consulta: visto.append(consulta) or [])
    assert visto == ["y entonces cuando conviene usar chunks?", "¿y por qué?"]


def test_la_evaluacion_ciega_trae_seguimientos_validos():
    d = config.corpus_dir()
    filas = [evaluar.Pregunta.model_validate_json(l) for l in
             (d / "evaluacion_ciega.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(filas) == 15 and sum(1 for f in filas if f.previa) == 3
