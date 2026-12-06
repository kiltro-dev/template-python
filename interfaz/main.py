"""Interfaz web mínima: página con lección y chat que consultan a la API."""

import json
import os
import urllib.error
import urllib.request

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from markdown_it import MarkdownIt

API_URL = os.environ.get("API_URL", "http://api:8000")
MD = MarkdownIt()

app = FastAPI(title="Interfaz de ALINEA")

PAGINA = """<!doctype html>
<meta charset="utf-8">
<title>ALINEA</title>
<h1>ALINEA: tutor con fuentes</h1>
<h2>Lección</h2>
<input id="lid" size="20" value="chunking">
<button onclick="verLeccion()">Ver lección</button>
<div id="leccion"></div>
<h2>Chat</h2>
<input id="q" size="40" placeholder="Escribe tu pregunta">
<button onclick="preguntar()">Preguntar</button>
<pre id="r"></pre>
<script>
async function verLeccion() {
  const id = encodeURIComponent(document.getElementById("lid").value);
  const r = await fetch("/leccion?leccion_id=" + id);
  const datos = await r.json();
  document.getElementById("leccion").innerHTML =
    "<h3>" + datos.titulo + "</h3>" + datos.html;
}
async function preguntar() {
  const q = encodeURIComponent(document.getElementById("q").value);
  const r = await fetch("/preguntar?texto=" + q);
  document.getElementById("r").textContent = JSON.stringify(await r.json(), null, 2);
}
</script>"""


@app.get("/", response_class=HTMLResponse)
def inicio():
    return PAGINA


@app.get("/salud")
def salud():
    return {"estado": "ok", "api": API_URL}


def _leer_api(ruta, datos=None, metodo="GET"):
    cuerpo = json.dumps(datos).encode() if datos is not None else None
    peticion = urllib.request.Request(
        API_URL + ruta, data=cuerpo,
        headers={"Content-Type": "application/json"}, method=metodo,
    )
    with urllib.request.urlopen(peticion, timeout=5) as r:
        return json.loads(r.read())


def _no_disponible():
    return JSONResponse(
        {
            "codigo": "api_no_disponible",
            "mensaje": "No se pudo contactar a la API.",
        },
        status_code=502,
    )


@app.get("/preguntar")
def preguntar(texto: str):
    """Envía la pregunta a la API y devuelve su respuesta tal cual."""
    try:
        return _leer_api("/consultas", {"pregunta": texto}, "POST")
    except urllib.error.HTTPError as e:
        return JSONResponse(json.loads(e.read()), status_code=e.code)
    except OSError:
        return _no_disponible()


@app.get("/leccion")
def leccion(leccion_id: str):
    """Trae la lección de la API y la devuelve renderizada a HTML."""
    try:
        datos = _leer_api(f"/lecciones/{leccion_id}")
    except urllib.error.HTTPError as e:
        return JSONResponse(json.loads(e.read()), status_code=e.code)
    except OSError:
        return _no_disponible()
    return {"id": datos["id"], "titulo": datos["titulo"],
            "html": MD.render(datos["contenido_md"])}
