"""Genera los diagramas C4 de Lucerna. Es la única fuente de verdad de los dibujos.

Uso, desde la raíz del repositorio:

    python docs/c4/generar_c4.py            # escribe los SVG
    python docs/c4/generar_c4.py --comprobar  # dice si los SVG y el PNG coinciden con este archivo
    python docs/c4/generar_c4.py --registrar-png  # tras exportar el PNG, anota de que SVG salio

Salen cuatro archivos, todos del mismo código:

    docs/c4/nivel-1-contexto.svg        Nivel 1: el sistema, sus personas y lo externo
    docs/c4/nivel-2-contenedores.svg    Nivel 2: lo que se ejecuta por separado
    docs/c4/nivel-3-componentes.svg     Nivel 3: el interior de la API
    docs/diagrama_arquitectura.svg      Los tres niveles juntos

Para editar un dibujo se cambia este archivo y se vuelve a generar: los SVG no se
editan a mano. El PNG de docs/diagrama_arquitectura.png es una exportación del
SVG combinado (ver docs/c4/README.md).
"""

import hashlib
import sys
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape

RAIZ = Path(__file__).resolve().parents[2]
SALIDAS = {
    "nivel-1": RAIZ / "docs" / "c4" / "nivel-1-contexto.svg",
    "nivel-2": RAIZ / "docs" / "c4" / "nivel-2-contenedores.svg",
    "nivel-3": RAIZ / "docs" / "c4" / "nivel-3-componentes.svg",
    "combinado": RAIZ / "docs" / "diagrama_arquitectura.svg",
}

# El PNG se exporta a mano desde el SVG combinado. Aqui se anota el hash de ese SVG
# en el momento de exportar, para saber despues si el PNG se quedo atras. No se usan
# fechas de modificacion: git no las conserva al clonar.
PNG = RAIZ / "docs" / "diagrama_arquitectura.png"
REGISTRO_PNG = RAIZ / "docs" / "c4" / "png-exportado-de.sha256"

FUENTE = "Helvetica, Arial, sans-serif"
ANCHO_CARACTER = 0.54  # proporcion media del ancho de un caracter respecto de su tamaño

# Colores estándar de C4.
COLOR = {
    "persona": ("#08427B", "#073B6F", "#fff"),
    "sistema": ("#1168BD", "#0B4884", "#fff"),
    "contenedor": ("#438DD5", "#3C7FC0", "#fff"),
    "almacen": ("#438DD5", "#3C7FC0", "#fff"),
    "componente": ("#85BBF0", "#5D82A8", "#0B2540"),
    "externo": ("#999999", "#8A8A8A", "#fff"),
}
ETIQUETA_TIPO = {
    "persona": "Persona",
    "sistema": "Sistema de software",
    "contenedor": "Contenedor",
    "almacen": "Contenedor",
    "componente": "Componente",
    "externo": "Sistema externo",
}


class Fragmento:
    """Un diagrama: su tamaño y su dibujo, sin el <svg> que lo envuelve."""

    def __init__(self, ancho, alto):
        self.ancho, self.alto = ancho, alto
        self.partes = []
        self.cajas = {}

    def add(self, texto):
        self.partes.append(texto)

    # ---------------------------------------------------------------- texto
    def texto(self, x, y, t, size=13, peso="normal", color="#333", ancla="start",
              cursiva=False, halo=False):
        borde = ' stroke="#fff" stroke-width="6" paint-order="stroke" stroke-linejoin="round"' if halo else ""
        estilo = ' font-style="italic"' if cursiva else ""
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{peso}" fill="{color}" '
                 f'text-anchor="{ancla}"{estilo}{borde}>{escape(t)}</text>')

    # ------------------------------------------------------------- elementos
    def elemento(self, id_, tipo, x, y, w, h, nombre, tecnologia, descripcion):
        fondo, borde, tinta = COLOR[tipo]
        cx = x + w / 2
        lineas = envolver(descripcion, w - 28, 13)
        tope = 14 if tipo != "persona" else 28
        necesario = tope + 18 + 22 + len(lineas) * 17 + 12
        if tipo == "almacen":
            necesario += 14
        if necesario > h:
            raise ValueError(f"{nombre}: el texto no cabe en la caja ({necesario} > {h})")
        self.cajas[id_] = (x, y, w, h)
        if tipo == "persona":
            self.add(f'<circle cx="{cx}" cy="{y}" r="19" fill="{fondo}"/>')
            self.add(f'<rect x="{x}" y="{y + 8}" width="{w}" height="{h - 8}" rx="16" fill="{fondo}" stroke="{borde}" stroke-width="2"/>')
        elif tipo == "almacen":
            ry = 12
            self.add(f'<path d="M{x},{y + ry} v{h - 2 * ry} a{w / 2},{ry} 0 0 0 {w},0 v-{h - 2 * ry} '
                     f'a{w / 2},{ry} 0 0 0 -{w},0 a{w / 2},{ry} 0 0 1 {w},0" fill="{fondo}" stroke="{borde}" stroke-width="2"/>')
            self.add(f'<ellipse cx="{cx}" cy="{y + ry}" rx="{w / 2}" ry="{ry}" fill="#5B9FDF" stroke="{borde}" stroke-width="2"/>')
            tope = 22
        else:
            self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{fondo}" stroke="{borde}" stroke-width="2"/>')
        yy = y + tope + 18
        self.texto(cx, yy, nombre, 17, "bold", tinta, "middle")
        etiqueta = f"[{ETIQUETA_TIPO[tipo]}" + (f": {tecnologia}]" if tecnologia else "]")
        self.texto(cx, yy + 20, etiqueta, 12, "normal", tinta, "middle", cursiva=True)
        for i, linea in enumerate(lineas):
            self.texto(cx, yy + 44 + 17 * i, linea, 13, "normal", tinta, "middle")

    def frontera(self, x, y, w, h, nombre, tipo):
        """Frontera punteada. Su nombre va abajo a la izquierda, como en C4, para no chocar con las flechas."""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="#444" '
                 f'stroke-width="2" stroke-dasharray="9 6"/>')
        self.texto(x + 14, y + h - 30, nombre, 15, "bold", "#444")
        self.texto(x + 14, y + h - 12, f"[{tipo}]", 12, "normal", "#444", cursiva=True)

    # ------------------------------------------------------------ relaciones
    def relacion(self, puntos, etiqueta, tecnologia=None, en=None, ancla="middle",
                 ancho_etiqueta=120, doble=False):
        """Flecha punteada por los puntos dados (con 7 px de aire en cada extremo) y su etiqueta."""
        pts = recortar(puntos, 7, 7)
        d = "M" + " L".join(f"{x:g},{y:g}" for x, y in pts)
        ini = ' marker-start="url(#punta-ini)"' if doble else ""
        self.add(f'<path d="{d}" fill="none" stroke="#707070" stroke-width="2" '
                 f'stroke-dasharray="7 5" marker-end="url(#punta)"{ini}/>')
        if en is None:
            return
        lineas = envolver(etiqueta, ancho_etiqueta, 12)
        x, y = en
        total = len(lineas) + (1 if tecnologia else 0)
        # `en` es el borde de abajo de la etiqueta: el texto crece hacia arriba
        y0 = y - (total - 1) * 15
        for i, linea in enumerate(lineas):
            self.texto(x, y0 + 15 * i, linea, 12, "normal", "#333", ancla, halo=True)
        if tecnologia:
            self.texto(x, y0 + 15 * len(lineas), f"[{tecnologia}]", 11, "normal", "#333", ancla,
                       cursiva=True, halo=True)


def envolver(texto, ancho, size):
    columnas = max(8, int(ancho / (size * ANCHO_CARACTER)))
    return textwrap.wrap(texto, columnas)


def recortar(pts, ini, fin):
    pts = [list(p) for p in pts]

    def mover(a, b, d):
        (x0, y0), (x1, y1) = a, b
        largo = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 or 1
        a[0], a[1] = x0 + (x1 - x0) * d / largo, y0 + (y1 - y0) * d / largo

    mover(pts[0], pts[1], ini)
    mover(pts[-1], pts[-2], fin)
    return pts


def leyenda(f, x, y, entradas):
    f.texto(x, y, "Leyenda", 14, "bold", "#333")
    for i, clave in enumerate(entradas):
        yy = y + 14 + i * 24
        if clave == "frontera":
            f.add(f'<rect x="{x}" y="{yy}" width="18" height="16" fill="none" stroke="#444" stroke-width="2" stroke-dasharray="4 3"/>')
            f.texto(x + 28, yy + 13, "Frontera", 13)
        else:
            fondo, borde, _ = COLOR[clave]
            f.add(f'<rect x="{x}" y="{yy}" width="18" height="16" rx="3" fill="{fondo}" stroke="{borde}"/>')
            f.texto(x + 28, yy + 13, ETIQUETA_TIPO[clave] if clave != "almacen" else "Almacén de datos", 13)


def cabecera(f, titulo, subtitulo):
    f.texto(30, 42, titulo, 24, "bold", "#222")
    f.texto(30, 66, subtitulo, 14, "normal", "#666")


# ============================================================ los tres niveles
def nivel1():
    f = Fragmento(1100, 420)
    cabecera(f, "Diagrama de contexto del sistema — Lucerna", "Nivel 1 de C4: quién usa Lucerna y con qué sistemas externos habla")
    leyenda(f, 810, 30, ["persona", "sistema", "externo"])
    f.elemento("est", "persona", 60, 190, 240, 120, "Estudiante", None, "Lee las lecciones y hace preguntas al tutor.")
    f.elemento("luc", "sistema", 430, 180, 240, 150, "Lucerna", None,
               "Muestra un curso y responde preguntas sobre él, citando la lección de la que sale lo que dice.")
    f.elemento("gem", "externo", 800, 185, 240, 140, "Gemini", None,
               "API de Google que genera respuestas y embeddings. Opcional: por omisión el modelo es simulado.")
    f.relacion([(300, 255), (430, 255)], "Lee lecciones y pregunta", "navegador", (365, 238), ancho_etiqueta=118)
    f.relacion([(670, 255), (800, 255)], "Pide respuestas y embeddings", "HTTPS", (735, 238), ancho_etiqueta=118)
    return f


def nivel2():
    f = Fragmento(1140, 860)
    cabecera(f, "Diagrama de contenedores — Lucerna", "Nivel 2 de C4: las aplicaciones y los almacenes que se ejecutan por separado")
    leyenda(f, 880, 30, ["persona", "contenedor", "almacen", "externo", "frontera"])
    f.elemento("est", "persona", 60, 150, 260, 100, "Estudiante", None, "Lee lecciones y hace preguntas.")
    f.frontera(30, 330, 1080, 340, "Lucerna", "Sistema de software")
    f.elemento("int", "contenedor", 60, 370, 260, 210, "Interfaz", "FastAPI + HTML/JS",
               "Página con la lección, el buscador y el chat. No sabe de qué trata el curso: todo lo pide a la API.")
    f.elemento("api", "contenedor", 440, 370, 260, 210, "API", "Python + FastAPI",
               "Responde consultas con sus fuentes, sirve el curso y revisa lo que entra y lo que sale. Lleva el corpus de lecciones en Markdown.")
    f.elemento("idx", "almacen", 820, 370, 260, 210, "Índice vectorial", "Chroma",
               "Índice para buscar por similitud. Opcional (RECUPERACION=vectorial); se monta en solo lectura.")
    f.elemento("gem", "externo", 440, 740, 260, 110, "Gemini", None, "Genera respuestas y embeddings.")
    f.relacion([(190, 250), (190, 370)], "Lee lecciones y pregunta", "HTTPS", (206, 300), "start", 150)
    f.relacion([(320, 475), (440, 475)], "Pide consultas y lecciones", "JSON / HTTP", (380, 458), ancho_etiqueta=112)
    f.relacion([(700, 475), (820, 475)], "Busca fragmentos", "Chroma", (760, 458), ancho_etiqueta=112)
    f.relacion([(570, 580), (570, 740)], "Pide respuestas y embeddings (solo con MODELO=real)", "HTTPS", (586, 716), "start", 200)
    return f


def nivel3():
    f = Fragmento(1340, 1260)
    cabecera(f, "Diagrama de componentes de la API — Lucerna", "Nivel 3 de C4: el interior del contenedor API")
    leyenda(f, 1090, 30, ["contenedor", "almacen", "externo", "componente", "frontera"])
    A, B, C = 50, 370, 720
    f.elemento("int", "contenedor", B, 110, 240, 100, "Interfaz", "FastAPI + HTML/JS", "Página con la lección y el chat.")
    f.frontera(20, 290, 940, 910, "API", "Contenedor: Python + FastAPI")
    # fila 1: la entrada, con Configuración y Observabilidad a los lados
    f.elemento("cfg", "componente", A, 340, 210, 110, "Configuración", "Python",
               "Lee las variables de entorno.")
    f.elemento("rut", "componente", B, 340, 240, 130, "Rutas HTTP", "FastAPI",
               "Recibe las peticiones, valida los contratos y devuelve los errores con una sola forma.")
    f.elemento("obs", "componente", C, 340, 210, 110, "Observabilidad", "Python",
               "Anota trazas: longitudes y conteos, nunca texto.")
    # fila 2: Lógica, con el corpus a su izquierda y la fundamentación a su derecha
    f.elemento("cor", "componente", A, 520, 210, 130, "Corpus", "archivos Markdown",
               "Carga las lecciones de corpus/.")
    f.elemento("log", "componente", B, 520, 240, 130, "Lógica", "Python",
               "Coordina responder, orientar, servir el curso y olvidar una conversación; elige el modelo.")
    f.elemento("fun", "componente", C, 520, 210, 130, "Fundamentación", "Python",
               "Comprueba que la respuesta se apoye en los fragmentos del curso.")
    # fila 3: la cadena, ajustada a su contenido
    f.elemento("orq", "componente", B, 700, 240, 190, "Orquestación", "Python",
               "La cadena de respuesta: 1) revisa la pregunta, 2) busca los fragmentos, 3) descarta los que traen órdenes, "
               "4) pide la respuesta al modelo, 5) limpia y verifica la salida y 6) cita las fuentes.")
    f.elemento("seg", "componente", A, 770, 210, 130, "Seguridad", "Python",
               "Filtra la pregunta, los fragmentos y la respuesta.")
    f.elemento("rec", "componente", C, 700, 210, 130, "Recuperación vectorial", "Python + LangChain",
               "Embebe la pregunta y busca en el índice. Opcional.")
    # fila 4: lo que la cadena consulta por debajo
    f.elemento("con", "componente", A, 950, 210, 120, "Conversación", "Python + LangChain",
               "Memoria de cada sesión.")
    f.elemento("mod", "componente", C, 950, 210, 130, "Modelo", "Python + LangChain",
               "Simulado, real (Gemini) o de respaldo.")
    f.texto(490, 1130, "Observabilidad y Configuración las usan", 12, "normal", "#555", "middle", cursiva=True)
    f.texto(490, 1146, "casi todos los componentes; no se dibujan", 12, "normal", "#555", "middle", cursiva=True)
    f.texto(490, 1162, "sus flechas, ni las llamadas menores de Lógica.", 12, "normal", "#555", "middle", cursiva=True)
    f.elemento("idx", "almacen", 1110, 690, 200, 140, "Índice vectorial", "Chroma", "Opcional; solo lectura.")
    f.elemento("gem", "externo", 1110, 900, 200, 150, "Gemini", None, "Genera respuestas y embeddings.")
    # relaciones
    f.relacion([(490, 210), (490, 340)], "Pide consultas y lecciones", "JSON / HTTP", (506, 258), "start", 190)
    f.relacion([(490, 470), (490, 520)], "Delega", None, (506, 502), "start", 80)
    f.relacion([(490, 650), (490, 700)], "Responde", None, (506, 682), "start", 80)
    f.relacion([(370, 585), (260, 585)], "Lee el curso y las lecciones", None, (315, 560), ancho_etiqueta=104)
    f.relacion([(370, 725), (155, 725), (155, 650)], "Busca por palabras", "por omisión", (165, 700), "start", 190)
    f.relacion([(370, 835), (260, 835)], "Filtra pregunta, fragmentos y salida", None, (315, 810), ancho_etiqueta=104)
    f.relacion([(610, 715), (650, 715), (650, 585), (720, 585)], "Verifica el respaldo", None, (656, 642), "start", 62)
    f.relacion([(610, 765), (720, 765)], "Busca por similitud", None, (665, 800), ancho_etiqueta=104)
    f.relacion([(430, 890), (430, 1010), (260, 1010)], "Lee la memoria de la sesión", None, (345, 985), ancho_etiqueta=104)
    f.relacion([(550, 890), (550, 1010), (720, 1010)], "Pide la respuesta", None, (635, 985), ancho_etiqueta=104)
    f.relacion([(930, 765), (1110, 765)], "Lee fragmentos", "Chroma", (972, 748), "start", 128)
    f.relacion([(850, 830), (850, 925), (1110, 925)], "Pide embeddings", "HTTPS", (840, 918), "end", 110)
    f.relacion([(930, 1015), (1110, 1015)], "Pide la respuesta (MODELO=real)", "HTTPS", (972, 1003), "start", 128)
    return f


# ============================================================= ensamblado
DEFS = (
    '<defs>'
    '<marker id="punta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
    '<path d="M0,0 L10,5 L0,10 z" fill="#707070"/></marker>'
    '<marker id="punta-ini" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
    '<path d="M0,0 L10,5 L0,10 z" fill="#707070"/></marker>'
    '</defs>'
)


def svg_de(ancho, alto, titulo, cuerpo):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" width="{ancho}" height="{alto}" '
            f'font-family="{FUENTE}">\n<title>{escape(titulo)}</title>\n{DEFS}\n'
            f'<rect width="{ancho}" height="{alto}" fill="#fff"/>\n{cuerpo}\n</svg>\n')


def independiente(f, titulo):
    return svg_de(f.ancho, f.alto, titulo, "\n".join(f.partes))


def combinado(niveles):
    ancho = max(n.ancho for n in niveles)
    y = 90
    grupos = []
    for i, n in enumerate(niveles):
        x = 0
        if i:
            grupos.append(f'<line x1="30" y1="{y - 20}" x2="{ancho - 30}" y2="{y - 20}" stroke="#ddd" stroke-width="2"/>')
        grupos.append(f'<g transform="translate({x:g},{y})">\n' + "\n".join(n.partes) + "\n</g>")
        y += n.alto + 40
    cabeza = ('<text x="30" y="46" font-size="30" font-weight="bold" fill="#111">Arquitectura de Lucerna · modelo C4</text>')
    return svg_de(ancho, y, "Arquitectura de Lucerna (modelo C4, niveles 1 a 3)", cabeza + "\n" + "\n".join(grupos))


def generar():
    """Devuelve {ruta: texto SVG} de los cuatro archivos."""
    n1, n2, n3 = nivel1(), nivel2(), nivel3()
    return {
        SALIDAS["nivel-1"]: independiente(n1, "Diagrama de contexto del sistema de Lucerna (C4, nivel 1)"),
        SALIDAS["nivel-2"]: independiente(n2, "Diagrama de contenedores de Lucerna (C4, nivel 2)"),
        SALIDAS["nivel-3"]: independiente(n3, "Diagrama de componentes de la API de Lucerna (C4, nivel 3)"),
        SALIDAS["combinado"]: combinado([n1, n2, n3]),
    }


def huella(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def png_al_dia(texto_combinado):
    """Devuelve None si el PNG viene del SVG combinado actual, o el motivo si no."""
    if not PNG.is_file():
        return "falta docs/diagrama_arquitectura.png"
    if not REGISTRO_PNG.is_file():
        return "no hay registro de que SVG salio el PNG (ejecuta --registrar-png tras exportarlo)"
    if REGISTRO_PNG.read_text(encoding="utf-8").strip() != huella(texto_combinado):
        return "el PNG viene de una version anterior del SVG combinado: exportalo de nuevo y ejecuta --registrar-png"
    return None


def main(argv):
    archivos = generar()
    if "--registrar-png" in argv:
        REGISTRO_PNG.write_text(huella(archivos[SALIDAS["combinado"]]) + "\n", encoding="utf-8")
        print("anotado:", REGISTRO_PNG.relative_to(RAIZ).as_posix())
        return 0
    if "--comprobar" in argv:
        desfasados = [r.relative_to(RAIZ).as_posix() for r, t in archivos.items()
                      if not r.is_file() or r.read_text(encoding="utf-8") != t]
        if desfasados:
            print("Desfasados respecto de generar_c4.py: " + ", ".join(desfasados))
            return 1
        motivo = png_al_dia(archivos[SALIDAS["combinado"]])
        if motivo:
            print("PNG desfasado: " + motivo)
            return 1
        print(f"Los {len(archivos)} SVG y el PNG coinciden con generar_c4.py")
        return 0
    for ruta, texto in archivos.items():
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")
        print("escrito", ruta.relative_to(RAIZ).as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
