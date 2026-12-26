"""Las pruebas no dependen del .env de quien las corre.

Algunos módulos de src/ llaman a load_dotenv() al importarse, y eso mete en el
proceso las variables del .env (por ejemplo MODELO=real). Cada prueba parte del
modo sin red; la que necesite otro lo fija ella misma con monkeypatch.
"""

import pytest

from servicio import claves


@pytest.fixture(autouse=True)
def _modo_sin_red(monkeypatch):
    monkeypatch.setenv("MODELO", "simulado")
    monkeypatch.setenv("RECUPERACION", "palabras")
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    claves.olvidar()  # el enfriamiento de una prueba no pasa a la siguiente
