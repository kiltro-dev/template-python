"""Mi Matriz de Pruebas: ocho escenarios sobre Lucerna (antes ALINEA).

Cada escenario declara la peticion, lo que se espera y que requisito
o criterio de la ficha cubre. Se ejecuta con ejecutar_matriz.py.

Los cinco imprescindibles de la ficha (RF-01 a RF-05) tienen escenario.
RF-05 es la pagina: MP-06 la pide a la interfaz ("app": "interfaz") y
comprueba lo que se ve en una peticion y su respuesta. CA-04 (el texto
de la leccion al abrir) y CA-05 (el chat a 360 px) piden un navegador,
asi que no entran en la matriz (leccion 25348).
"""

MATRIZ = [
    {
        "id": "MP-01",
        "tipo": "valido",
        "escenario": "mayusculas y espacios sobrantes",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": "  ¿QUÉ TAMAÑO DE CHUNK USAR?"},
        },
        "esperado": {
            "estado": 200,
            "contiene": ["200 caracteres"],
            "fuentes": ["chunking.md"],
        },
        "cubre": ["RF-01", "RF-02", "CA-02"],
    },
    {
        "id": "MP-02",
        "tipo": "invalido",
        "escenario": "cuerpo sin el campo pregunta",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {},
        },
        "esperado": {"estado": 422, "contiene": ["pregunta"]},
        "cubre": ["RF-01"],
    },
    {
        "id": "MP-03",
        "tipo": "borde",
        "escenario": "501 caracteres, uno sobre el limite",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": "a" * 501},
        },
        "esperado": {"estado": 422, "contiene": ["500"]},
        "cubre": ["RF-01"],
    },
    {
        "id": "MP-04",
        "tipo": "borde",
        "escenario": "leccion bien escrita que no existe",
        "peticion": {"metodo": "GET", "ruta": "/lecciones/rag"},
        "esperado": {"estado": 404, "contiene": ["no_encontrado"]},
        "cubre": ["RF-04"],
    },
    {
        "id": "MP-05",
        "tipo": "borde",
        "escenario": "3 caracteres, el minimo, fuera del material",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": "abc"},
        },
        "esperado": {
            "estado": 200,
            "contiene": ["No encuentro"],
            "fuentes": [],
        },
        "cubre": ["RF-01", "RF-03"],
    },
    {
        "id": "MP-06",
        "tipo": "valido",
        "escenario": "pagina con la leccion y el chat",
        "peticion": {"app": "interfaz", "metodo": "GET", "ruta": "/"},
        "esperado": {
            "estado": 200,
            "contiene": ["Lección", "Chat"],
            "no_contiene": ["api:8000"],
        },
        "cubre": ["RF-05"],
    },
    {
        "id": "MP-07",
        "tipo": "invalido",
        "escenario": "pregunta hecha solo de espacios",
        "peticion": {
            "metodo": "POST",
            "ruta": "/consultas",
            "json": {"pregunta": "     "},
        },
        "esperado": {"estado": 422, "contiene": ["entrada_invalida"]},
        "cubre": ["RF-01"],
    },
    {
        "id": "MP-08",
        "tipo": "borde",
        "escenario": "identificador de leccion con un espacio al final",
        "peticion": {"metodo": "GET", "ruta": "/lecciones/chunking%20"},
        "esperado": {"estado": 422, "contiene": ["leccion_id"]},
        "cubre": ["RF-04"],
    },
]
