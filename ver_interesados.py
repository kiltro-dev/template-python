"""Muestra los contactos que dejó la gente en la demo.

Uso:
    python ver_interesados.py [ruta/a/demo.db]

Solo usa la biblioteca estándar y abre la base en modo de solo lectura, así
corre en el servidor sin entorno virtual. Sin argumento usa DEMO_DB o
datos/demo.db.
"""

import os
import sqlite3
import sys
from pathlib import Path

CAMPOS = ("fecha", "nombre", "email", "organizacion", "mensaje")


def limpio(texto):
    """En una línea y sin caracteres de control: lo escribió un desconocido."""
    return " ".join("".join(c if c.isprintable() else " " for c in texto).split())


def leer(ruta):
    with sqlite3.connect(f"{ruta.resolve().as_uri()}?mode=ro", uri=True) as base:
        return base.execute(
            f"SELECT {', '.join(CAMPOS)} FROM interesados ORDER BY id DESC"
        ).fetchall()


def tabla(filas):
    filas = [[limpio(v) for v in fila] for fila in filas]
    anchos = [max(len(v) for v in columna) for columna in zip(CAMPOS, *filas)]
    anchos[-1] = 0  # el mensaje va completo al final, sin rellenar
    return "\n".join(
        "  ".join(v.ljust(a) for v, a in zip(fila, anchos)).rstrip()
        for fila in [CAMPOS, *filas]
    )


def main(argumentos):
    ruta = Path(argumentos[0] if argumentos else os.environ.get("DEMO_DB") or "datos/demo.db")
    filas = leer(ruta) if ruta.is_file() else []
    if not filas:
        print(f"Aún no hay interesados ({ruta}).")
        return 0
    print(tabla(filas))
    print(f"\n{len(filas)} interesado{'s' if len(filas) != 1 else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
