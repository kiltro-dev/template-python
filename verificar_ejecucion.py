"""Verifica la ejecucion de extremo a extremo y su bitacora.

Agregados a la version de la leccion, cada uno por un falso verde que se
reprodujo (5 de 5 con codigo de salida 0):
- EJE-1 exige "contiene" no vacio y "fuentes" si no se espera un error:
  un control sin expectativas pasaba siempre.
- EJE-2 exige el mismo total en Antes y Despues ("los mismos escenarios"):
  "12 de 12" -> "14 de 14" contaba como mejora sin mejorar nada.
- EJE-3 compara el codigo del repositorio con el de cada contenedor:
  con un cambio sin reconstruir se media la imagen anterior.
"""

import re
import subprocess
import sys
from pathlib import Path

import httpx2

import ejecutar_escenarios as ee
from escenarios import ESCENARIOS

BITACORA = Path("docs/bitacora_ajustes.md")
COLUMNAS = [
    "Iteración",
    "Qué falló",
    "Palanca",
    "Cambio",
    "Antes",
    "Después",
    "Decisión",
]
MINIMO_ESCENARIOS = 10
MINIMO_CATEGORIAS = 4
MINIMO_ITERACIONES = 2
OBLIGATORIAS = ("fuera de alcance", "error esperado", "control")
CIFRA = re.compile(r"(\d+) de (\d+)")
# Servicio de la composicion -> carpeta de su codigo (en el repo y en /app).
CODIGO = {"api": "servicio", "interfaz": "interfaz"}
HUELLA = (
    "import hashlib, pathlib, sys\n"
    "h = hashlib.sha256()\n"
    "for p in sorted(pathlib.Path(sys.argv[1]).glob('*.py')):\n"
    "    h.update(p.name.encode())\n"
    "    h.update(p.read_bytes())\n"
    "print(h.hexdigest())\n"
)


def escenarios_completos():
    ids = [e["id"] for e in ESCENARIOS]
    categorias = {e["categoria"] for e in ESCENARIOS}
    problemas = []
    if len(ESCENARIOS) < MINIMO_ESCENARIOS:
        problemas.append(
            f"hay {len(ESCENARIOS)} escenarios y se piden "
            f"{MINIMO_ESCENARIOS}"
        )
    if len(set(ids)) != len(ids):
        problemas.append("hay identificadores repetidos")
    if len(categorias) < MINIMO_CATEGORIAS:
        problemas.append(
            f"hay {len(categorias)} categorias y se piden "
            f"{MINIMO_CATEGORIAS}"
        )
    faltan = [c for c in OBLIGATORIAS if c not in categorias]
    if faltan:
        problemas.append(f"faltan las categorias {faltan}")
    sin_expectativa = [
        e["id"]
        for e in ESCENARIOS
        if not e.get("contiene")
        or (e["estado"] < 400 and "fuentes" not in e)
    ]
    if sin_expectativa:
        problemas.append(
            f"escenarios sin contiene o sin fuentes {sin_expectativa}"
        )
    if problemas:
        return False, "; ".join(problemas)
    return True, (
        f"{len(ESCENARIOS)} escenarios en {len(categorias)} categorias"
    )


def filas_de_la_bitacora():
    if not BITACORA.exists():
        return None
    filas = []
    for linea in BITACORA.read_text(encoding="utf-8").splitlines():
        if not linea.startswith("|"):
            continue
        celdas = [
            c.strip() for c in linea.strip().strip("|").split("|")
        ]
        if celdas[0] == "Iteración" or set(celdas[0]) <= set("-: "):
            continue
        if len(celdas) == len(COLUMNAS):
            filas.append(dict(zip(COLUMNAS, celdas)))
    return filas


def bitacora_completa():
    filas = filas_de_la_bitacora()
    if filas is None:
        return False, f"no existe {BITACORA}"
    if len(filas) < MINIMO_ITERACIONES:
        return False, (
            f"hay {len(filas)} iteracion(es) y se piden "
            f"{MINIMO_ITERACIONES}"
        )
    problemas, mejoras = [], 0
    for f in filas:
        vacias = [c for c in COLUMNAS if not f[c]]
        antes, despues = CIFRA.search(f["Antes"]), CIFRA.search(
            f["Después"]
        )
        if vacias:
            problemas.append(
                f"iteracion {f['Iteración']}: vacio {vacias}"
            )
        elif not (antes and despues):
            problemas.append(
                f"iteracion {f['Iteración']}: Antes y Después se "
                'escriben como "9 de 12"'
            )
        elif antes.group(2) != despues.group(2):
            problemas.append(
                f"iteracion {f['Iteración']}: Antes y Después se miden "
                f"con los mismos escenarios ({antes.group(2)} y "
                f"{despues.group(2)})"
            )
        elif f["Decisión"].lower() not in (
            "conservar",
            "descartar",
        ):
            problemas.append(
                f"iteracion {f['Iteración']}: Decisión debe ser "
                "conservar o descartar"
            )
        elif f["Decisión"].lower() == "conservar" and int(
            despues.group(1)
        ) > int(antes.group(1)):
            mejoras += 1
    if not problemas and mejoras == 0:
        problemas.append(
            "ninguna iteracion conservada mejoró el resultado"
        )
    if problemas:
        return False, "; ".join(problemas)
    return (
        True,
        f"{len(filas)} iteraciones, {mejoras} con mejora conservada",
    )


def solucion_responde():
    problemas = []
    for nombre, base in ee.DESTINOS.items():
        try:
            r = httpx2.get(base + "/salud", timeout=5)
            if r.status_code != 200:
                problemas.append(
                    f"{nombre}: estado {r.status_code}"
                )
        except httpx2.HTTPError:
            problemas.append(f"{nombre}: no responde")
    if problemas:
        return (
            False,
            "; ".join(problemas) + " (docker compose up -d)",
        )
    for servicio, carpeta in CODIGO.items():
        en_repo = huella(carpeta)
        en_contenedor = huella(carpeta, servicio)
        if en_contenedor is None:
            problemas.append(f"{servicio}: no se pudo leer su código")
        elif en_repo != en_contenedor:
            problemas.append(
                f"{servicio}: corre otro código que el del repositorio"
            )
    if problemas:
        return (
            False,
            "; ".join(problemas)
            + " (docker compose up -d --build --wait)",
        )
    return True, (
        "la interfaz y la API responden en /salud "
        "y corren el código del repositorio"
    )


def huella(carpeta, servicio=None):
    """SHA-256 de los .py de la carpeta: aqui o dentro del contenedor."""
    orden = [sys.executable]
    if servicio:
        orden = ["docker", "compose", "exec", "-T", servicio, "python"]
    try:
        r = subprocess.run(
            orden + ["-c", HUELLA, carpeta],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def escenarios_cumplen():
    resultados = ee.correr()
    fallan = [r["id"] for r in resultados if r["motivos"]]
    total = len(resultados)
    if fallan:
        return (
            False,
            f"{total - len(fallan)} de {total}; fallan {fallan}",
        )
    return True, f"{total} de {total} escenarios cumplidos"


def repetible_y_coherente():
    primera, segunda = ee.correr(), ee.correr()
    if ee.firma(primera) != ee.firma(segunda):
        return False, "dos corridas dieron resultados distintos"
    cumplidos = sum(1 for r in primera if not r["motivos"])
    conservadas = [
        f
        for f in filas_de_la_bitacora() or []
        if f["Decisión"].lower() == "conservar"
    ]
    cifra = (
        CIFRA.search(conservadas[-1]["Después"])
        if conservadas
        else None
    )
    if not cifra:
        return (
            False,
            "la bitácora no tiene una iteración conservada",
        )
    anotado = (int(cifra.group(1)), int(cifra.group(2)))
    real = (cumplidos, len(primera))
    if anotado != real:
        return False, (
            f"la bitácora dice {anotado[0]} de {anotado[1]} y la "
            f"corrida da {real[0]} de {real[1]}"
        )
    return (
        True,
        f"dos corridas iguales; {real[0]} de {real[1]} como en la bitácora",
    )


COMPROBACIONES = [
    ("EJE-1", "escenarios completos", escenarios_completos),
    ("EJE-2", "bitácora de ajustes", bitacora_completa),
    ("EJE-3", "la solución responde", solucion_responde),
    ("EJE-4", "los escenarios se cumplen", escenarios_cumplen),
    (
        "EJE-5",
        "repetible y coherente con la bitácora",
        repetible_y_coherente,
    ),
]


def ejecutar():
    cumplidas = 0
    for i, (id_, descripcion, prueba) in enumerate(COMPROBACIONES):
        try:
            ok, evidencia = prueba()
        except Exception as error:
            ok, evidencia = False, f"error: {error!r}"
        estado = "PASA " if ok else "FALLA"
        print(f"{estado} {id_} {descripcion} -> {evidencia}")
        cumplidas += 1 if ok else 0
        if id_ == "EJE-3" and not ok:
            break
    total = len(COMPROBACIONES)
    print(f"\n{cumplidas} de {total} comprobaciones cumplidas")
    return cumplidas == total


if __name__ == "__main__":
    sys.exit(0 if ejecutar() else 1)
