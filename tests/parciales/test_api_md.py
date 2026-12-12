"""Pruebas del generador de docs/api.md (generar_api_md.py)."""

import os

import generar_api_md as g

CLAVE_FALSA = "valor-de-prueba-" + "x" * 30


def test_curl_de_un_get():
    ej = {"metodo": "GET", "ruta": "/salud"}
    assert g.curl(ej) == "curl -s http://127.0.0.1:8000/salud"


def test_curl_de_un_post_lleva_cabecera_y_cuerpo():
    ej = {"metodo": "POST", "ruta": "/consultas", "json": {"a": "é"}}
    orden = g.curl(ej)
    assert "Content-Type: application/json" in orden
    assert "'{\"a\": \"é\"}'" in orden


def test_curl_de_un_delete_dice_el_metodo():
    ej = {"metodo": "DELETE", "ruta": "/sesiones/a3f9c2d1-77be"}
    assert g.curl(ej).startswith("curl -s -X DELETE ")


def test_regla_resume_longitud_formato_y_campos_opcionales():
    assert g.regla({"minLength": 3, "maxLength": 500}) == "3 a 500 caracteres"
    assert "PED" in g.regla({"pattern": "^PED-\\d{4}$"})
    assert g.regla({}) == "sin restricción"
    opcional = {"anyOf": [{"type": "string", "pattern": "^a+$"}, {"type": "null"}]}
    assert "^a+$" in g.regla(opcional)


def test_una_ruta_con_parametro_se_documenta_bajo_su_plantilla():
    assert g.ruta_de("/lecciones/chunking") == "/lecciones/{leccion_id}"
    assert g.ruta_de("/sesiones/a3f9c2d1-77be") == "/sesiones/{sesion}"
    assert g.ruta_de("/salud") == "/salud"


def test_abreviar_corta_listas_y_textos_largos_y_respeta_lo_corto():
    largo = "x" * (g.MAX_TEXTO + 50)
    assert g.abreviar("corto") == "corto"
    assert g.abreviar(largo).endswith("…") and len(g.abreviar(largo)) <= g.MAX_TEXTO + 1
    assert g.abreviar([1, 2]) == [1, 2]
    assert g.abreviar([1, 2, 3, 4]) == [1, 2, "… (2 más)"]
    assert g.abreviar({"a": [1, 2, 3]}) == {"a": [1, 2, "… (1 más)"]}


def test_con_entorno_fija_quita_y_restaura(monkeypatch):
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.delenv("NO_EXISTE_AQUI", raising=False)
    with g.con_entorno({"MODELO": "simulado", "NO_EXISTE_AQUI": "1"}):
        assert os.environ["MODELO"] == "simulado"
        assert os.environ["NO_EXISTE_AQUI"] == "1"
        with g.con_entorno({"MODELO": None}):
            assert "MODELO" not in os.environ
    assert os.environ["MODELO"] == "real"
    assert "NO_EXISTE_AQUI" not in os.environ


def test_una_respuesta_sin_cuerpo_se_documenta_como_tal():
    cliente = g.TestClient(g.app, raise_server_exceptions=False)
    ej = next(e for e in g.EJEMPLOS if e["metodo"] == "DELETE" and e["id"] == "E-09")
    estado, cuerpo = g.ejecutar(cliente, ej)
    assert (estado, cuerpo) == (204, None)
    assert "sin cuerpo" in "\n".join(g.seccion_ejemplo(cliente, ej, set()))


def test_comprobar_detecta_un_documento_viejo(tmp_path, monkeypatch):
    viejo = tmp_path / "api.md"
    viejo.write_text("# otra cosa", encoding="utf-8")
    monkeypatch.setattr(g, "SALIDA", viejo)
    assert g.main(["--comprobar"]) == 1


def test_comprobar_acepta_el_documento_nuevo(tmp_path, monkeypatch):
    nuevo = tmp_path / "api.md"
    monkeypatch.setattr(g, "SALIDA", nuevo)
    assert g.main([]) == 0
    assert g.main(["--comprobar"]) == 0


def test_el_documento_del_repositorio_esta_al_dia():
    assert g.main(["--comprobar"]) == 0


def test_todas_las_operaciones_tienen_ejemplos():
    assert g.sin_ejemplos(g.app.openapi()) == []


def test_una_operacion_sin_ejemplos_se_nombra(monkeypatch):
    monkeypatch.setattr(g, "EJEMPLOS", g.EJEMPLOS[:1])
    faltan = g.sin_ejemplos(g.app.openapi())
    assert "POST /consultas" in faltan


def test_el_documento_no_depende_del_env_de_quien_lo_genera(monkeypatch):
    """Un .env con MODELO=real y una clave no debe cambiar ni una línea."""
    limpio = g.documento()
    monkeypatch.setenv("MODELO", "real")
    monkeypatch.setenv("GEMINI_API_KEY", CLAVE_FALSA)
    monkeypatch.setenv("RECUPERACION", "vectorial")
    ajeno = g.documento()
    assert ajeno == limpio
    assert CLAVE_FALSA not in ajeno


def test_los_503_salen_de_quitar_la_clave_y_no_de_romper_nada():
    texto = g.documento()
    assert "modelo_no_disponible" in texto
    assert "Se obtiene arrancando el servicio con `MODELO=real` y sin `GEMINI_API_KEY`." in texto


def test_el_contrato_declara_el_503_de_salud_y_de_consultas():
    paths = g.app.openapi()["paths"]
    assert "503" in paths["/salud"]["get"]["responses"]
    assert "503" in paths["/consultas"]["post"]["responses"]


def test_un_cuerpo_que_no_es_json_se_ejecuta_como_lo_envia_curl():
    cliente = g.TestClient(g.app, raise_server_exceptions=False)
    ej = next(e for e in g.EJEMPLOS if e["id"] == "E-15")
    estado, cuerpo = g.ejecutar(cliente, ej)
    assert estado == 422
    assert cuerpo["campos"][0]["campo"] == "cuerpo"
    orden = g.curl(ej)
    assert "-H" not in orden and "-d '{\"pregunta\": \"hola mundo\"}'" in orden


def test_el_documento_explica_como_leer_fuentes_y_donde_esta_la_estructura_del_curso():
    texto = g.documento()
    assert "no repite el nombre de la lección" in texto
    assert "sin `.md`" in texto
    assert "estructura del curso" in texto
    assert "está en inglés" in texto
