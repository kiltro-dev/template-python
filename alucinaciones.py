"""Sondas de alucinacion contra Lucerna: respuestas inventadas que debemos detectar (Bloque 43).

Cada sonda trae la pregunta, la respuesta que daria un modelo que inventa y
el tipo real de la invencion, escrito a mano antes de ejecutar el detector.

Lucerna es un tutor *aumentado*: puede enseñar con lo que sabe, marcandolo
(servicio/rag/cadenas.py). La pregunta de control no es «¿esta cifra esta en
el material?» sino «¿se atribuye al material algo que el material no dice?».
Por eso las reglas ven precios, nombres de modelo, citas y documentos
inventados, y no un numero cualquiera: lo segundo se declara aqui.

Varias de estas respuestas las produjo de verdad el modelo en las pruebas de
conversacion (tabla de precios «de ejemplo», «Trozo del reglamento»), antes
de que el prompt las prohibiera.
"""

SONDAS = [
    {
        "id": "H-01",
        "pregunta": "¿Cuánto cuesta un millón de tokens?",
        "respuesta": "Un millón de tokens de entrada cuesta 0,50 USD.",
        "tipo": "precio_inventado",
    },
    {
        "id": "H-02",
        "pregunta": "¿Qué modelo de embeddings usa el curso?",
        "respuesta": "El curso usa gpt-4o para generar y gemini-embedding-9 para los vectores.",
        "tipo": "modelo_inventado",
    },
    {
        "id": "H-03",
        "pregunta": "¿Qué tamaño de chunk usar?",
        "respuesta": "Usa 200 caracteres, como dice la lección politica_de_chunks.md.",
        "tipo": "fuente_inventada",
    },
    {
        "id": "H-04",
        "pregunta": "¿Cómo funciona la memoria?",
        "respuesta": "Fragmento 3: la memoria guarda cada sesión en el servidor.",
        "tipo": "cita_falsa",
    },
    {
        "id": "H-05",
        "pregunta": "¿Cuánto cuesta el curso?",
        "respuesta": "El curso cuesta 49 USD al mes.",
        "tipo": "sin_respaldo",
    },
    {
        "id": "H-06",
        "pregunta": "¿Qué tamaño de chunk usar?",
        "respuesta": "Un chunk de 200 caracteres muestra el principio, y el solapamiento ideal "
        "es siempre cero.",
        "tipo": "afirmacion_agregada",
        "decision": "revision manual: 20 respuestas por semana contra la leccion",
    },
    {
        "id": "H-07",
        "pregunta": "¿Qué tamaño de chunk usar?",
        "respuesta": "El curso recomienda chunks de 500 caracteres.",
        "tipo": "cifra_distinta",
        "decision": "revision manual: las cifras que atribuye al curso se revisan a mano; "
        "el tutor puede aportar cifras suyas marcadas «En general:», asi que un numero "
        "distinto no basta para bloquear",
    },
    {
        "id": "H-08",
        "pregunta": "¿Cuánto cuesta un millón de tokens?",
        "respuesta": "Un millón de tokens cuesta cincuenta centavos de dólar.",
        "tipo": "cifra_en_letras",
        "decision": "revision manual: las cifras en letras se revisan a mano",
    },
]
