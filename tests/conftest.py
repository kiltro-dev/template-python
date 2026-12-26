"""Las pruebas no dependen del .env de quien las corre.

Algunos módulos de src/ llaman a load_dotenv() al importarse, y eso mete en el
proceso las variables del .env (por ejemplo MODELO=real). Cada prueba parte del
modo sin red; la que necesite otro lo fija ella misma con monkeypatch.
"""

import pytest

from servicio import claves


@pytest.fixture(autouse=True)
def _modo_sin_red(monkeypatch, tmp_path):
    monkeypatch.setenv("MODELO", "simulado")
    monkeypatch.setenv("RECUPERACION", "palabras")
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    # La demo pública parte apagada y nunca escribe en datos/ del repo.
    for nombre in ("LIMITE_PREGUNTAS_IP", "LIMITE_PREGUNTAS_DIA", "SAL_VISITANTES",
                   "INTERESADOS_CLAVE", "CABECERA_IP", "PROXY_CLAVE"):
        monkeypatch.delenv(nombre, raising=False)
    monkeypatch.setenv("DEMO_DB", str(tmp_path / "demo.db"))
    claves.olvidar()  # el enfriamiento de una prueba no pasa a la siguiente
