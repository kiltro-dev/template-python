"""Pruebas de verificar_readme.py (Bloque 44): se prueban las funciones, no el README entero."""

import verificar_readme as v

BASE = """# Proyecto
## Requisitos
x
## Instalación
x
## Configuración
x
## Cómo arrancar
x
## Cómo comprobar
x
## Pruebas
x
## Decisiones técnicas
x
## Limitaciones
x
## Estructura del repositorio
x
## Problemas frecuentes
x
"""


def test_secciones_completas_pasan():
    ok, _ = v.secciones_presentes(BASE)
    assert ok


def test_secciones_dice_cuales_faltan():
    texto = BASE.replace("## Decisiones técnicas\nx\n", "")
    ok, evidencia = v.secciones_presentes(texto)
    assert not ok
    assert "Decisiones" in evidencia


def test_normal_ignora_tildes_y_mayusculas():
    assert v.normal("Cómo ARRANCAR") == "como arrancar"


def test_ruta_inexistente_se_nombra():
    ok, evidencia = v.rutas_validas("Mira `docs/no_existe.md`.")
    assert not ok
    assert "docs/no_existe.md" in evidencia


def test_sin_rutas_no_pasa_en_vacio():
    ok, _ = v.rutas_validas("Sin nada que citar.")
    assert not ok


def test_una_etiqueta_de_imagen_no_se_toma_por_una_ruta():
    ok, evidencia = v.rutas_validas("Revisa `lucerna/api:0.3` y `README.md`.")
    assert ok, evidencia


def test_comando_a_archivo_inexistente_falla():
    ok, evidencia = v.comandos_validos("```\npython no_existe.py\n```")
    assert not ok
    assert "no_existe.py" in evidencia


def test_sin_comandos_no_pasa_en_vacio():
    ok, _ = v.comandos_validos("Sin comandos.")
    assert not ok


def test_un_modulo_del_proyecto_es_un_comando_valido_y_uno_inventado_no():
    assert v.comandos_validos("`python -m servicio.rag.indice`")[0]
    ok, evidencia = v.comandos_validos("`python -m servicio.no_existe`")
    assert not ok and "servicio.no_existe" in evidencia


def test_secreto_en_el_readme_se_detecta():
    ok, _ = v.sin_secretos("GEMINI_API_KEY=abcdefgh1234")
    assert not ok


def test_una_clave_con_forma_de_google_se_detecta_y_el_nombre_sin_valor_no():
    assert not v.sin_secretos("Ejemplo: AIza" + "x" * 35)[0]
    assert v.sin_secretos("Define `GEMINI_API_KEY` en tu .env.")[0]


def test_las_variables_opcionales_comentadas_cuentan_como_declaradas():
    assert {"TOP_K", "UMBRAL", "API_URL", "GEMINI_API_KEY"} <= v.variables_declaradas()


def test_una_variable_sin_etiqueta_se_nombra(monkeypatch):
    monkeypatch.setattr(v, "variables_declaradas", lambda: {"MODELO"})
    monkeypatch.setattr(v, "variables_leidas", lambda: {"MODELO"})
    ok, evidencia = v.variables("## Configuración\n- `MODELO`: simulado o real.\n")
    assert not ok and "MODELO no dice si es secreto o dato" in evidencia


def test_una_variable_que_el_codigo_lee_y_nadie_declaro_se_nombra(monkeypatch):
    monkeypatch.setattr(v, "variables_declaradas", lambda: {"MODELO"})
    monkeypatch.setattr(v, "variables_leidas", lambda: {"MODELO", "REGION"})
    ok, evidencia = v.variables("## Configuración\n- `MODELO` (configuración): x.\n")
    assert not ok and "REGION se lee en el codigo" in evidencia


def test_el_puerto_que_cambio_en_compose_se_detecta():
    ok, evidencia = v.puertos("Abre http://127.0.0.1:8000 y http://127.0.0.1:7777")
    assert not ok and "7777" in evidencia


def test_la_version_de_python_distinta_de_la_imagen_se_detecta():
    ok, evidencia = v.version_de_python("Necesitas Python 2.7.")
    assert not ok and "2.7" in evidencia


def test_el_historial_con_una_ruta_rota_se_detecta(tmp_path, monkeypatch):
    historial = tmp_path / "historial.md"
    historial.write_text("Mira `docs/no_existe.md`.", encoding="utf-8")
    monkeypatch.setattr(v, "HISTORIAL", historial)
    ok, evidencia = v.historial_sano()
    assert not ok and "no_existe.md" in evidencia


def test_el_historial_real_pasa():
    ok, evidencia = v.historial_sano()
    assert ok, evidencia


def test_una_carpeta_generada_e_ignorada_por_git_no_cuenta_como_ruta_rota():
    # indice/ y vectorstore/ se generan en cada maquina y .gitignore los deja fuera.
    assert v.ignorada_por_git("indice/con-fuente/")
    ok, evidencia = v.rutas_validas("Se genera en `indice/con-fuente/`; ver `README.md`.")
    assert ok, evidencia


def test_un_enlace_a_un_archivo_inexistente_se_nombra():
    ok, evidencia = v.rutas_validas("Mira [la matriz](docs/no_existe.md) y `README.md`.")
    assert not ok and "docs/no_existe.md" in evidencia


def test_un_enlace_a_una_ancla_inexistente_se_nombra():
    ok, evidencia = v.rutas_validas("## Uno\n\nVer [otra parte](#no-existe) y `README.md`.")
    assert not ok and "#no-existe" in evidencia


def test_una_ancla_existente_con_tilde_y_parentesis_pasa():
    texto = "## Cómo arrancar\n\n## Observatorio (herramienta aparte)\n\n"
    texto += "[a](#cómo-arrancar) [b](#observatorio-herramienta-aparte) `README.md`"
    ok, evidencia = v.rutas_validas(texto)
    assert ok, evidencia


def test_los_comentarios_html_no_cuentan_como_enlaces():
    texto = "<!-- [video](docs/aun_no_existe.png) -->\nVer `README.md`."
    ok, evidencia = v.rutas_validas(texto)
    assert ok, evidencia


def test_una_url_externa_no_se_busca_en_disco():
    ok, evidencia = v.rutas_validas("[ahi](https://example.com/x) y `README.md`.")
    assert ok, evidencia


def test_el_badge_de_python_se_contrasta_con_la_imagen():
    ok, evidencia = v.version_de_python("![Python](https://img.shields.io/badge/Python-2.7-blue)")
    assert not ok and "2.7" in evidencia
    assert v.version_de_python("![Python](https://img.shields.io/badge/Python-3.12-blue)")[0]


def test_una_sola_mencion_distinta_de_la_imagen_basta_para_fallar():
    texto = "Necesitas Python 3.12. ![Python](https://img.shields.io/badge/Python-3.11-blue)"
    ok, evidencia = v.version_de_python(texto)
    assert not ok and "3.11" in evidencia


def test_una_imagen_html_con_ruta_inexistente_se_nombra():
    ok, evidencia = v.rutas_validas('<img src="docs/no_existe.png" width="500"> y `README.md`.')
    assert not ok and "docs/no_existe.png" in evidencia


def test_una_imagen_html_con_ruta_existente_pasa():
    ok, evidencia = v.rutas_validas('<img src="docs/diagrama_arquitectura.png" width="500"> y `README.md`.')
    assert ok, evidencia
