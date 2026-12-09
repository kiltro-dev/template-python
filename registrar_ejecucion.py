"""Genera docs/registro_ejecucion.md con la evidencia de una corrida.

Uso:
    python registrar_ejecucion.py

Escribe solo la zona automatica (entre AUTO:INICIO y AUTO:FIN).
Lo que escribas fuera de esa zona se conserva.

Dos correcciones a la version de la leccion, ambas comprobadas con
el caso que la leccion dice que el script rechaza:
- Exige que respondan la interfaz y la API. La leccion solo consulta
  la interfaz, que responde /salud aunque la API este detenida, y
  escribia un registro con 0 de 14.
- Busca NOMBRE_KEY=valor en cualquier parte de una linea. ASIGNACION
  solo lo reconoce al comienzo, y en el registro el valor queda dentro
  de una fila de tabla o de una frase.
- Cuenta como fallas los errores de pytest. La leccion solo cuenta
  "failed": un archivo de pruebas que no se puede importar daba
  "0 pasan, 0 fallan", y un error en una fixture quedaba oculto.
"""

import datetime
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

import httpx2

import ejecutar_escenarios as ee
from buscar_secretos import ASIGNACION, ASIGNACION_EN_LINEA, CLAVE_GOOGLE
from escenarios import ESCENARIOS

REGISTRO = Path("docs/registro_ejecucion.md")
BITACORA = Path("docs/bitacora_ajustes.md")
INICIO = "<!-- AUTO:INICIO -->"
FIN = "<!-- AUTO:FIN -->"

# Lo declaras tu. Cada pieza es "real" o "simulado" (o "respaldo").
# El modelo no va aqui: lo informa la API en /salud (modelo_activo).
COMPONENTES = [
    (
        "Interfaz web",
        "real",
        "contenedor lucerna/interfaz",
    ),
    ("API", "real", "contenedor lucerna/api"),
    ("Recuperación", "real", "palabras clave sobre corpus/con-fuente"),
    ("Lecciones", "real", "corpus/con-fuente (servicio/corpus.py)"),
]

DETALLE_MODELO = {
    "simulado": "ModeloSimulado, sin red ni clave",
    "respaldo": "ModeloRespaldo, porque el modelo real no esta listo",
    "real": "modelo real de Gemini",
    "ninguno": "ningun modelo disponible",
}

PARTE_MANUAL = """## Qué se observó

[COMPLETAR] Lo que viste al ejecutar y que las cifras no dicen.

## Qué no se probó

[COMPLETAR] Lo que esta ejecución no demuestra, en una o dos frases.

## Siguiente paso

[COMPLETAR] Una sola acción concreta para la próxima iteración.
"""


def comando(*args):
    r = subprocess.run(args, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def commit_del_codigo():
    codigo, hash_corto = comando(
        "git", "rev-parse", "--short", "HEAD"
    )
    if codigo != 0:
        return "sin repositorio git"
    _, cambios = comando(
        "git", "status", "--porcelain", "--", ".", f":!{REGISTRO}"
    )
    estado = (
        "con cambios sin confirmar" if cambios else "sin cambios"
    )
    return f"{hash_corto} ({estado})"


def imagenes():
    _, texto = comando(
        "docker", "compose", "ps", "--format", "json"
    )
    filas = [json.loads(ln) for ln in texto.splitlines() if ln]
    return ", ".join(
        f"{f['Image']} ({f['Health'] or f['State']})" for f in filas
    )


def modelo_activo():
    """Pregunta a la API que modelo atiende: no lo declara el script."""
    try:
        datos = httpx2.get(
            ee.DESTINOS["api"] + "/salud", timeout=5
        ).json()
    except (httpx2.HTTPError, ValueError):
        return "desconocido"
    return datos.get("modelo_activo", "desconocido")


def pruebas():
    _, texto = comando(sys.executable, "-m", "pytest", "-q")
    pasan = re.search(r"(\d+) passed", texto)
    fallan = re.search(r"(\d+) failed", texto)
    errores = re.search(r"(\d+) errors?\b", texto)
    return (
        int(pasan.group(1)) if pasan else 0,
        sum(int(m.group(1)) for m in (fallan, errores) if m),
    )


def iteraciones():
    if not BITACORA.exists():
        return 0, 0
    filas = [
        ln
        for ln in BITACORA.read_text(encoding="utf-8").splitlines()
        if ln.startswith("| ") and ln[2].isdigit()
    ]
    conservadas = sum(1 for ln in filas if "| conservar |" in ln)
    return len(filas), conservadas


def zona_automatica():
    resultados = ee.correr("interfaz")
    cumplidos = sum(1 for r in resultados if not r["motivos"])
    pasan, fallan = pruebas()
    hechas, conservadas = iteraciones()
    ahora = datetime.datetime.now(datetime.timezone.utc)
    lineas = [
        "## Ejecución",
        "",
        "| Campo | Valor |",
        "|---|---|",
        f"| Fecha (UTC) | {ahora:%Y-%m-%d %H:%M:%S} |",
        f"| Commit del código | {commit_del_codigo()} |",
        f"| Python | {platform.python_version()} |",
        f"| Imágenes | {imagenes()} |",
        "",
        "## Componentes",
        "",
        "| Componente | Modo | Detalle |",
        "|---|---|---|",
    ]
    modelo = modelo_activo()
    detalle = DETALLE_MODELO.get(modelo, "no se pudo consultar")
    filas = COMPONENTES + [("Modelo", modelo, detalle)]
    lineas += [f"| {c} | {m} | {d} |" for c, m, d in filas]
    lineas += [
        "",
        "## Resultados",
        "",
        f"- Escenarios: {cumplidos} de {len(resultados)} cumplidos "
        "(por la interfaz).",
        f"- Pruebas automáticas: {pasan} pasan, {fallan} fallan.",
        f"- Ajustes: {hechas} iteraciones, {conservadas} conservadas "
        "(ver docs/bitacora_ajustes.md).",
        "",
        "| Escenario | Categoría | Resultado |",
        "|---|---|---|",
    ]
    for r in resultados:
        veredicto = (
            "pasa" if not r["motivos"] else "; ".join(r["motivos"])
        )
        lineas.append(
            f"| {r['id']} | {r['categoria']} | {veredicto} |"
        )
    return "\n".join(lineas)


def con_forma_de_secreto(texto):
    return bool(
        CLAVE_GOOGLE.search(texto)
        or ASIGNACION.search(texto)
        or ASIGNACION_EN_LINEA.search(texto)
    )


def armar(zona, previo):
    if previo and INICIO in previo and FIN in previo:
        antes, _, resto = previo.partition(INICIO)
        _, _, despues = resto.partition(FIN)
        return f"{antes}{INICIO}\n{zona}\n{FIN}{despues}"
    return (
        "# Registro de ejecución\n\n"
        f"{INICIO}\n{zona}\n{FIN}\n\n{PARTE_MANUAL}"
    )


def main():
    for base in ee.DESTINOS.values():
        try:
            httpx2.get(base + "/salud", timeout=5)
        except httpx2.HTTPError:
            print(
                "La solución no responde: ejecuta docker compose up -d"
            )
            return 1
    zona = zona_automatica()
    previo = (
        REGISTRO.read_text(encoding="utf-8")
        if REGISTRO.exists()
        else ""
    )
    texto = armar(zona, previo)
    if con_forma_de_secreto(texto):
        print("El registro tiene forma de secreto: no se escribio.")
        return 1
    REGISTRO.write_text(texto, encoding="utf-8")
    print(f"Registro escrito en {REGISTRO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
