"""Pruebas de los diagramas C4 (docs/c4/generar_c4.py): el dibujo no puede desfasarse del generador ni del código."""

import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ESPEC = importlib.util.spec_from_file_location("generar_c4", RAIZ / "docs" / "c4" / "generar_c4.py")
c4 = importlib.util.module_from_spec(ESPEC)
ESPEC.loader.exec_module(c4)

# Componente del nivel 3 -> archivo que lo implementa.
ARCHIVOS = {
    "Rutas HTTP": "servicio/main.py",
    "Lógica": "servicio/logica.py",
    "Orquestación": "servicio/cadena.py",
    "Seguridad": "servicio/seguridad.py",
    "Fundamentación": "servicio/fundamentacion.py",
    "Conversación": "servicio/conversacion.py",
    "Corpus": "servicio/corpus.py",
    "Recuperación vectorial": "servicio/rag/recuperar.py",
    "Modelo": "servicio/respaldo.py",
    "Observabilidad": "servicio/observabilidad.py",
    "Configuración": "servicio/config.py",
}

# Flechas del nivel 3 que son dependencias de código: (archivo origen, lo que importa o usa).
DEPENDENCIAS = [
    ("servicio/main.py", "logica"),
    ("servicio/logica.py", "cadena"),
    ("servicio/logica.py", "corpus"),
    ("servicio/logica.py", "respaldo"),
    ("servicio/cadena.py", "seguridad"),
    ("servicio/cadena.py", "fundamentacion"),
    ("servicio/cadena.py", "conversacion"),
    ("servicio/cadena.py", "corpus"),
    ("servicio/cadena.py", "servicio.rag.recuperar"),
]


def test_se_generan_los_cuatro_archivos_y_son_xml_valido():
    archivos = c4.generar()
    assert len(archivos) == 4
    for texto in archivos.values():
        ET.fromstring(texto)


def test_los_svg_del_repositorio_coinciden_con_el_generador():
    for ruta, texto in c4.generar().items():
        assert ruta.is_file(), f"falta {ruta}"
        assert ruta.read_text(encoding="utf-8") == texto, (
            f"{ruta.name} esta desfasado: ejecuta python docs/c4/generar_c4.py"
        )


def test_el_combinado_trae_los_tres_niveles_y_los_separados_uno_cada_uno():
    archivos = c4.generar()
    combinado = archivos[c4.SALIDAS["combinado"]]
    for clave, titulo in [
        ("nivel-1", "Diagrama de contexto del sistema"),
        ("nivel-2", "Diagrama de contenedores"),
        ("nivel-3", "Diagrama de componentes de la API"),
    ]:
        assert titulo in combinado
        assert titulo in archivos[c4.SALIDAS[clave]]
    assert "Diagrama de contenedores" not in archivos[c4.SALIDAS["nivel-1"]]


def test_un_texto_que_no_cabe_en_su_caja_se_avisa():
    f = c4.Fragmento(400, 200)
    with pytest.raises(ValueError, match="no cabe"):
        f.elemento("x", "componente", 10, 10, 120, 60, "Largo", "Python", "palabra " * 60)


def test_recortar_deja_aire_en_los_dos_extremos():
    pts = c4.recortar([(0, 0), (100, 0)], 7, 7)
    assert pts[0][0] == pytest.approx(7) and pts[-1][0] == pytest.approx(93)


@pytest.mark.parametrize("componente, archivo", sorted(ARCHIVOS.items()))
def test_cada_componente_del_nivel_3_es_un_archivo_real_y_esta_dibujado(componente, archivo):
    assert (RAIZ / archivo).is_file()
    assert f">{componente}<" in c4.generar()[c4.SALIDAS["nivel-3"]]


@pytest.mark.parametrize("origen, usado", DEPENDENCIAS)
def test_las_dependencias_dibujadas_existen_en_el_codigo(origen, usado):
    assert usado in (RAIZ / origen).read_text(encoding="utf-8")


def test_el_png_esta_registrado_contra_el_svg_combinado_actual():
    texto = c4.generar()[c4.SALIDAS["combinado"]]
    assert c4.png_al_dia(texto) is None, c4.png_al_dia(texto)


def test_un_svg_combinado_distinto_deja_el_png_desfasado():
    assert "anterior" in c4.png_al_dia("otro dibujo")


def test_sin_registro_el_png_no_se_da_por_bueno(tmp_path, monkeypatch):
    monkeypatch.setattr(c4, "REGISTRO_PNG", tmp_path / "no-existe.sha256")
    assert "registro" in c4.png_al_dia("x")
