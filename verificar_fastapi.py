"""Chequeo de entorno U3.2: FastAPI + dependencias presentes.

Adapta el script de la lección: verifica presencia e importaciones, pero NO
exige los pins exactos de la lección (uvicorn/pydantic/httpx2 se mantienen
más nuevos para no romper el stack del M2). Decisión documentada en apuntes.
"""

from importlib.metadata import PackageNotFoundError, version

for paquete in ("fastapi", "uvicorn", "pydantic", "httpx2"):
    try:
        print(paquete, version(paquete))
    except PackageNotFoundError:
        raise SystemExit(
            f"Falta {paquete}. Ejecuta: pip install -r requirements.txt"
        )

from fastapi import FastAPI  # noqa: E402
from pydantic import BaseModel  # noqa: E402

print("Importaciones correctas")
