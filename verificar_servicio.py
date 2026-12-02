"""Verifica el servicio contra DOC-1/DOC-2 y CA-01..CA-03 de la ficha.

Usa el cliente de pruebas de FastAPI (sin servidor). Exit 0 si todo pasa.
"""

from fastapi.testclient import TestClient

from datos_tema import FUENTE_OK, PREGUNTA_NEGATIVA, PREGUNTA_OK
from servicio.main import app

cliente = TestClient(app)
PREGUNTA = PREGUNTA_OK


def esquema():
    return cliente.get("/openapi.json").json()


def docs_navegables():
    r = cliente.get("/docs")
    if r.status_code != 200:
        return False, f"/docs responde {r.status_code}"
    return True, f"rutas documentadas: {sorted(esquema()['paths'])}"


def campos_documentados():
    esquemas = esquema()["components"]["schemas"]
    sin = [
        f"{nombre}.{campo}"
        for nombre in ("Consulta", "Respuesta", "Leccion")
        for campo, datos in esquemas[nombre]["properties"].items()
        if "description" not in datos
    ]
    if sin:
        return False, f"sin descripcion: {sin}"
    return True, "todos los campos tienen descripcion"


def ca_01():
    r = cliente.post("/consultas", json={"pregunta": PREGUNTA})
    ok = r.status_code == 200 and set(r.json()) == {
        "respuesta",
        "fuentes",
    }
    return ok, f"estado {r.status_code}, campos {sorted(r.json())}"


def ca_02():
    r = cliente.post("/consultas", json={"pregunta": PREGUNTA})
    datos = r.json()
    ok = (
        FUENTE_OK in datos["fuentes"]
        and "200 caracteres" in datos["respuesta"]
    )
    return ok, f"fuentes: {datos['fuentes']}"


def ca_03():
    r = cliente.post("/consultas", json={"pregunta": PREGUNTA_NEGATIVA})
    datos = r.json()
    ok = datos["fuentes"] == [] and datos["respuesta"].startswith(
        "No encuentro"
    )
    return ok, f"fuentes: {datos['fuentes']}"


def ca_10():
    r = cliente.get("/lecciones/chunking")
    datos = r.json()
    ok = (
        r.status_code == 200
        and datos["titulo"]
        and "chunk" in datos["contenido_md"].lower()
    )
    return ok, f"estado {r.status_code}, titulo: {datos['titulo']}"


COMPROBACIONES = [
    ("DOC-1", "documentacion en /docs", docs_navegables),
    ("DOC-2", "campos documentados", campos_documentados),
    ("CA-01", "respuesta con respuesta y fuentes", ca_01),
    ("CA-02", "fuente chunking.md y 200 caracteres", ca_02),
    ("CA-03", "sin informacion: no inventa", ca_03),
    ("CA-10", "leccion con titulo y markdown", ca_10),
]


def ejecutar(comprobaciones):
    cumplidas = 0
    for id_, descripcion, prueba in comprobaciones:
        try:
            ok, evidencia = prueba()
        except Exception as error:
            ok = False
            evidencia = f"error: {type(error).__name__}({error})"
        estado = "PASA " if ok else "FALLA"
        print(f"{estado} {id_} {descripcion} -> {evidencia}")
        cumplidas += 1 if ok else 0
    print(f"\n{cumplidas} de {len(comprobaciones)} comprobaciones cumplidas")
    return cumplidas == len(comprobaciones)


if __name__ == "__main__":
    raise SystemExit(0 if ejecutar(COMPROBACIONES) else 1)
