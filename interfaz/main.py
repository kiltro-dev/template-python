"""Interfaz web de Lucerna: lector del curso con un chat que cita la lección.

La página se arma en el servidor con la lección pedida (?leccion=id, o la
portada que declara el curso), así se lee sin JavaScript y se ve al abrirla. El
navegador agrega búsqueda, progreso, modo oscuro y el chat. La interfaz
no sabe de qué trata el curso: todo lo pide a la API.

Rutas que usan los verificadores y deben seguir iguales: /, /salud,
/preguntar?texto= y /leccion?leccion_id=.
"""

import hmac
import html
import json
import os
import re
import string
import unicodedata
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from fastapi import FastAPI
from fastapi import Path as RutaURL
from fastapi import Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from markdown_it import MarkdownIt
from pydantic import BaseModel, Field

API_URL = os.environ.get("API_URL", "http://api:8000")
AQUI = Path(__file__).resolve().parent
PLANTILLA = string.Template((AQUI / "plantilla.html").read_text(encoding="utf-8"))
ID_LECCION = re.compile(r"^[a-z0-9-]{1,60}$")
FORMATO_TRAZA = re.compile(r"^[A-Za-z0-9-]{8,64}$")

# Margen sobre el tiempo de la API (embeber + generar + reintentos).
TIMEOUT_CONSULTA = 30
TIMEOUT_PAGINA = 3

app = FastAPI(title="Interfaz de Lucerna")
app.mount("/static", StaticFiles(directory=AQUI / "static"), name="static")


def ancla(titulo):
    """Mismo slug que servicio/rag/fragmentar.py: así las citas enlazan."""
    texto = unicodedata.normalize("NFKD", titulo)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")


def _crear_md():
    md = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])

    def encabezado(renderizador, tokens, i, opciones, entorno):
        token = tokens[i]
        if token.tag in ("h2", "h3"):
            token.attrSet("id", ancla(tokens[i + 1].content))
        return renderizador.renderToken(tokens, i, opciones, entorno)

    md.add_render_rule("heading_open", encabezado)
    return md


MD = _crear_md()


def _traza(request):
    propuesto = request.headers.get("x-request-id", "")
    return propuesto if FORMATO_TRAZA.match(propuesto) else uuid.uuid4().hex


def _ip_cliente(request):
    """La IP del visitante detrás de los proxies: la cabecera que escribe Vercel
    (CABECERA_IP, primera entrada); si no, la última de X-Forwarded-For."""
    cabecera = os.environ.get("CABECERA_IP") or "X-Vercel-Forwarded-For"
    ip = request.headers.get(cabecera, "").split(",")[0].strip()
    if not ip:
        cadena = ",".join(request.headers.getlist("x-forwarded-for"))
        ip = cadena.split(",")[-1].strip()
    if not ip and request.client:
        ip = request.client.host
    return ip[:64]


def _visitante(request):
    """La IP y el país de quien pregunta, o None si no llegó por el proxy.

    Con PROXY_CLAVE solo se atiende lo que trae esa clave, que agrega la
    función de Vercel: así nadie llama directo declarando otra IP u otro país.
    Sin ella (uso local) no se exige nada ni se sabe el país.
    """
    clave = os.environ.get("PROXY_CLAVE", "").strip()
    if not clave:
        return _ip_cliente(request), None
    recibida = request.headers.get("x-proxy-clave", "")
    if not hmac.compare_digest(recibida.encode(), clave.encode()):
        return None
    ip = request.headers.get("x-visitante-ip", "").strip()[:64] or _ip_cliente(request)
    return ip, request.headers.get("x-visitante-pais", "").strip()[:2] or None


def _leer_api(ruta, datos=None, metodo="GET", traza=None, timeout=TIMEOUT_CONSULTA, ip=None,
              pais=None):
    cuerpo = json.dumps(datos).encode() if datos is not None else None
    cabeceras = {"Content-Type": "application/json"}
    if traza:
        cabeceras["X-Request-ID"] = traza
    if ip:
        cabeceras["X-Cliente-Ip"] = ip
    if pais:
        cabeceras["X-Cliente-Pais"] = pais
    peticion = urllib.request.Request(
        API_URL + ruta, data=cuerpo, headers=cabeceras, method=metodo,
    )
    with urllib.request.urlopen(peticion, timeout=timeout) as r:
        return json.loads(r.read())


def _no_disponible():
    return JSONResponse(
        {
            "codigo": "api_no_disponible",
            "mensaje": "No se pudo contactar a la API.",
        },
        status_code=502,
    )


def _con_traza(respuesta, traza):
    respuesta.headers["X-Request-ID"] = traza
    return respuesta


@app.get("/salud")
def salud():
    return {"estado": "ok", "api": API_URL}


SESION = r"^[A-Za-z0-9_-]{8,64}$"


class Pregunta(BaseModel):
    texto: str
    # Identifica la conversación; la memoria vive en el servicio (Bloque 22).
    sesion: str | None = Field(default=None, pattern=SESION)


@app.post("/preguntar")
def preguntar_post(datos: Pregunta, request: Request):
    """La que usa la página: la pregunta viaja en el cuerpo, no en la URL,
    así no queda en registros de acceso, proxies ni historial (RNF-02)."""
    return _consultar(datos.texto, request, datos.sesion)


@app.get("/preguntar")
def preguntar(texto: str, request: Request):
    """Compatibilidad con los verificadores (B38, B40): misma respuesta."""
    return _consultar(texto, request)


@app.delete("/olvidar/{sesion}")
def olvidar(request: Request, sesion: str = RutaURL(pattern=SESION)):
    """«Borrar chat»: el servicio olvida lo que recordaba de esa conversación."""
    traza = _traza(request)
    try:
        urllib.request.urlopen(urllib.request.Request(
            API_URL + "/sesiones/" + sesion, method="DELETE",
            headers={"X-Request-ID": traza},
        ), timeout=TIMEOUT_CONSULTA).close()
        return _con_traza(Response(status_code=204), traza)
    except urllib.error.HTTPError as e:
        return _con_traza(JSONResponse(json.loads(e.read()), status_code=e.code), traza)
    except OSError:
        return _con_traza(_no_disponible(), traza)


def _consultar(texto, request, sesion=None):
    """Envía la pregunta (y su sesión) a la API; devuelve su respuesta tal cual."""
    traza = _traza(request)
    visitante = _visitante(request)
    if visitante is None:
        return _con_traza(JSONResponse({"codigo": "directo"}, status_code=403), traza)
    cuerpo = {"pregunta": texto}
    if sesion:
        cuerpo["sesion"] = sesion
    return _enviar("/consultas", cuerpo, traza, *visitante)


@app.post("/interesados")
def interesados(datos: dict, request: Request):
    """El formulario de contacto. La lista no se publica aquí: solo en la API."""
    return _enviar("/interesados", datos, _traza(request), _ip_cliente(request))


def _enviar(ruta, cuerpo, traza, ip, pais=None):
    try:
        extra = {"pais": pais} if pais else {}  # solo llega por el proxy
        datos = _leer_api(ruta, cuerpo, "POST", traza, ip=ip, **extra)
        return _con_traza(JSONResponse(datos), traza)
    except urllib.error.HTTPError as e:
        return _con_traza(JSONResponse(json.loads(e.read()), status_code=e.code), traza)
    except OSError:
        return _con_traza(_no_disponible(), traza)


@app.get("/leccion")
def leccion(leccion_id: str):
    """Trae la lección de la API y la devuelve renderizada a HTML."""
    if not ID_LECCION.match(leccion_id):
        return JSONResponse(
            {"codigo": "entrada_invalida", "mensaje": "Identificador de leccion invalido."},
            status_code=422,
        )
    try:
        datos = _leer_api(f"/lecciones/{leccion_id}")
    except urllib.error.HTTPError as e:
        return JSONResponse(json.loads(e.read()), status_code=e.code)
    except OSError:
        return _no_disponible()
    return {"id": datos["id"], "titulo": datos["titulo"],
            "html": MD.render(datos["contenido_md"])}


@app.get("/curso")
def curso():
    """El índice del curso, tal como lo da la API."""
    try:
        return _leer_api("/curso", timeout=TIMEOUT_PAGINA)
    except urllib.error.HTTPError as e:
        return JSONResponse(json.loads(e.read()), status_code=e.code)
    except OSError:
        return _no_disponible()


# --- Página ---


def _sin_titulo(markdown):
    """El título va en la cabecera de la página, no repetido en el cuerpo."""
    return re.sub(r"\A# .*\n+", "", markdown)


def _secciones(markdown):
    """Títulos ## fuera de los bloques de código, con su ancla."""
    secciones, en_codigo = [], False
    for linea in markdown.splitlines():
        if linea.lstrip().startswith("```"):
            en_codigo = not en_codigo
        elif not en_codigo and linea.startswith("## "):
            titulo = linea[3:].strip()
            secciones.append((ancla(titulo), titulo))
    return secciones


def _lecciones_en_orden(datos_curso):
    return [
        (modulo, leccion)
        for modulo in datos_curso["modulos"]
        for leccion in modulo["lecciones"]
    ]


def _barra_lateral(datos_curso, actual):
    e = html.escape
    partes = []
    for modulo in datos_curso["modulos"]:
        items = []
        for l in modulo["lecciones"]:
            marca = ' aria-current="page"' if l["id"] == actual else ""
            items.append(
                f'<li><a href="/?leccion={e(l["id"])}" data-id="{e(l["id"])}"{marca}>'
                f'<span class="num">{l["orden"]:02d}</span>'
                f'<span class="txt">{e(l["titulo"])}</span>'
                f'<span class="estado" aria-hidden="true"></span></a></li>'
            )
        partes.append(
            f'<section class="modulo"><h3>{e(modulo["titulo"])}</h3>'
            f'<ol>{"".join(items)}</ol></section>'
        )
    return "".join(partes)


def _indice_secciones(secciones):
    e = html.escape
    return "".join(
        f'<li><a href="#{e(a)}">{e(t)}</a></li>' for a, t in secciones
    )


def _navegacion(orden, posicion):
    e = html.escape
    enlaces = []
    if posicion > 0:
        _, previa = orden[posicion - 1]
        enlaces.append(
            f'<a class="previa" rel="prev" href="/?leccion={e(previa["id"])}">'
            f'<small>Anterior</small><span>{e(previa["titulo"])}</span></a>'
        )
    if posicion < len(orden) - 1:
        _, siguiente = orden[posicion + 1]
        enlaces.append(
            f'<a class="siguiente" rel="next" href="/?leccion={e(siguiente["id"])}">'
            f'<small>Siguiente</small><span>{e(siguiente["titulo"])}</span></a>'
        )
    return "".join(enlaces)


def _pagina(**valores):
    base = {
        "titulo_pagina": "Lucerna",
        "curso_titulo": "",
        "curso_subtitulo": "",
        "barra": "",
        "antetitulo": "Lección",
        "titulo": "Lección no disponible",
        "resumen": "",
        "contenido": "",
        "aviso": "",
        "secciones": "",
        "navegacion": "",
        "leccion_id": "",
        "datos_curso": "null",
        "total": "0",
    }
    base.update(valores)
    return HTMLResponse(PLANTILLA.substitute(base), status_code=200)


def _aviso(texto):
    return f'<div class="aviso" role="status"><p>{html.escape(texto)}</p></div>'


@app.get("/", response_class=HTMLResponse)
def inicio(request: Request, leccion: str | None = None):
    traza = _traza(request)
    try:
        datos_curso = _leer_api("/curso", traza=traza, timeout=TIMEOUT_PAGINA)
    except (OSError, ValueError):
        return _pagina(contenido=_aviso(
            "No se pudo cargar el curso: la API no responde. "
            "Revisa que el servicio esté levantado y recarga la página."
        ))
    orden = _lecciones_en_orden(datos_curso)
    if not orden:
        return _pagina(contenido=_aviso("El curso no tiene lecciones."))
    ids = [l["id"] for _, l in orden]
    pedido = leccion if leccion and ID_LECCION.match(leccion) else None
    portada = datos_curso.get("portada")
    inicial = portada if portada in ids else ids[0]
    actual = pedido if pedido in ids else inicial
    posicion = ids.index(actual)
    modulo, resumen = orden[posicion]
    e = html.escape
    comunes = {
        "curso_titulo": e(datos_curso["titulo"]),
        "curso_subtitulo": e(datos_curso.get("subtitulo", "")),
        "barra": _barra_lateral(datos_curso, actual),
        "datos_curso": json.dumps(datos_curso, ensure_ascii=False).replace("</", "<\\/"),
        "total": str(len(ids)),
        "leccion_id": e(actual),
        "antetitulo": e(f"Lección {resumen['orden']:02d} · {modulo['titulo']}"),
    }
    try:
        datos = _leer_api(f"/lecciones/{actual}", traza=traza, timeout=TIMEOUT_PAGINA)
    except (OSError, ValueError):
        return _pagina(**comunes, titulo=e(resumen["titulo"]), contenido=_aviso(
            "No se pudo cargar esta lección. Recarga la página en un momento."
        ))
    cuerpo = _sin_titulo(datos["contenido_md"])
    aviso_pedido = ""
    if leccion and pedido != actual:
        aviso_pedido = _aviso(f"No existe esa lección; te mostramos «{resumen['titulo']}».")
    return _pagina(
        **comunes,
        titulo_pagina=e(f"{datos['titulo']} · {datos_curso['titulo']}"),
        titulo=e(datos["titulo"]),
        resumen=e(resumen["resumen"]),
        aviso=aviso_pedido,
        contenido=MD.render(cuerpo),
        secciones=_indice_secciones(_secciones(cuerpo)),
        navegacion=_navegacion(orden, posicion),
    )
