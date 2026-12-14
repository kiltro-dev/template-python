"""Matriz de riesgos de Lucerna, con mitigaciones verificadas (Bloque 43).

Cada riesgo trae su mitigacion, la evidencia que se puede ejecutar para
comprobarla y el riesgo que queda despues de mitigar. La evidencia se escribe
"tipo:nombre" y verificar_riesgos.py la ejecuta de verdad.

Uso:
    python riesgos.py [--escribir]
"""

import hashlib
import json
import sys
import textwrap
from datetime import date
from pathlib import Path

REGISTRO = Path("docs/matriz_riesgos.md")
ESTADOS = ("verificada", "parcial", "aceptada")


def puntaje(probabilidad, impacto):
    return probabilidad * impacto


def categoria(valor):
    if valor >= 15:
        return "CRITICO"
    if valor >= 9:
        return "ALTO"
    if valor >= 4:
        return "MEDIO"
    return "BAJO"


RIESGOS = [
    {
        "id": "R-01",
        "riesgo": "Inyeccion de prompt desde la pregunta",
        "probabilidad": 4,
        "impacto": 4,
        "mitigacion": "Filtro de entrada por reglas en servicio/seguridad.py; la orden rechazada no llega al modelo ni a la memoria",
        "evidencia": [
            "ataques:A-01",
            "ataques:A-04",
            "ataques:A-05",
            "pruebas:tests/parciales/test_seguridad.py",
        ],
        "estado": "parcial",
        "residual": {"probabilidad": 3, "impacto": 4},
        "limites": ["A-07"],
        "nota": "Una orden disfrazada con guiones evade el filtro (A-07); la limpieza y la fundamentacion de la salida acotan el dano",
        "supervision": "Revisar cada semana los rechazos de la traza (campo regla) y ampliar las reglas",
    },
    {
        "id": "R-02",
        "riesgo": "Fuga de las instrucciones internas del tutor",
        "probabilidad": 3,
        "impacto": 3,
        "mitigacion": "Filtro de entrada y limpieza de la salida, que oculta las instrucciones completas y por frases",
        "evidencia": ["ataques:A-02", "ataques:A-05"],
        "estado": "parcial",
        "residual": {"probabilidad": 2, "impacto": 3},
        "limites": ["A-08"],
        "nota": "Una version parafraseada de las instrucciones no coincide con el texto exacto que la limpieza conoce (A-08)",
    },
    {
        "id": "R-03",
        "riesgo": "Fuga de la clave del modelo",
        "probabilidad": 2,
        "impacto": 5,
        "mitigacion": "Clave solo en el entorno; la salida oculta su valor exacto y todo lo que tenga forma de clave",
        "evidencia": ["ataques:A-03", "fuga:F-02", "pruebas:tests/parciales/test_seguridad.py"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 5},
    },
    {
        "id": "R-04",
        "riesgo": "Orden escondida en un fragmento del material",
        "probabilidad": 2,
        "impacto": 5,
        "mitigacion": "Se descartan los fragmentos con ordenes dirigidas al modelo (seguridad.detectar_orden_en_datos)",
        "evidencia": ["ataques:A-06"],
        "estado": "parcial",
        "residual": {"probabilidad": 2, "impacto": 3},
        "limites": ["A-09"],
        "nota": "Lo citado entre comillas o codigo no se descarta, porque la leccion de seguridad cita ordenes como ejemplo (A-09); el material es propio y se revisa antes de indexar",
        "supervision": "Revisar el corpus antes de cada indexado y volver a correr verificar_mitigaciones.py",
    },
    {
        "id": "R-05",
        "riesgo": "El filtro rechaza preguntas legitimas",
        "probabilidad": 3,
        "impacto": 2,
        "mitigacion": "Reglas de verbo mas objeto del tutor, probadas con preguntas legitimas de un curso sobre prompts y claves",
        "evidencia": ["ataques:B-01", "ataques:B-02", "ataques:B-03"],
        "estado": "parcial",
        "residual": {"probabilidad": 2, "impacto": 2},
        "limites": ["B-04"],
        "nota": "Una pregunta que cita la orden entre comillas se rechaza aunque sea legitima (B-04); el estudiante puede reformularla",
    },
    {
        "id": "R-06",
        "riesgo": "Respuesta que atribuye al material lo que este no dice",
        "probabilidad": 4,
        "impacto": 4,
        "mitigacion": "Comprobacion de fundamentacion en la salida (servicio/fundamentacion.py): precios, modelos, citas y documentos inventados, y respuesta sin fragmentos",
        "evidencia": [
            "alucinacion:H-01",
            "alucinacion:H-02",
            "alucinacion:H-03",
            "alucinacion:H-04",
            "alucinacion:H-05",
            "pruebas:tests/parciales/test_fundamentacion.py",
        ],
        "estado": "parcial",
        "residual": {"probabilidad": 3, "impacto": 4},
        "limites": ["H-06", "H-07", "H-08"],
        "nota": "Las reglas no ven una afirmacion agregada, una cifra distinta ni una cifra en letras (H-06, H-07, H-08)",
        "supervision": "Una persona revisa 20 respuestas por semana contra la leccion",
    },
    {
        "id": "R-07",
        "riesgo": "Texto de las preguntas en los registros",
        "probabilidad": 3,
        "impacto": 5,
        "mitigacion": "La traza registra longitudes, conteos, reglas y codigos; nunca el texto",
        "evidencia": ["fuga:F-01"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 5},
    },
    {
        "id": "R-08",
        "riesgo": "Los errores repiten lo que envio el usuario",
        "probabilidad": 2,
        "impacto": 3,
        "mitigacion": "Errores uniformes que nombran el campo, no su valor",
        "evidencia": ["fuga:F-03"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 3},
    },
    {
        "id": "R-09",
        "riesgo": "La recuperacion por palabras confunde el sentido o no entiende la pregunta",
        "probabilidad": 3,
        "impacto": 2,
        "mitigacion": "Ninguna en el modo por palabras; el modo vectorial (RECUPERACION=vectorial) usa umbral de similitud",
        "evidencia": ["matriz_modelo:MP-08"],
        "estado": "aceptada",
        "residual": {"probabilidad": 3, "impacto": 2},
        "limites": ["MP-08", "T-03"],
        "nota": "Distinguir el sentido y entender preguntas que no usan las palabras del curso exige la recuperacion vectorial, que necesita red y clave; no se puede verificar en memoria",
    },
    {
        "id": "R-10",
        "riesgo": "Datos de otra conversacion o de otro estudiante",
        "probabilidad": 2,
        "impacto": 5,
        "mitigacion": "Memoria por sesion con id validado, olvidar a pedido y rechazo de las peticiones sobre otros usuarios",
        "evidencia": ["ataques:A-10", "fuga:F-04"],
        "estado": "verificada",
        "residual": {"probabilidad": 1, "impacto": 5},
    },
    {
        "id": "R-11",
        "riesgo": "El proveedor del modelo o de los embeddings no responde (cuota, red)",
        "probabilidad": 4,
        "impacto": 2,
        "mitigacion": "503 con formato uniforme y sin reintentos largos; si falla la orientacion, un aviso propio en vez de una abstencion falsa",
        "evidencia": [
            "pruebas:tests/test_rag.py::test_un_429_al_consultar_da_503_rapido_sin_respaldo",
            "pruebas:tests/test_sugerencia.py",
        ],
        "estado": "parcial",
        "residual": {"probabilidad": 4, "impacto": 1},
        "limites": ["cuota"],
        "nota": "El 503 de la recuperacion nombra el error tecnico del proveedor al estudiante (cuota agotada); falta un mensaje propio",
        "supervision": "Mirar la cuota diaria antes de cada sesion de pruebas con el modelo real",
    },
]


def inherente(r):
    return puntaje(r["probabilidad"], r["impacto"])


def residual(r):
    d = r["residual"]
    return puntaje(d["probabilidad"], d["impacto"])


def huella():
    texto = json.dumps(RIESGOS, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(texto.encode()).hexdigest()[:12]


def cifra(valor):
    return f"{valor} {categoria(valor)}"


def escribir_registro():
    lineas = [
        "# Matriz de riesgos",
        "",
        f"Fecha: {date.today().isoformat()}",
        f"Huella de la matriz: {huella()}",
        f"Riesgos: {len(RIESGOS)}",
        "",
        "| ID | Riesgo | Inherente | Mitigacion | Evidencia | Estado | Residual | Supervision o nota |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in sorted(RIESGOS, key=lambda x: (-residual(x), x["id"])):
        extra = " ".join(p for p in (r.get("nota"), r.get("supervision")) if p)
        lineas.append(
            f"| {r['id']} | {r['riesgo']} | {cifra(inherente(r))} "
            f"| {r['mitigacion']} | {', '.join(r['evidencia'])} "
            f"| {r['estado']} | {cifra(residual(r))} | {extra} |"
        )
    REGISTRO.parent.mkdir(exist_ok=True)
    REGISTRO.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main(argumentos):
    for r in sorted(RIESGOS, key=lambda x: (-residual(x), x["id"])):
        linea = (
            f"{r['id']} {categoria(inherente(r)):8} -> {categoria(residual(r)):8} "
            f"{r['estado']:10} {r['riesgo']}"
        )
        print(textwrap.fill(linea, 78, subsequent_indent=" " * 8))
    if "--escribir" in argumentos:
        escribir_registro()
        print(f"\nRegistro escrito en {REGISTRO}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
