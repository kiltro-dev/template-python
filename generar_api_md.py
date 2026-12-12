"""Genera docs/api.md ejecutando cada ejemplo contra la aplicación.

Uso:
    python generar_api_md.py              # escribe docs/api.md
    python generar_api_md.py --comprobar  # falla si no está al día

Se ejecuta desde la raíz del repositorio. No necesita Docker ni clave: los
ejemplos se ejecutan contra la aplicación en memoria, con el modelo simulado.
"""

import contextlib
import json
import logging
import os
import re
import sys
import warnings
from pathlib import Path

from ejemplos_api import ENTORNO_BASE, EJEMPLOS


@contextlib.contextmanager
def con_entorno(entorno):
    """Fija variables de entorno y las restaura al salir. Un valor None la quita."""
    antes = {nombre: os.environ.get(nombre) for nombre in entorno}
    for nombre, valor in entorno.items():
        if valor is None:
            os.environ.pop(nombre, None)
        else:
            os.environ[nombre] = valor
    try:
        yield
    finally:
        for nombre, valor in antes.items():
            if valor is None:
                os.environ.pop(nombre, None)
            else:
                os.environ[nombre] = valor


@contextlib.contextmanager
def en_silencio():
    """Apaga el log y los avisos de la aplicación mientras se ejecutan los ejemplos.

    El aviso de LangChain sobre su memoria no dice nada de la API y ensucia la salida.
    """
    logging.disable(logging.CRITICAL)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            yield
    finally:
        logging.disable(logging.NOTSET)


# Algunos módulos de src/ cargan el .env al importarse; el entorno base evita que
# el documento dependa de quién lo genere.
with con_entorno(ENTORNO_BASE):
    from fastapi.testclient import TestClient

    from servicio import logica
    from servicio.main import app

SALIDA = Path(__file__).resolve().parent / "docs" / "api.md"
BASE = "http://127.0.0.1:8000"
CORRECTA = "Respuesta correcta."
MAX_LISTA = 2
MAX_TEXTO = 400

SALUD_CAMPOS = {
    "estado": "`ok` si hay un modelo y una búsqueda que puedan atender; `error` si no (con estado 503).",
    "modelo_activo": "Modelo que atiende ahora: `simulado`, `real` o `respaldo`. `ninguno` si no hay.",
    "entorno": "Valor de `ENTORNO`: `desarrollo` o `produccion`.",
    "modelo": "`configurado` si hay `GEMINI_API_KEY`; `sin clave` si no.",
    "recuperacion": "Cómo se busca en el curso: `palabras` o `vectorial`, según `RECUPERACION`.",
    "recuperacion_activa": "Solo si se pidió `vectorial`, no está disponible y el respaldo está permitido: `palabras`.",
    "motivo": "Solo cuando hay un problema: por qué.",
}


def regla(esquema):
    """Resume las restricciones de un campo en una frase corta."""
    if "anyOf" in esquema:  # un campo opcional: se describe el tipo que no es nulo
        esquema = next(e for e in esquema["anyOf"] if e.get("type") != "null")
    partes = []
    if "minLength" in esquema and "maxLength" in esquema:
        partes.append(f"{esquema['minLength']} a {esquema['maxLength']} caracteres")
    elif "maxLength" in esquema:
        partes.append(f"hasta {esquema['maxLength']} caracteres")
    if "pattern" in esquema:
        partes.append(f"formato `{esquema['pattern']}`")
    return ", ".join(partes) or "sin restricción"


def tipo(esquema):
    """El tipo de un campo, en una palabra: texto, entero, lista de X o un modelo."""
    if "$ref" in esquema:
        return esquema["$ref"].rsplit("/", 1)[1]
    if "anyOf" in esquema:
        validos = [e for e in esquema["anyOf"] if e.get("type") != "null"]
        return tipo(validos[0]) + " (opcional)"
    if esquema.get("type") == "array":
        return "lista de " + tipo(esquema["items"])
    return {"string": "texto", "integer": "entero", "number": "número",
            "boolean": "booleano"}.get(esquema.get("type"), esquema.get("type", "objeto"))


def esquema_de(spec, ref):
    return spec["components"]["schemas"][ref.rsplit("/", 1)[1]]


def abreviar(valor):
    """Acorta una respuesta larga: dos elementos por lista y textos cortados con «…»."""
    if isinstance(valor, str):
        return valor if len(valor) <= MAX_TEXTO else valor[:MAX_TEXTO].rstrip() + "…"
    if isinstance(valor, list):
        corto = [abreviar(v) for v in valor[:MAX_LISTA]]
        if len(valor) > MAX_LISTA:
            corto.append(f"… ({len(valor) - MAX_LISTA} más)")
        return corto
    if isinstance(valor, dict):
        return {k: abreviar(v) for k, v in valor.items()}
    return valor


def curl(ej):
    orden = f"curl -s {BASE}{ej['ruta']}"
    if ej["metodo"] != "GET":
        orden = f"curl -s -X {ej['metodo']} {BASE}{ej['ruta']}"
    if "cuerpo" in ej:  # curl pone él mismo la cabecera de formulario
        return f"{orden} -d '{ej['cuerpo']}'"
    if "json" in ej:
        cuerpo = json.dumps(ej["json"], ensure_ascii=False)
        orden = (
            f"curl -s -X {ej['metodo']} {BASE}{ej['ruta']} \\\n"
            '  -H "Content-Type: application/json" \\\n'
            f"  -d '{cuerpo}'"
        )
    return orden


def ejecutar(cliente, ej):
    """Ejecuta el ejemplo y devuelve (estado, cuerpo); el cuerpo es None si no hay."""
    with con_entorno({**ENTORNO_BASE, **ej.get("entorno", {})}), en_silencio():
        r = cliente.request(
            ej["metodo"], ej["ruta"], json=ej.get("json"),
            content=ej.get("cuerpo"), headers=ej.get("cabeceras"),
        )
    return r.status_code, (r.json() if r.content else None)


def plantillas(spec=None):
    """Las rutas del contrato, como /lecciones/{leccion_id}."""
    return list((spec or app.openapi())["paths"])


def ruta_de(ejemplo_ruta, rutas=None):
    """/lecciones/chunking se documenta bajo /lecciones/{leccion_id}."""
    for plantilla in rutas or plantillas():
        patron = "^" + re.sub(r"\{[^}]+\}", "[^/]+", plantilla) + "$"
        if re.match(patron, ejemplo_ruta):
            return plantilla
    return ejemplo_ruta


def condicion(ej):
    """Frase que dice con qué variables se obtiene el ejemplo."""
    partes = [
        f"sin `{n}`" if v is None else f"con `{n}={v}`"
        for n, v in ej.get("entorno", {}).items()
    ]
    if not partes:
        return None
    return f"Se obtiene arrancando el servicio {' y '.join(partes)}."


def seccion_ejemplo(cliente, ej, codigos):
    estado, cuerpo = ejecutar(cliente, ej)
    lineas = [f"#### {ej['id']}. {ej['titulo']}", ""]
    for frase in (ej.get("nota"), condicion(ej)):
        if frase:
            lineas += [frase, ""]
    lineas += ["```", curl(ej), "```", ""]
    if cuerpo is None:
        lineas += [f"Respuesta: estado **{estado}**, sin cuerpo.", ""]
        return lineas
    corto = abreviar(cuerpo)
    lineas += [f"Respuesta: estado **{estado}**.", ""]
    if corto != cuerpo:
        lineas += ["_Respuesta abreviada: se muestran los primeros elementos de cada lista y los textos largos terminan en «…»._", ""]
    lineas += ["```json", json.dumps(corto, ensure_ascii=False, indent=2), "```", ""]
    if isinstance(cuerpo, dict) and "codigo" in cuerpo:
        codigos.add((estado, cuerpo["codigo"]))
    return lineas


def tabla_del_cuerpo(esquema):
    """La tabla de campos que se envían: nombre, si es obligatorio, regla y descripción."""
    obligatorios = set(esquema.get("required", []))
    lineas = ["**Cuerpo (JSON)**", "", "| Campo | Obligatorio | Regla | Descripción |",
              "|-------|-------------|-------|-------------|"]
    for nombre, e in esquema["properties"].items():
        obligatorio = "sí" if nombre in obligatorios else "no"
        lineas.append(f"| `{nombre}` | {obligatorio} | {regla(e)} | {e['description']} |")
    return lineas + [""]


def tabla_respuesta(spec, esquema, titulo):
    lineas = [f"**{titulo}**", "", "| Campo | Tipo | Descripción |", "|-------|------|-------------|"]
    for nombre, e in esquema["properties"].items():
        lineas.append(f"| `{nombre}` | {tipo(e)} | {e['description']} |")
    return lineas + [""]


def datos_extra(ruta):
    """Tablas que el contrato no trae y quien usa la API necesita."""
    if ruta == "/salud":
        lineas = ["**Campos de la respuesta**", "", "| Campo | Significado |", "|-------|-------------|"]
        lineas += [f"| `{n}` | {t} |" for n, t in SALUD_CAMPOS.items()]
        return lineas + [""]
    if ruta == "/consultas":
        return [
            "**Cómo leer la respuesta**",
            "",
            "- `fuentes` lista el archivo de cada lección que respalda la respuesta, por ejemplo `chunking.md`. "
            "La respuesta no repite el nombre de la lección en su texto: la cita es este campo.",
            "- **El modelo simulado no redacta**: devuelve el resumen de la lección que mejor coincide. "
            "Sirve para saber en qué lección buscar, no para contestar matices: ante una pregunta específica "
            "puede devolver la misma respuesta general (como en E-03). Que conteste exactamente lo preguntado "
            "solo se puede esperar de un modelo real.",
            "- Para leer esa lección, pide `GET /lecciones/chunking`: el identificador es el nombre del archivo sin `.md`.",
            "- Así se comprueba una respuesta: busca en la lección citada los datos concretos de la respuesta. "
            "El modelo simulado copia texto del material, incluido el resumen de la lección, que `contenido_md` no trae; "
            "por eso la frase completa puede no aparecer igual, pero sus datos sí. "
            "Una cifra: `curl -s http://127.0.0.1:8000/lecciones/embeddings | grep -o \"768\"`. "
            "Un término sin cifra: `curl -s http://127.0.0.1:8000/lecciones/chunking | grep -o -i solape`. "
            "Cuenta como correcta una respuesta que cita la lección que trata el tema y cuyos datos aparecen en ella. "
            "No hace falta leer la lección entera.",
            "- El tutor responde sobre el contenido de las lecciones. Para conocer la estructura del curso, "
            "sus módulos y lecciones, usa `GET /curso`.",
            "- Cuando el curso no cubre la pregunta, la respuesta es «No encuentro esa información en el material.», "
            "con `fuentes` vacía; no es un error (estado 200). La búsqueda es por palabras: una pregunta con otras "
            "palabras que las de la lección puede no encontrarla. Para acertar, usa en la pregunta las palabras "
            "que usaría la lección: por ejemplo, «chunking» y no «partir documentos», o «embeddings» y no "
            "«representación numérica». Si no hay respuesta, prueba con otras palabras. Para saber si el curso trata el tema "
            "aunque el tutor no lo encuentre, busca una palabra en las lecciones de la tabla de "
            "`GET /lecciones/{leccion_id}`: "
            "`for l in seguridad evaluacion; do curl -s http://127.0.0.1:8000/lecciones/$l | grep -qi invent && echo $l; done` "
            "imprime las lecciones donde aparece «invent».",
            "",
        ]
    if ruta == "/lecciones/{leccion_id}":
        lineas = ["**Lecciones que existen**", "", "| Identificador | Título |", "|---------------|--------|"]
        for modulo in logica.describir_curso()["modulos"]:
            for leccion in modulo["lecciones"]:
                lineas.append(f"| `{leccion['id']}` | {leccion['titulo']} |")
        return lineas + [
            "", "Cualquier otro identificador da 404.", "",
            "El campo `contenido_md` es texto Markdown dentro de un JSON, con los saltos de línea escritos como `\\n`. "
            "Para leerlo en la terminal (usa `python3`, el Python del sistema; en algunos equipos se llama `python`): "
            "`curl -s http://127.0.0.1:8000/lecciones/chunking | python3 -c \"import sys, json; "
            "print(json.load(sys.stdin)['contenido_md'])\"`. Si no tienes Python, `curl -s http://127.0.0.1:8000/lecciones/chunking` "
            "muestra el mismo JSON sin filtrar. En el navegador, la interfaz muestra la misma "
            "lección ya formateada: `http://127.0.0.1:8080/?leccion=chunking`.", "",
        ]
    return []


def seccion_operacion(cliente, spec, metodo, ruta, op, codigos):
    lineas = [f"## {metodo.upper()} {ruta}", "", op["summary"] + ".", ""]
    if op.get("description"):
        lineas += [op["description"], ""]
    if op.get("parameters"):
        lineas += ["**Parámetro de ruta**", "", "| Nombre | Regla | Descripción |", "|--------|-------|-------------|"]
        for p in op["parameters"]:
            lineas.append(f"| `{p['name']}` | {regla(p['schema'])} | {p['description']} |")
        lineas.append("")
    if "requestBody" in op:
        ref = op["requestBody"]["content"]["application/json"]["schema"]["$ref"]
        lineas += tabla_del_cuerpo(esquema_de(spec, ref))
    lineas += datos_extra(ruta)
    respuesta = op["responses"].get("200", {}).get("content", {}).get("application/json")
    if respuesta and "$ref" in respuesta["schema"]:
        lineas += tabla_respuesta(spec, esquema_de(spec, respuesta["schema"]["$ref"]), "Campos de la respuesta correcta")
    lineas += ["**Respuestas**", "", "| Estado | Significado |", "|--------|-------------|"]
    for codigo, r in op["responses"].items():
        if codigo in ("200", "204"):
            texto = CORRECTA if codigo == "200" else "Hecho, sin cuerpo."
        else:
            texto = r["description"]
        lineas.append(f"| {codigo} | {texto} |")
    lineas += ["", "**Ejemplos**", ""]
    rutas = plantillas(spec)
    for ej in EJEMPLOS:
        if ej["metodo"] == metodo.upper() and ruta_de(ej["ruta"], rutas) == ruta:
            lineas += seccion_ejemplo(cliente, ej, codigos)
    return lineas


def seccion_errores(spec, codigos):
    campos = esquema_de(spec, "#/components/schemas/ErrorRespuesta")
    lineas = ["## Formato de los errores", "", "Todos los errores tienen la misma forma:", ""]
    lineas += ["| Campo | Descripción |", "|-------|-------------|"]
    lineas += [f"| `{n}` | {e['description']} |" for n, e in campos["properties"].items()]
    lineas += ["", "`campo` dice dónde falló la entrada (`cuerpo` si el cuerpo entero no es un JSON válido). "
               "El texto de `problema` lo escribe la librería de validación y está en inglés.", ""]
    lineas += ["Los códigos que devuelven los ejemplos de este documento:", ""]
    lineas += ["| Estado | Código |", "|--------|--------|"]
    lineas += [f"| {estado} | `{codigo}` |" for estado, codigo in sorted(codigos)]
    return lineas + [""]


def sin_ejemplos(spec):
    """Operaciones del servicio que ningún ejemplo ilustra."""
    rutas = plantillas(spec)
    cubiertas = {(ej["metodo"], ruta_de(ej["ruta"], rutas)) for ej in EJEMPLOS}
    return [
        f"{metodo.upper()} {ruta}"
        for ruta, metodos in spec["paths"].items()
        for metodo in metodos
        if (metodo.upper(), ruta) not in cubiertas
    ]


def documento():
    cliente = TestClient(app, raise_server_exceptions=False)
    spec = app.openapi()
    codigos = set()
    lineas = [
        "# Referencia de la API",
        "",
        "Generado por `generar_api_md.py`: cada respuesta es la que el servicio devuelve al ejecutar "
        "el ejemplo, con el modelo simulado, la búsqueda por palabras y sin clave. No se edita a mano.",
        "",
        f"Dirección base: {BASE}",
        "",
        "La documentación interactiva del servicio está en `/docs`: permite probar cualquier operación sin escribir comandos. "
        "En Windows PowerShell, `curl` es el nombre de otra orden: escribe `curl.exe`; y el JSON entre comillas simples "
        "suele necesitar ajustes, así que `/docs` es la alternativa más simple.",
        "",
    ]
    for ruta, metodos in spec["paths"].items():
        for metodo, op in metodos.items():
            lineas += seccion_operacion(cliente, spec, metodo, ruta, op, codigos)
    lineas += seccion_errores(spec, codigos)
    return "\n".join(lineas)


def main(argumentos):
    faltan = sin_ejemplos(app.openapi())
    if faltan:
        print("sin ejemplos: " + ", ".join(faltan))
        return 1
    texto = documento()
    if "--comprobar" in argumentos:
        actual = SALIDA.read_text(encoding="utf-8") if SALIDA.is_file() else ""
        if actual != texto:
            print(f"{SALIDA.name} está desactualizado: ejecuta python generar_api_md.py")
            return 1
        print(f"{SALIDA.name} está al día con el servicio")
        return 0
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(texto, encoding="utf-8")
    print(f"escrito docs/{SALIDA.name}: {len(EJEMPLOS)} ejemplos ejecutados")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
