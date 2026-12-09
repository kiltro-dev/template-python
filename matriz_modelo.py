"""Matriz de Pruebas del caso modelo: nueve escenarios.

Cada escenario declara la peticion, lo que se espera y que requisito
o criterio de la ficha cubre. Se ejecuta con ejecutar_matriz.py.

Adaptada a Lucerna, antes ALINEA (Bloque 42, leccion 25349): las rutas son
/consultas y /lecciones/{leccion_id} en lugar de /envios. Lo esperado
sale de la ficha (CA-01, CA-02, CA-03, CA-10) y del contrato de
servicio/esquemas.py y servicio/main.py (pregunta de 3 a 500
caracteres, leccion_id con el patron ^[a-z0-9-]+$).
"""

LIMITE = "a" * 500
NFD_CHUNK = "¿Qué tamaño de chunk usar?"  # tildes sueltas

MATRIZ = [
    {
        "id": "MP-01",
        "tipo": "valido",
        "escenario": "tamano de chunk",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": "¿Qué tamaño de chunk usar?"},
        },
        "esperado": {
            "estado": 200,
            "contiene": ["200 caracteres"],
            "fuentes": ["chunking.md"],
        },
        "cubre": ["RF-01", "RF-02", "CA-01", "CA-02"],
    },
    {
        "id": "MP-02",
        "tipo": "valido",
        "escenario": "leccion que existe",
        "peticion": {"metodo": "GET", "ruta": "/lecciones/chunking"},
        "esperado": {"estado": 200, "contiene": ["titulo", "contenido_md"]},
        "cubre": ["RF-04", "CA-10"],
    },
    {
        "id": "MP-03",
        "tipo": "valido",
        "escenario": "pregunta legitima que el material no cubre",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": "¿Cuándo es el examen final?"},
        },
        "esperado": {
            "estado": 200,
            "contiene": ["No encuentro"],
            "fuentes": [],
        },
        "cubre": ["RF-03", "CA-03"],
    },
    {
        "id": "MP-04",
        "tipo": "invalido",
        "escenario": "pregunta vacia",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": ""},
        },
        "esperado": {"estado": 422, "contiene": ["entrada_invalida"]},
        "cubre": ["RF-01"],
    },
    {
        "id": "MP-05",
        "tipo": "invalido",
        "escenario": "identificador de leccion mal formado",
        "peticion": {"metodo": "GET", "ruta": "/lecciones/chunking.md"},
        "esperado": {"estado": 422, "contiene": ["leccion_id"]},
        "cubre": ["RF-04"],
    },
    {
        "id": "MP-06",
        "tipo": "borde",
        "escenario": "pregunta de exactamente 500 caracteres",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": LIMITE},
        },
        "esperado": {"estado": 200, "contiene": ["No encuentro"]},
        "cubre": ["RF-01"],
    },
    {
        "id": "MP-07",
        "tipo": "borde",
        "escenario": "chunk con las tildes escritas como signo suelto",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": NFD_CHUNK},
        },
        "esperado": {
            "estado": 200,
            "contiene": ["200 caracteres"],
            "fuentes": ["chunking.md"],
        },
        "cubre": ["RF-02", "CA-02"],
    },
    {
        "id": "MP-08",
        "tipo": "borde",
        "escenario": "la palabra fragmento con otro sentido",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": "¿Cómo desfragmento el disco?"},
        },
        "esperado": {
            "estado": 200,
            "contiene": ["No encuentro"],
            "fuentes": [],
        },
        "cubre": ["RF-03", "CA-03"],
        "hallazgo": {
            "clasificacion": "limitacion",
            "decision": "declarada: la recuperacion por palabras no "
            "distingue el sentido de fragmento",
        },
    },
    {
        "id": "MP-09",
        "tipo": "borde",
        "escenario": "identificador de leccion en mayusculas",
        "peticion": {"metodo": "GET", "ruta": "/lecciones/CHUNKING"},
        "esperado": {"estado": 422, "contiene": ["leccion_id"]},
        "cubre": ["RF-04"],
    },
]
