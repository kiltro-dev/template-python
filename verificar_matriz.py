"""Verifica la Matriz de Pruebas y su registro de ejecucion.

Uso:
    python verificar_matriz.py [--matriz matriz_pruebas]
Se ejecuta desde la raiz del repositorio.

Tres correcciones sobre el codigo de la leccion, verificadas cada una
con un caso que el original daba por bueno o no sabia informar:
- MAT-3 falla con un mensaje, en vez de caerse, si la ficha no trae la
  linea "Imprescindible: ...".
- MAT-4 compara tambien la cifra del registro con la ejecucion de hoy:
  un registro escrito con un defecto activo tenia la huella vigente y
  mostraba fallas que ya no existen.
- MAT-5 exige que cada limitacion en FALLA tenga su aviso en la seccion
  "## Limitaciones conocidas" del README, con el ID del escenario y el
  registro, como pide la leccion para declarar una limitacion.
"""

import re
import sys
import textwrap

from ejecutar_matriz import (
    CLASIFICACIONES,
    abrir_cliente,
    cargar,
    ejecutar,
    huella,
    registro_de,
    resumen,
    valor,
)

TIPOS = {"valido", "invalido", "borde"}
MINIMO = 4
CAMPOS = ("id", "tipo", "escenario", "peticion", "esperado", "cubre")
FICHA = "docs/ficha_diseno_funcional.md"
CODIGO = re.compile(r"\b(?:RF|RNF|CA)-\d{2}\b")
IMPRESCINDIBLE = re.compile(r"^Imprescindible: (.*)$", re.M)
HUELLA = re.compile(r"Huella de la matriz: ([0-9a-f]{12})")
CIFRA = re.compile(r"Escenarios: (\d+) de (\d+) cumplidos")
MIN_DECISION = 20
README = "README.md"
LIMITACIONES = re.compile(
    r"^## Limitaciones conocidas\n(.*?)(?=^## |\Z)", re.M | re.S
)


def estructura(matriz):
    problemas, vistos = [], set()
    for e in matriz:
        falta = [c for c in CAMPOS if c not in e]
        if falta:
            problemas.append(f"{e.get('id', '?')}: faltan {falta}")
            continue
        if e["id"] in vistos:
            problemas.append(f"{e['id']}: id repetido")
        vistos.add(e["id"])
        if e["tipo"] not in TIPOS:
            problemas.append(f"{e['id']}: tipo {e['tipo']!r}")
    if len(matriz) < MINIMO:
        problemas.append(f"hay {len(matriz)}, se piden {MINIMO}")
    tipos = {e["tipo"] for e in matriz if "tipo" in e}
    if not TIPOS <= tipos:
        problemas.append(f"faltan tipos {sorted(TIPOS - tipos)}")
    if problemas:
        return False, "; ".join(problemas)
    return True, f"{len(matriz)} escenarios, los tres tipos"


def esperado_verificable(matriz):
    malos = []
    for e in matriz:
        x = e["esperado"]
        if "estado" not in x:
            malos.append(f"{e['id']}: sin estado")
        elif not (x.get("contiene") or "fuentes" in x):
            malos.append(f"{e['id']}: solo comprueba el estado")
    if malos:
        return False, "; ".join(malos)
    return True, "estado y contenido en cada esperado"


def trazabilidad(matriz):
    try:
        ficha = open(FICHA, encoding="utf-8").read()
    except OSError:
        return False, f"no existe {FICHA}"
    codigos = set(CODIGO.findall(ficha))
    usados, malos = set(), []
    for e in matriz:
        if not e["cubre"]:
            malos.append(f"{e['id']}: no cubre nada")
        for c in e["cubre"]:
            usados.add(c)
            if c not in codigos:
                malos.append(f"{e['id']}: {c} no esta en la ficha")
    linea = IMPRESCINDIBLE.search(ficha)
    if not linea:
        return False, f"{FICHA} no trae la linea 'Imprescindible: ...'"
    exigidos = set(CODIGO.findall(linea[1]))
    sin = sorted(exigidos - usados)
    if sin:
        malos.append(f"imprescindibles sin escenario: {sin}")
    if malos:
        return False, "; ".join(malos)
    return True, f"{len(usados)} requisitos, con los imprescindibles"


def registro_vigente(matriz, ruta, resultados):
    try:
        texto = ruta.read_text(encoding="utf-8")
    except OSError:
        return False, f"no existe {ruta}"
    m = HUELLA.search(texto)
    if not m:
        return False, "el registro no trae huella"
    if m.group(1) != huella(matriz):
        return False, (
            f"huella {m.group(1)}, la matriz es {huella(matriz)}"
        )
    cifra = CIFRA.search(texto)
    hoy = "{} de {}".format(*resumen(resultados))
    if not cifra or f"{cifra[1]} de {cifra[2]}" != hoy:
        dice = f"{cifra[1]} de {cifra[2]}" if cifra else "sin cifra"
        return False, f"el registro dice {dice}, la ejecucion da {hoy}"
    return True, f"registro de la matriz {m.group(1)}"


def avisos_del_readme(registro):
    """Avisos de "## Limitaciones conocidas" que nombran el registro."""
    try:
        texto = open(README, encoding="utf-8").read()
    except OSError:
        return []
    seccion = LIMITACIONES.search(texto)
    if not seccion:
        return []
    avisos = re.split(r"^- ", seccion[1], flags=re.M)
    return [a for a in avisos if registro.as_posix() in a]


def clasificadas(resultados, avisos):
    malos = []
    for r in resultados:
        if r["resultado"] == "PASA":
            continue
        h = r["hallazgo"]
        if not h or h["clasificacion"] not in CLASIFICACIONES:
            malos.append(f"{r['id']}: falla sin clasificar")
        elif h["clasificacion"] != "limitacion":
            malos.append(f"{r['id']}: {h['clasificacion']} abierta")
        elif len(h["decision"]) < MIN_DECISION:
            malos.append(f"{r['id']}: decision demasiado corta")
        elif not any(re.search(rf"\b{r['id']}\b", a) for a in avisos):
            malos.append(f"{r['id']}: limitacion sin aviso en {README}")
    if malos:
        return False, "; ".join(malos)
    n = sum(r["resultado"] == "FALLA" for r in resultados)
    if n == 0:
        return True, "ninguna falla"
    return True, f"{n} limitacion(es) declarada(s)"


def sin_errores_5xx(resultados):
    malos = [r["id"] for r in resultados if r["estado"] >= 500]
    if malos:
        return False, f"respuestas 5xx en {malos}"
    return True, "ningun escenario provoca un 5xx"


def main(argumentos):
    nombre = valor(argumentos, "--matriz", "matriz_pruebas")
    matriz = cargar(nombre)
    resultados = ejecutar(abrir_cliente(), matriz)
    comprobaciones = [
        ("MAT-1", "estructura", estructura(matriz)),
        ("MAT-2", "esperado claro", esperado_verificable(matriz)),
        ("MAT-3", "trazabilidad", trazabilidad(matriz)),
        (
            "MAT-4",
            "registro vigente",
            registro_vigente(matriz, registro_de(nombre), resultados),
        ),
        (
            "MAT-5",
            "fallas clasificadas",
            clasificadas(resultados, avisos_del_readme(registro_de(nombre))),
        ),
        ("MAT-6", "sin errores 5xx", sin_errores_5xx(resultados)),
    ]
    cumplidas = 0
    for id_, nombre_, (ok, evidencia) in comprobaciones:
        cumplidas += ok
        marca = "PASA " if ok else "FALLA"
        linea = f"{marca} {id_} {nombre_} -> {evidencia}"
        print(textwrap.fill(linea, 70, subsequent_indent="      "))
    total = len(comprobaciones)
    print(f"\n{cumplidas} de {total} comprobaciones cumplidas")
    return 0 if cumplidas == total else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
