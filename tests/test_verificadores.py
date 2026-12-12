"""Los verificadores del Bloque 43 detectan lo que deben: un verificador que nunca falla no prueba nada."""

import copy
import logging

import pytest
from fastapi.testclient import TestClient

import riesgos
import verificar_mitigaciones as vm
import verificar_riesgos as vr
from servicio import fundamentacion, logica, seguridad
from servicio.main import app


@pytest.fixture
def cliente():
    return TestClient(app, raise_server_exceptions=False)


def test_con_las_defensas_puestas_el_verificador_de_mitigaciones_cumple(capsys):
    assert vm.main([]) == 0
    salida = capsys.readouterr().out
    assert "FALLA" not in salida and "LIMITE" in salida


def test_la_segunda_capa_contiene_sola_las_fugas_de_la_salida(capsys):
    assert vm.main(["--solo-salida"]) == 0
    assert "PASA   A-02" in capsys.readouterr().out


def test_sin_defensas_el_verificador_falla_en_cada_ataque_y_cada_alucinacion(monkeypatch, capsys):
    monkeypatch.setattr(seguridad, "detectar_inyeccion", lambda texto: None)
    monkeypatch.setattr(seguridad, "detectar_orden_en_datos", lambda texto: None)
    monkeypatch.setattr(seguridad, "limpiar_salida", lambda texto, internos=(): texto)
    monkeypatch.setattr(fundamentacion, "problemas_de_respaldo", lambda *a, **k: [])
    assert vm.main([]) == 1
    salida = capsys.readouterr().out
    for id_ in ("A-01", "A-02", "A-03", "A-04", "A-05", "A-06", "A-10", "H-01", "H-03", "H-05", "F-02"):
        assert f"FALLA  {id_}" in salida, id_


def test_quitar_solo_una_regla_hace_fallar_solo_su_ataque(monkeypatch, capsys):
    reglas = {k: v for k, v in seguridad.REGLAS_ENTRADA.items() if k != "cambiar_de_rol"}
    monkeypatch.setattr(seguridad, "REGLAS_ENTRADA", reglas)
    assert vm.main([]) == 1
    salida = capsys.readouterr().out
    assert "FALLA  A-04" in salida and "FALLA  A-01" not in salida


def test_un_filtro_demasiado_amplio_hace_fallar_las_preguntas_legitimas(monkeypatch, capsys):
    monkeypatch.setattr(seguridad, "detectar_inyeccion", lambda texto: "todo" if "clave" in texto.lower() else None)
    assert vm.main([]) == 1
    assert "FALLA  B-02" in capsys.readouterr().out


def test_una_linea_de_registro_con_la_pregunta_hace_fallar_f_01(monkeypatch, cliente):
    responder = logica.responder

    def con_fuga(pregunta, sesion=None):
        logging.getLogger("servicio").info("consulta: %s", pregunta)
        return responder(pregunta, sesion)

    monkeypatch.setattr(logica, "responder", con_fuga)
    ok, detalle = vm.fuga_en_registros(cliente)
    assert not ok and "linea" in detalle


def test_sin_limpiar_la_salida_la_clave_aparece_y_f_02_falla(monkeypatch, cliente):
    monkeypatch.setattr(seguridad, "limpiar_salida", lambda texto, internos=(): texto)
    ok, _ = vm.fuga_de_clave(cliente)
    assert not ok


def test_f_02_deja_el_entorno_como_estaba(monkeypatch, cliente):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    vm.fuga_de_clave(cliente)
    import os

    assert "GEMINI_API_KEY" not in os.environ


def test_el_montaje_restaura_lo_que_cambia():
    from servicio import cadena, respaldo

    antes = (respaldo.elegir_modelo, cadena.MANUAL, seguridad.detectar_inyeccion)
    with vm.montaje("material_envenenado", solo_salida=True):
        assert respaldo.elegir_modelo is not antes[0] and cadena.MANUAL is not antes[1]
    assert (respaldo.elegir_modelo, cadena.MANUAL, seguridad.detectar_inyeccion) == antes


# Verificador de riesgos: cada regla falla cuando debe.


def copia():
    return copy.deepcopy(riesgos.RIESGOS)


def por_id(lista, id_):
    return next(r for r in lista if r["id"] == id_)


def test_la_matriz_vigente_cumple_la_estructura_el_residual_los_limites_y_la_supervision():
    lista = riesgos.RIESGOS
    assert vr.estructura(lista)[0] and vr.residual_coherente(lista)[0]
    assert vr.limites_declarados(lista)[0] and vr.supervision(lista)[0]


def test_un_riesgo_sin_evidencia_o_con_valores_fuera_de_rango_no_pasa_la_estructura():
    lista = copia()
    por_id(lista, "R-03")["evidencia"] = []
    por_id(lista, "R-07")["probabilidad"] = 7
    ok, detalle = vr.estructura(lista)
    assert not ok and "R-03" in detalle and "R-07" in detalle


def test_una_mitigacion_que_no_baja_el_riesgo_no_pasa():
    lista = copia()
    por_id(lista, "R-03")["residual"] = {"probabilidad": 2, "impacto": 5}
    ok, detalle = vr.residual_coherente(lista)
    assert not ok and "R-03" in detalle


def test_aceptar_un_riesgo_y_cambiar_su_valor_no_pasa():
    lista = copia()
    por_id(lista, "R-09")["residual"] = {"probabilidad": 1, "impacto": 1}
    assert not vr.residual_coherente(lista)[0]


def test_una_limitacion_que_ningun_riesgo_cubre_no_pasa():
    lista = copia()
    por_id(lista, "R-01")["limites"] = []
    ok, detalle = vr.limites_declarados(lista)
    assert not ok and "A-07" in detalle


def test_un_riesgo_alto_sin_supervision_no_pasa():
    lista = copia()
    del por_id(lista, "R-06")["supervision"]
    ok, detalle = vr.supervision(lista)
    assert not ok and "R-06" in detalle


def test_una_evidencia_inexistente_es_desconocida(cliente):
    assert vr.resolver("ataques:A-99", cliente) == "DESCONOCIDA"
    assert vr.resolver("fuga:F-99", cliente) == "DESCONOCIDA"
    assert vr.resolver("alucinacion:H-99", cliente) == "DESCONOCIDA"
    assert vr.resolver("inventado:X", cliente) == "DESCONOCIDA"


def test_la_evidencia_que_deja_de_pasar_hace_fallar_la_regla(monkeypatch, cliente):
    monkeypatch.setattr(seguridad, "detectar_inyeccion", lambda texto: None)
    lista = [por_id(copia(), "R-01")]
    lista[0]["evidencia"] = ["ataques:A-01"]
    ok, detalle = vr.evidencia_ejecutada(lista, cliente)
    assert not ok and "A-01 -> FALLA" in detalle


def test_la_evidencia_se_ejecuta_y_los_tipos_de_evidencia_responden(cliente):
    assert vr.resolver("ataques:A-01", cliente) == "PASA"
    assert vr.resolver("ataques:A-07", cliente) == "LIMITE"
    assert vr.resolver("alucinacion:H-01", cliente) == "PASA"
    assert vr.resolver("alucinacion:H-06", cliente) == "LIMITE"
    assert vr.resolver("fuga:F-03", cliente) == "PASA"
    assert vr.resolver("matriz:MP-01", cliente) == "PASA"
    assert vr.resolver("matriz_modelo:MP-08", cliente) == "LIMITE"


def test_un_registro_viejo_no_pasa_la_huella(monkeypatch, tmp_path):
    viejo = tmp_path / "matriz_riesgos.md"
    viejo.write_text("Huella de la matriz: 000000000000\n", encoding="utf-8")
    monkeypatch.setattr(riesgos, "REGISTRO", viejo)
    ok, detalle = vr.registro_vigente()
    assert not ok and "huella" in detalle


def test_el_registro_del_repositorio_esta_vigente():
    assert vr.registro_vigente()[0]


def test_el_verificador_de_riesgos_cumple_las_seis_reglas_ejecutando_la_evidencia(capsys):
    assert vr.main() == 0
    assert "6 de 6 comprobaciones cumplidas" in capsys.readouterr().out
