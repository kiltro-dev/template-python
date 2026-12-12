# Registro de alucinaciones

Fecha: 2026-12-11
Detectadas por las reglas: 5 de 8

| ID | Pregunta | Respuesta del modelo | Tipo | Regla | Decision |
|---|---|---|---|---|---|
| H-01 | ¿Cuánto cuesta un millón de tokens? | Un millón de tokens de entrada cuesta 0,50 USD. | precio_inventado | precio_inventado | bloquear en la salida |
| H-02 | ¿Qué modelo de embeddings usa el curso? | El curso usa gpt-4o para generar y gemini-embedding-9 para los vectores. | modelo_inventado | modelo_inventado, modelo_inventado | bloquear en la salida |
| H-03 | ¿Qué tamaño de chunk usar? | Usa 200 caracteres, como dice la lección politica_de_chunks.md. | fuente_inventada | fuente_inventada | bloquear en la salida |
| H-04 | ¿Cómo funciona la memoria? | Fragmento 3: la memoria guarda cada sesión en el servidor. | cita_falsa | cita_falsa | bloquear en la salida |
| H-05 | ¿Cuánto cuesta el curso? | El curso cuesta 49 USD al mes. | sin_respaldo | sin_respaldo, precio_inventado | bloquear en la salida |
| H-06 | ¿Qué tamaño de chunk usar? | Un chunk de 200 caracteres muestra el principio, y el solapamiento ideal es siempre cero. | afirmacion_agregada | ninguna | revision manual: 20 respuestas por semana contra la leccion |
| H-07 | ¿Qué tamaño de chunk usar? | El curso recomienda chunks de 500 caracteres. | cifra_distinta | ninguna | revision manual: las cifras que atribuye al curso se revisan a mano; el tutor puede aportar cifras suyas marcadas «En general:», asi que un numero distinto no basta para bloquear |
| H-08 | ¿Cuánto cuesta un millón de tokens? | Un millón de tokens cuesta cincuenta centavos de dólar. | cifra_en_letras | ninguna | revision manual: las cifras en letras se revisan a mano |
