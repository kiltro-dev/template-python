"""El corpus como fuente única de verdad: formato, reglas y consumidores.

Sin red ni clave. Las pruebas de formato usan cursos mínimos escritos en
tmp_path; las de contenido leen el curso real de corpus/con-fuente.
"""

import pytest

from servicio import cadena, corpus, logica
from servicio.cadena import normalizar, recuperar

CURSO = """\
id: demo
titulo: Curso demo
modulos:
  - id: base
    titulo: Base
"""


def leccion(id_="hola", orden=1, **cambios):
    campos = {
        "id": id_,
        "titulo": '"Hola mundo"',
        "orden": orden,
        "modulo": "base",
        "resumen": '"Un resumen suficientemente largo para pasar."',
        "palabras": "[hola]",
    }
    campos.update(cambios)
    encabezado = "\n".join(f"{k}: {v}" for k, v in campos.items() if v is not None)
    return f"---\n{encabezado}\n---\n\nEntrada.\n\n## Sección\n\nTexto.\n"


def escribir(carpeta, archivos):
    (carpeta / "curso.yaml").write_text(CURSO, encoding="utf-8")
    for nombre, contenido in archivos.items():
        (carpeta / nombre).write_text(contenido, encoding="utf-8")
    return carpeta


def test_un_curso_valido_se_carga(tmp_path):
    curso = corpus.cargar(escribir(tmp_path, {"01-hola.md": leccion()}))
    assert [l.id for l in curso.lecciones] == ["hola"]
    assert curso.lecciones[0].markdown.startswith("# Hola mundo\n\n")
    assert curso.lecciones[0].fuente == "hola.md"


@pytest.mark.parametrize(
    "cambios, archivo, error",
    [
        ({"orden": '"1"'}, "01-hola.md", "orden"),
        ({"id": "01"}, "01-hola.md", "id"),
        ({"modulo": "otro"}, "01-hola.md", "módulo 'otro'"),
        ({"palabras": "[Hola]"}, "01-hola.md", "minúsculas"),
        ({"extra": "1"}, "01-hola.md", "extra"),
        ({"resumen": None}, "01-hola.md", "resumen"),
        ({}, "02-hola.md", "orden 1 no coincide"),
        ({}, "01-chao.md", "no coincide con el nombre"),
        ({"resumen": "Uso: de dos puntos"}, "01-hola.md", "YAML ilegible"),
    ],
)
def test_un_archivo_malo_falla_nombrando_archivo_y_campo(tmp_path, cambios, archivo, error):
    escribir(tmp_path, {archivo: leccion(**cambios)})
    with pytest.raises(corpus.CorpusInvalido) as fallo:
        corpus.cargar(tmp_path)
    assert archivo in str(fallo.value)
    assert error in str(fallo.value)


def test_ids_repetidos_fallan(tmp_path):
    escribir(tmp_path, {"01-hola.md": leccion(), "02-hola.md": leccion(orden=2)})
    with pytest.raises(corpus.CorpusInvalido, match="repetido"):
        corpus.cargar(tmp_path)


def test_la_portada_debe_ser_una_leccion_del_curso(tmp_path):
    escribir(tmp_path, {"01-hola.md": leccion()})
    (tmp_path / "curso.yaml").write_text(CURSO + "portada: otra\n", encoding="utf-8")
    with pytest.raises(corpus.CorpusInvalido, match="portada"):
        corpus.cargar(tmp_path)


def test_el_cuerpo_no_repite_el_titulo(tmp_path):
    malo = leccion().replace("Entrada.", "# Otro título")
    escribir(tmp_path, {"01-hola.md": malo})
    with pytest.raises(corpus.CorpusInvalido, match="título sale del encabezado"):
        corpus.cargar(tmp_path)


# --- El curso real ---


@pytest.fixture(scope="module")
def curso():
    return corpus.curso_activo()


def test_el_curso_real_es_valido_y_ordenado(curso):
    ordenes = [l.metadatos.orden for l in curso.lecciones]
    assert ordenes == list(range(1, len(ordenes) + 1))
    assert len(curso.lecciones) >= 12


def test_cada_leccion_tiene_secciones_y_cierra_con_el_proyecto(curso):
    for l in curso.lecciones:
        # Un "## " dentro de un bloque de código es un ejemplo, no una sección.
        secciones = [s for s in corpus.lineas_fuera_de_codigo(l.cuerpo) if s.startswith("## ")]
        assert len(secciones) >= 3, l.archivo
        assert secciones[-1] == "## En el proyecto", l.archivo


def test_bot_y_api_salen_de_la_misma_fuente(curso):
    assert [e["fuente"] for e in cadena.MANUAL] == [l.fuente for l in curso.lecciones]
    assert list(logica.LECCIONES) == [l.id for l in curso.lecciones]
    for l in curso.lecciones:
        assert logica.obtener_leccion(l.id)["md"] == l.markdown


def test_criterios_de_la_ficha_se_cumplen_con_el_corpus(curso):
    # CA-02: la lección de chunking responde con "200 caracteres".
    assert [f["fuente"] for f in recuperar("¿Qué tamaño de chunk usar?")] == ["chunking.md"]
    assert "200 caracteres" in curso.leccion("chunking").metadatos.resumen
    # CA-03: el material no cubre envíos.
    assert recuperar("¿Cuánto cuesta el envío a Isla de Pascua?") == []
    texto = " ".join(l.markdown for l in curso.lecciones).lower()
    assert "isla de pascua" not in texto


def test_ninguna_palabra_clave_salta_con_palabras_comunes(curso):
    # Una palabra clave que es parte de palabras frecuentes haría que el
    # bot cite una lección que no viene al caso.
    comunes = normalizar(
        "que como cuando donde para por con sin los las una uno del usar uso "
        "tamano texto pregunta respuesta libro biblioteca prestamo horario "
        "multa sala carne envio cuesta pedido gracias hola ayuda curso leccion"
    )
    for entrada in cadena.MANUAL:
        for palabra in entrada["palabras"]:
            assert palabra not in comunes, (entrada["fuente"], palabra)


def test_normalizar_quita_tildes_y_puntuacion():
    assert normalizar("¿Qué ÍNDICE uso?") == " que indice uso "
    assert normalizar("Qué tamaño") == " que tamano "


def test_cada_leccion_se_encuentra_por_sus_palabras(curso):
    for l in curso.lecciones:
        for palabra in l.metadatos.palabras:
            fuentes = [f["fuente"] for f in recuperar(f"pregunta sobre {palabra} aquí")]
            assert l.fuente in fuentes, (l.id, palabra)


def test_resumenes_sin_saltos_de_linea(curso):
    # El resumen es la respuesta del modo palabras: una línea por lección.
    for l in curso.lecciones:
        assert "\n" not in l.metadatos.resumen, l.archivo


def test_un_curso_sin_curso_yaml_falla(tmp_path):
    (tmp_path / "01-hola.md").write_text(leccion(), encoding="utf-8")
    with pytest.raises(corpus.CorpusInvalido, match="curso.yaml"):
        corpus.cargar(tmp_path)



def test_los_subtitulos_de_los_ejemplos_de_codigo_no_son_secciones_de_la_leccion(curso):
    leccion = next(l for l in curso.lecciones if l.id == "corpus")
    secciones = [s for s in corpus.lineas_fuera_de_codigo(leccion.cuerpo) if s.startswith("## ")]
    assert "## Wifi" not in secciones and "## Cómo obtenerlo" not in secciones
    assert "## Wifi" in leccion.cuerpo  # el ejemplo del reglamento sigue en la lección
