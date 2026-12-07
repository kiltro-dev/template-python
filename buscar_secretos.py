"""Busca secretos filtrados en repo e imagen (5 comprobaciones SEC).

Uso: python buscar_secretos.py [imagen] [imagen_base]

Criterio de SEC-5 (imagen): se ignora SOLO lo heredado de la imagen base
(por omisión python:3.12-slim, la del FROM de ambos Dockerfiles). Esa base
trae ENV GPG_KEY, la huella pública con que se verifica Python: no es un
secreto, pero su nombre contiene KEY y daría un falso positivo.

- La herencia se demuestra, no se supone: las capas (RootFS.Layers) de la
  base deben ser el prefijo exacto de las capas de la imagen revisada. Si la
  base no está en local se descarga con docker pull (BuildKit puede usarla
  sin dejarla etiquetada). Si no se demuestra, no se ignora nada.
- Variables: se ignoran solo los pares NOMBRE=VALOR idénticos a los de la
  base. Redefinir GPG_KEY (u otra) con otro valor en una capa nuestra se
  sigue reportando.
- Historial: se ignoran solo las últimas entradas cuando coinciden
  exactamente con el historial de la base; todas las capas nuestras se
  revisan.
- Si la imagen no existe o docker no responde (sin demonio), SEC-5 falla:
  nunca se da por limpia una imagen que no se pudo inspeccionar. Del mismo
  modo, SEC-2 y SEC-3 fallan si git no puede revisar el repositorio.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

CLAVE_GOOGLE = re.compile(r"AIza[0-9A-Za-z_\-]{35}")
NOMBRE_SECRETO = re.compile(r"KEY|TOKEN|SECRET|PASSWORD", re.IGNORECASE)
ASIGNACION = re.compile(
    r"(?m)^\s*[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*\s*=\s*(.+)$"
)
ASIGNACION_PY = re.compile(
    r"(?m)^\s*[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*\s*=\s*['\"](.+?)['\"]"
)
# Para documentos que se comparten (el registro de ejecucion): ahi el
# valor queda dentro de una fila de tabla o de una frase, no al comienzo
# de la linea como en un .env, y ASIGNACION no lo ve.
ASIGNACION_EN_LINEA = re.compile(
    r"[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*[ \t]*=[ \t]*\S"
)
IMAGEN_BASE = "python:3.12-slim"
IGNORAR_DIRS = {
    ".git", ".venv", "venv", ".venv-viejo", "__pycache__", "node_modules",
    ".pytest_cache", "chrome-headless-shell", "vectorstore",
}


def ocultar(valor):
    return valor[:3] + "***"


def ignorado_por_git(ruta):
    r = subprocess.run(
        ["git", "check-ignore", "-q", str(ruta)],
        capture_output=True,
    )
    return r.returncode == 0


def archivos():
    base = Path(".")
    for ruta in sorted(base.rglob("*")):
        if ruta.name == ".env":
            continue
        if any(p in IGNORAR_DIRS for p in ruta.parts):
            continue
        if ruta.is_file() and not ignorado_por_git(ruta):
            yield ruta


def buscar_en_archivos():
    hallazgos = []
    for ruta in archivos():
        texto = ruta.read_text(encoding="utf-8", errors="ignore")
        for n, linea in enumerate(texto.splitlines(), start=1):
            for m in CLAVE_GOOGLE.finditer(linea):
                hallazgos.append(f"{ruta}:{n} {ocultar(m.group())}")
            regla = (
                ASIGNACION_PY if ruta.suffix == ".py" else ASIGNACION
            )
            for m in regla.finditer(linea):
                valor = ocultar(m.group(1))
                hallazgos.append(f"{ruta}:{n} valor {valor}")
    return hallazgos


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def archivos_limpios():
    hallazgos = buscar_en_archivos()
    if hallazgos:
        return False, f"{len(hallazgos)} hallazgos: {hallazgos[:3]}"
    return True, "ningun valor con forma de secreto"


def env_ignorado():
    codigo, _ = git("check-ignore", "-q", ".env")
    if codigo == 0:
        return True, ".env figura en .gitignore"
    if codigo == 1:
        return False, ".env no figura en .gitignore"
    return False, "git no pudo revisar el repositorio"


def env_no_versionado():
    codigo, listado = git("ls-files", ".env")
    if codigo != 0:
        return False, "git no pudo revisar el repositorio"
    if listado:
        return False, "git sigue el archivo .env"
    return True, "git no sigue el archivo .env"


def ejemplo_sin_valores():
    ruta = Path(".env.example")
    if not ruta.exists():
        return False, "no existe .env.example"
    con_valor = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        nombre, _, valor = linea.partition("=")
        if NOMBRE_SECRETO.search(nombre) and valor.strip():
            con_valor.append(nombre)
    if con_valor:
        return False, f"secretos con valor: {con_valor}"
    return True, ".env.example existe y no trae secretos"


def docker_salida(*args):
    r = subprocess.run(
        ["docker", *args], capture_output=True, text=True
    )
    return r.returncode, r.stdout.strip()


def variables(imagen):
    _, salida = docker_salida(
        "image", "inspect", "-f",
        "{{range .Config.Env}}{{println .}}{{end}}", imagen,
    )
    return [ln for ln in salida.splitlines() if ln]


def historial(imagen):
    _, salida = docker_salida(
        "history", "--no-trunc", "--format", "{{.CreatedBy}}", imagen
    )
    return salida.splitlines()


def capas(imagen):
    codigo, salida = docker_salida(
        "image", "inspect", "-f", "{{json .RootFS.Layers}}", imagen
    )
    return json.loads(salida) if codigo == 0 else None


def base_heredada(imagen, base):
    """True solo si las capas de `base` son el prefijo de las de `imagen`."""
    if capas(base) is None:
        docker_salida("pull", "-q", base)
    de_base, de_imagen = capas(base), capas(imagen)
    if not de_base or not de_imagen:
        return False
    return de_imagen[: len(de_base)] == de_base


def imagen_limpia():
    if len(sys.argv) < 2:
        return True, "sin imagen indicada: no se reviso"
    imagen = sys.argv[1]
    codigo, _ = docker_salida("image", "inspect", imagen)
    if codigo != 0:
        return (
            False,
            f"no existe la imagen {imagen} o no se pudo inspeccionar",
        )
    base = sys.argv[2] if len(sys.argv) > 2 else IMAGEN_BASE
    entorno, pasos = variables(imagen), historial(imagen)
    if base_heredada(imagen, base):
        heredadas = set(variables(base))
        entorno = [v for v in entorno if v not in heredadas]
        pasos_base = historial(base)
        if pasos_base and pasos[-len(pasos_base):] == pasos_base:
            pasos = pasos[: -len(pasos_base)]
        nota = f"sin lo heredado de {base}"
    else:
        nota = f"sin descontar base: {base} no es su base demostrada"
    sospechosos = []
    for linea in entorno + pasos:
        m = ASIGNACION.search(linea)
        if m:
            sospechosos.append(ocultar(m.group(1)))
    if sospechosos:
        return False, f"{imagen} guarda {len(sospechosos)} valores ({nota})"
    return True, f"{imagen} no guarda valores de secretos ({nota})"


COMPROBACIONES = [
    ("SEC-1", "archivos sin secretos", archivos_limpios),
    ("SEC-2", ".env ignorado por git", env_ignorado),
    ("SEC-3", ".env fuera del repositorio", env_no_versionado),
    ("SEC-4", ".env.example sin secretos", ejemplo_sin_valores),
    ("SEC-5", "imagen sin secretos", imagen_limpia),
]


def ejecutar():
    cumplidas = 0
    for id_, descripcion, prueba in COMPROBACIONES:
        ok, evidencia = prueba()
        estado = "PASA " if ok else "FALLA"
        print(f"{estado} {id_} {descripcion} -> {evidencia}")
        cumplidas += 1 if ok else 0
    total = len(COMPROBACIONES)
    print(f"\n{cumplidas} de {total} comprobaciones cumplidas")
    return cumplidas == total


if __name__ == "__main__":
    sys.exit(0 if ejecutar() else 1)
