"""Verifica que el README sea completo y que no mienta (Bloque 44).

Uso:
    python verificar_readme.py

Se ejecuta desde la raiz del repositorio. Nueve reglas (README-1 a README-9):
cada afirmacion del README se cruza con su fuente de verdad (compose.yaml,
Dockerfile, .env.example, el codigo y los archivos del repositorio).
"""

import re
import subprocess
import sys
import textwrap
from pathlib import Path

import buscar_secretos
from contar_friccion import normal, secciones

README = Path("README.md")
# Documentos que cuelgan del README y tambien se vigilan: sus rutas y comandos no se pudren.
HISTORIAL = Path("docs/historial_gates.md")
SECCIONES = {
    "requisitos": "Requisitos",
    "instalacion": "Instalación",
    "configuracion": "Configuración",
    "arrancar": "Cómo arrancar",
    "comprobar": "Cómo comprobar",
    "pruebas": "Pruebas",
    "decisiones": "Decisiones",
    "limitaciones": "Limitaciones",
    "estructura": "Estructura",
    "problemas": "Problemas frecuentes",
}
MODULOS = {"pytest", "venv", "uvicorn"}
PERMITIDAS = {".env", ".venv"}
EXTENSIONES = (".py", ".md", ".yaml", ".txt", ".png")
# Carpetas con codigo que lee variables de entorno.
CODIGO = ("servicio", "interfaz")


def cuerpo_de(texto, clave):
    for titulo, cuerpo in secciones(texto).items():
        if clave in titulo:
            return cuerpo
    return ""


def candidatos(texto):
    """Comandos del README: lineas de bloques y codigo en linea."""
    comandos = []
    for bloque in re.findall(r"```[^\n]*\n(.*?)```", texto, re.S):
        comandos += [l.strip() for l in bloque.splitlines()]
    sin_bloques = re.sub(r"```.*?```", "", texto, flags=re.S)
    comandos += re.findall(r"`([^`\n]+)`", sin_bloques)
    return [c for c in comandos if c and not c.startswith("#")]


def secciones_presentes(texto):
    titulos = list(secciones(texto))
    faltan = [
        nombre for clave, nombre in SECCIONES.items()
        if not any(clave in t for t in titulos)
    ]
    if faltan:
        return False, "faltan las secciones: " + ", ".join(faltan)
    return True, f"{len(SECCIONES)} secciones presentes"


def variables_declaradas():
    """Las de .env.example, activas o comentadas como opcionales (# NOMBRE=valor)."""
    ejemplo = Path(".env.example").read_text(encoding="utf-8")
    return set(re.findall(r"^#? ?([A-Z][A-Z0-9_]*)=", ejemplo, re.M))


def variables_leidas():
    leidas = set()
    for carpeta in CODIGO:
        for ruta in Path(carpeta).rglob("*.py"):
            leidas |= set(
                re.findall(r'environ\.get\("([A-Z0-9_]+)"', ruta.read_text(encoding="utf-8"))
            )
    return leidas


def variables(texto):
    declaradas, leidas = variables_declaradas(), variables_leidas()
    cuerpo = cuerpo_de(texto, "configuracion")
    lineas = {}
    for n in re.findall(r"`([A-Z][A-Z0-9_]{2,})`", cuerpo):
        lineas[n] = next(l for l in cuerpo.splitlines() if f"`{n}`" in l)
    problemas = []
    for n in sorted(leidas - declaradas):
        problemas.append(f"{n} se lee en el codigo y no esta en .env.example")
    for n in sorted(declaradas - set(lineas)):
        problemas.append(f"{n} no esta documentada en el README")
    for n in sorted(set(lineas) - declaradas):
        problemas.append(f"{n} esta en el README y no existe")
    etiqueta = re.compile(r"\((secreto|configuracion)\)")
    for n, linea in sorted(lineas.items()):
        if not etiqueta.search(normal(linea)):
            problemas.append(f"{n} no dice si es secreto o dato")
    if problemas:
        return False, "; ".join(problemas)
    return True, f"{len(declaradas)} variables, todas documentadas"


def _modulo_existe(nombre):
    ruta = Path(nombre.replace(".", "/"))
    return ruta.is_dir() or ruta.with_suffix(".py").is_file()


def comandos_validos(texto):
    problemas, vistos = [], 0
    for c in candidatos(texto):
        m = re.match(r"python3? +(-m +([\w.]+)|(\S+\.py))", c)
        if m:
            vistos += 1
            modulo = m.group(2)
            if modulo and modulo not in MODULOS and not _modulo_existe(modulo):
                problemas.append(f"modulo desconocido: {c}")
            if m.group(3) and not Path(m.group(3)).is_file():
                problemas.append(f"no existe {m.group(3)}")
        m = re.match(r"cp +(\S+) +\S+$", c)
        if m:
            vistos += 1
            if not Path(m.group(1)).is_file():
                problemas.append(f"no existe {m.group(1)}")
        m = re.match(r"pip install -r +(\S+)", c)
        if m:
            vistos += 1
            if not Path(m.group(1)).is_file():
                problemas.append(f"no existe {m.group(1)}")
    if vistos == 0:
        return False, "el README no trae ningun comando que ejecutar"
    if problemas:
        return False, "; ".join(sorted(set(problemas)))
    return True, f"{vistos} comandos apuntan a archivos que existen"


def ignorada_por_git(ruta):
    """Un artefacto que se genera (indice/, vectorstore/) y git ignora: no viaja en un clon."""
    r = subprocess.run(["git", "check-ignore", "-q", ruta], capture_output=True)
    return r.returncode == 0


def sin_comentarios(texto):
    """Los comentarios HTML (por ejemplo, el enlace del video que aun no existe) no cuentan."""
    return re.sub(r"<!--.*?-->", "", texto, flags=re.S)


def ancla(titulo):
    """La ancla que GitHub le da a un titulo: minusculas, sin signos, guiones por espacios."""
    titulo = re.sub(r"[^\w\- ]", "", titulo.strip().lower())
    return titulo.replace(" ", "-")


def anclas_de(texto):
    sin_bloques = re.sub(r"```.*?```", "", texto, flags=re.S)
    return {ancla(t) for t in re.findall(r"^#{1,6} +(.+)$", sin_bloques, re.M)}


def enlaces_validos(texto, base):
    """Destinos de enlaces e imagenes markdown: el archivo existe y la ancla tambien."""
    problemas, vistos = [], 0
    sin_bloques = re.sub(r"```.*?```", "", sin_comentarios(texto), flags=re.S)
    destinos = re.findall(r"\]\(([^)\s]+)\)", sin_bloques)
    destinos += re.findall(r'\bsrc="([^"]+)"', sin_bloques)  # imagenes en HTML
    for destino in destinos:
        if destino.startswith(("http://", "https://", "mailto:")):
            continue
        vistos += 1
        archivo, _, marca = destino.partition("#")
        ruta = (base / archivo) if archivo else None
        if ruta is not None and not ruta.exists() and not ignorada_por_git(str(ruta)):
            problemas.append(f"el enlace {destino} no lleva a ningun archivo")
            continue
        if marca:
            if ruta is None:
                anclas = anclas_de(texto)
            elif ruta.suffix == ".md":
                anclas = anclas_de(ruta.read_text(encoding="utf-8"))
            else:
                continue
            if marca not in anclas:
                problemas.append(f"el enlace {destino} apunta a una ancla que no existe")
    return problemas, vistos


def rutas_validas(texto, base=Path(".")):
    problemas, vistas = enlaces_validos(texto, base)
    vistas = {f"enlace {i}" for i in range(vistas)}
    texto = sin_comentarios(texto)
    for c in re.findall(r"`([^`\s]+)`", texto):
        if c.startswith(("/", "http")) or c in PERMITIDAS:
            continue
        # Una etiqueta de imagen (lucerna/api:0.3) o un patron no es una ruta.
        if re.search(r"[{}*<>=:]", c):
            continue
        if "/" in c or c.endswith(EXTENSIONES):
            vistas.add(c)
            if (
                not Path(c.rstrip("/")).exists()
                and not (base / c.rstrip("/")).exists()
                and not ignorada_por_git(c)
            ):
                problemas.append(f"no existe {c}")
    if not vistas:
        return False, "el README no cita ningun archivo del proyecto"
    if problemas:
        return False, "; ".join(sorted(set(problemas)))
    return True, f"{len(vistas)} rutas citadas, todas existen"


def puertos(texto):
    compose = Path("compose.yaml").read_text(encoding="utf-8")
    reales = set(re.findall(r'"(\d+):\d+"', compose))
    citados = set(re.findall(r"127\.0\.0\.1:(\d+)", texto))
    problemas = []
    for p in sorted(reales - citados):
        problemas.append(f"el puerto {p} de compose.yaml no esta")
    for p in sorted(citados - reales):
        problemas.append(f"el README usa {p} y compose.yaml no")
    if problemas:
        return False, "; ".join(problemas)
    return True, "puertos del README: " + ", ".join(sorted(reales))


def sin_secretos(texto):
    hallazgos = []
    for n, linea in enumerate(texto.splitlines(), start=1):
        if buscar_secretos.CLAVE_GOOGLE.search(linea):
            hallazgos.append(f"linea {n}: clave")
        if buscar_secretos.ASIGNACION.search(linea):
            hallazgos.append(f"linea {n}: valor de secreto")
    if hallazgos:
        return False, "; ".join(hallazgos)
    return True, "ninguna clave ni valor de secreto"


def version_de_python(texto):
    docker = Path("Dockerfile").read_text(encoding="utf-8")
    imagen = re.search(r"FROM python:(\d+\.\d+)", docker).group(1)
    citada = re.findall(r"Python[ -](\d+\.\d+)", texto)
    distintas = sorted({c for c in citada if c != imagen})
    if imagen not in citada or distintas:
        dice = ", ".join(sorted(set(citada))) or "ninguna"
        return False, f"la imagen usa {imagen}; el README dice {dice}"
    return True, f"el README y la imagen coinciden: Python {imagen}"


def pruebas_ejecutan(texto):
    if "python -m pytest -q" not in texto:
        return False, "el README no dice como ejecutar las pruebas"
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-x"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    ultima = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    if r.returncode != 0:
        return False, f"pytest termina con {r.returncode}: {ultima}"
    return True, "el comando de pruebas del README termina bien"


def historial_sano():
    """Las rutas y los comandos de docs/historial_gates.md tambien tienen que existir."""
    if not HISTORIAL.is_file():
        return True, "no hay historial que vigilar"
    texto = HISTORIAL.read_text(encoding="utf-8")
    ok_rutas, ev_rutas = rutas_validas(texto, HISTORIAL.parent)
    ok_cmds, ev_cmds = comandos_validos(texto)
    if not ok_rutas:
        return False, f"{HISTORIAL.name}: {ev_rutas}"
    if not ok_cmds:
        return False, f"{HISTORIAL.name}: {ev_cmds}"
    return True, f"{HISTORIAL.name}: {ev_rutas}; {ev_cmds}"


def main():
    texto = README.read_text(encoding="utf-8")
    comprobaciones = [
        ("README-1", "secciones", secciones_presentes(texto)),
        ("README-2", "variables", variables(texto)),
        ("README-3", "comandos", comandos_validos(texto)),
        ("README-4", "rutas", rutas_validas(texto)),
        ("README-5", "puertos", puertos(texto)),
        ("README-6", "secretos", sin_secretos(texto)),
        ("README-7", "version de Python", version_de_python(texto)),
        ("README-8", "pruebas", pruebas_ejecutan(texto)),
        ("README-9", "historial", historial_sano()),
    ]
    cumplidas = 0
    for id_, nombre, (ok, evidencia) in comprobaciones:
        cumplidas += ok
        marca = "PASA " if ok else "FALLA"
        print(textwrap.fill(f"{marca} {id_} {nombre} -> {evidencia}", 70, subsequent_indent="      "))
    total = len(comprobaciones)
    print(f"\n{cumplidas} de {total} comprobaciones cumplidas")
    return 0 if cumplidas == total else 1


if __name__ == "__main__":
    sys.exit(main())
