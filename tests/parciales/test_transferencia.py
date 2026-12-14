"""Pruebas de la prueba de transferencia y de su verificador."""

import copy

import pytest

import registrar_transferencia as reg
import transferencia as t
import verificar_transferencia as ver


@pytest.fixture
def datos(monkeypatch):
    """Copias de los datos, para romperlas sin afectar a los reales."""
    obs = copy.deepcopy(t.OBSERVACIONES)
    pas = copy.deepcopy(t.PASADAS)
    monkeypatch.setattr(t, "OBSERVACIONES", obs)
    monkeypatch.setattr(t, "PASADAS", pas)
    return obs, pas


def test_los_datos_reales_cumplen_todo():
    """La pasada de la persona cumple la meta y el registro está al día."""
    assert ver.estructura()[0]
    assert ver.meta_cumplida()[0]
    assert ver.preguntas_coherentes()[0]
    assert ver.arreglos_aplicados()[0]
    assert ver.productos_declarados()[0]
    assert ver.registro_vigente()[0]


def test_la_meta_falla_si_la_pasada_hizo_preguntas(datos):
    _, pas = datos
    pas[-1]["preguntas_al_autor"] = 1
    ok, evidencia = ver.meta_cumplida()
    assert not ok and "1" in evidencia


def test_cumple_exige_respuesta_tiempo_y_cero_preguntas():
    base = {"numero": 1, "minutos": 10, "llego_a_respuesta": True,
            "preguntas_al_autor": 0}
    assert reg.cumple(base)
    assert not reg.cumple({**base, "llego_a_respuesta": False})
    assert not reg.cumple({**base, "minutos": t.META["minutos"] + 1})
    assert not reg.cumple({**base, "preguntas_al_autor": 1})


def test_la_huella_cambia_si_cambia_cualquier_dato(datos):
    antes = reg.huella()
    datos[0][0]["arreglo"] += " otra cosa"
    assert reg.huella() != antes
    ok, evidencia = ver.registro_vigente()
    assert not ok and "huella" in evidencia


def test_preguntas_que_no_coinciden_con_las_observaciones(datos):
    obs, pas = datos
    pas[0]["preguntas_al_autor"] = 3
    ok, evidencia = ver.preguntas_coherentes()
    assert not ok and "pasada 1" in evidencia


def test_un_arreglo_que_no_esta_donde_se_dijo_falla(datos):
    obs, _ = datos
    obs[0]["verificacion"] = ("README.md", "frase que no existe en ningun lado")
    ok, evidencia = ver.arreglos_aplicados()
    assert not ok and obs[0]["id"] in evidencia


def test_lo_que_es_del_producto_debe_citar_una_limitacion(datos):
    obs, _ = datos
    producto = next(o for o in obs if o["causa"] == "producto")
    producto["ref"] = "pendiente"
    ok, evidencia = ver.productos_declarados()
    assert not ok and producto["id"] in evidencia


def test_estructura_detecta_causa_desconocida_e_id_repetido(datos):
    obs, _ = datos
    obs[0]["causa"] = "mala suerte"
    obs[1]["id"] = obs[0]["id"]
    ok, evidencia = ver.estructura()
    assert not ok
    assert "mala suerte" in evidencia and "repetido" in evidencia
