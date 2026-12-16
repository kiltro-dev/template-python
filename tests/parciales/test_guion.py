"""Pruebas del medidor del guion de la defensa."""

import re

import medir_guion as m

TEXTO = m.GUION.read_text(encoding="utf-8")
DICE = int(re.search(r"(\d+)\s+pruebas", TEXTO).group(1))


def test_el_guion_del_proyecto_cumple_las_reglas_baratas():
    for regla in (
        m.secciones_y_tiempo, m.palabras_por_seccion,
        m.identificadores, m.riesgos_mayores, m.diapositivas,
        m.pendientes_y_secretos,
    ):
        ok, evidencia = regla(TEXTO)
        assert ok, evidencia


def test_una_seccion_que_no_cabe_en_su_tiempo_falla():
    largo = TEXTO.replace(
        "## 2. Arquitectura",
        "Otra frase de relleno. " * 12 + "\n\n## 2. Arquitectura",
    )
    ok, evidencia = m.palabras_por_seccion(largo)
    assert not ok
    assert "problema" in evidencia


def test_un_tiempo_que_no_suma_ocho_falla():
    ok, evidencia = m.secciones_y_tiempo(
        TEXTO.replace("## 2. Arquitectura (2 min)",
                      "## 2. Arquitectura (3 min)")
    )
    assert not ok
    assert "9" in evidencia


def test_un_identificador_que_no_existe_falla():
    ok, evidencia = m.identificadores(TEXTO.replace("(D-04)", "(D-99)"))
    assert not ok
    assert "D-99 no existe" in evidencia


def test_los_codigos_de_la_ficha_no_se_confunden_con_identificadores():
    # CA-02, RF-01 y RNF-03 contienen "A-02", "F-01" y "F-03"
    assert m.citados("CA-02, RF-01 y RNF-03") == set()
    assert m.citados("Ver D-03.") == {"D-03"}


def test_sin_los_riesgos_de_mayor_residual_falla():
    riesgos = m.cuerpo_de(TEXTO, "riesgos")
    sin_r06 = TEXTO.replace(riesgos, riesgos.replace("R-06", "R-02"))
    ok, evidencia = m.riesgos_mayores(sin_r06)
    assert not ok
    assert "R-06" in evidencia


def test_una_cifra_vieja_falla(monkeypatch):
    monkeypatch.setattr(m, "pruebas_que_pasan", lambda: DICE + 1)
    ok, evidencia = m.cifras(TEXTO)
    assert not ok
    assert f"dice {DICE} pruebas y hay {DICE + 1}" in evidencia


def test_las_cifras_vigentes_pasan(monkeypatch):
    monkeypatch.setattr(m, "pruebas_que_pasan", lambda: DICE)
    ok, evidencia = m.cifras(TEXTO)
    assert ok, evidencia


def test_un_guion_sin_cifras_no_pasa_en_vacio():
    ok, _ = m.cifras("Un guion sin numeros.")
    assert not ok


def test_una_tecnologia_que_no_esta_en_el_proyecto_falla():
    ok, evidencia = m.tecnologias(TEXTO + "\nLa cache vive en Redis.\n")
    assert not ok
    assert "Redis" in evidencia


def test_demasiadas_diapositivas_falla():
    extra = "".join(f"| {n} | Cierre | Otra |\n" for n in (7, 8, 9))
    ok, evidencia = m.diapositivas(TEXTO.rstrip("\n") + "\n" + extra)
    assert not ok
    assert "9 diapositivas y el maximo es 8" in evidencia


def test_una_marca_de_pendiente_falla_y_la_palabra_todo_no():
    ok, _ = m.pendientes_y_secretos(TEXTO + "\n[COMPLETAR] el cierre\n")
    assert not ok
    ok, evidencia = m.pendientes_y_secretos("Se prueba todo sin red.")
    assert ok, evidencia


def test_una_clave_en_el_guion_falla_sin_mostrarla():
    clave = "AIza" + "x" * 35  # se arma aqui para no dejarla escrita
    ok, evidencia = m.pendientes_y_secretos(TEXTO + f"\nclave {clave}\n")
    assert not ok
    assert "clave" in evidencia and clave not in evidencia
