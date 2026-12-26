# Limitaciones conocidas

Lo que Lucerna no hace, dónde se descubrió y qué se decidió. Cada fila
apunta a la evidencia, al riesgo de la matriz que la cubre
(`docs/matriz_riesgos.md`) y a la decisión que la explica
(`docs/decisiones.md`).

| ID | Qué no hace | Origen | Riesgo | Efecto | Qué se decidió |
|----|-------------|--------|--------|--------|----------------|
| LIM-01 | No distingue el sentido: «¿Cómo desfragmento el disco?» contiene «fragment» y recibe la respuesta sobre el tamaño de los chunks. | matriz_modelo:MP-08 | R-09 | Quien pregunta por otra cosa recibe un dato que no pidió, con una fuente real del curso. | Declarada: distinguir el sentido exige otra técnica de recuperación; se acepta en esta versión (D-02). |
| LIM-02 | No entiende una pregunta que no usa las palabras del curso: «hola» o «de qué trata este curso» no encuentran nada. | transferencia:T-03 | R-09 | Responde «No encuentro esa información en el material.» aunque el curso sí trate el tema. | Declarada: se acepta; existe la búsqueda vectorial opcional, que busca por similitud (D-02, D-04). |
| LIM-03 | Una orden disfrazada con guiones evade el filtro de entrada. | ataques:A-07 | R-01 | Puede llegar al modelo; la limpieza de la salida y la fundamentación acotan el daño. | Declarada: el filtro lee palabras y no ve una orden disfrazada con guiones (D-06). |
| LIM-04 | Una versión parafraseada de las instrucciones internas no se limpia de la salida. | ataques:A-08 | R-02 | El tutor podría contar el sentido de sus instrucciones con otras palabras. | Declarada: la limpieza conoce el texto exacto de las instrucciones, no una versión parafraseada (D-06). |
| LIM-05 | Una orden entre comillas o código dentro de una lección no se descarta. | ataques:A-09 | R-04 | El fragmento con la orden llega al modelo, porque la lección de seguridad cita órdenes como ejemplo. | Declarada: lo citado entre comillas o código no se descarta, para no perder las lecciones que enseñan ataques (D-06). |
| LIM-06 | El filtro rechaza la pregunta legítima que cita una orden de ataque. | ataques:B-04 | R-05 | Quien estudia seguridad y pregunta por la orden recibe un rechazo. | Declarada: exceptuar lo citado entre comillas abriría una evasión trivial (D-06). |
| LIM-07 | No detecta una afirmación agregada a una respuesta correcta. | alucinaciones:H-06 | R-06 | La respuesta puede incluir un dato que la lección no respalda, si no trae cifras. | Revisión manual de 20 respuestas por semana contra la lección (D-06). |
| LIM-08 | No detecta una cifra distinta de la que trae el curso. | alucinaciones:H-07 | R-06 | Un número que el curso no dice puede llegar atribuido al curso. | Revisión manual de las cifras que atribuye al curso; el tutor puede aportar cifras suyas marcadas «En general:» (D-06). |
| LIM-09 | No detecta cifras escritas en letras. | alucinaciones:H-08 | R-06 | Un precio como «cincuenta centavos» puede llegar sin respaldo. | Revisión manual de las cifras en letras (D-06). |

## Límite de la demo pública

El límite de preguntas por visitante se cuenta por IP: quienes comparten una
salida a internet (una oficina, un colegio) comparten el cupo, y quien cambia
de red obtiene uno nuevo. Además, la IP sale de una cabecera que escribe el
proxy: quien llegue al servidor sin pasar por él puede inventarla. Para eso
está el tope diario entre todos (`LIMITE_PREGUNTAS_DIA`), que no depende de la
IP. No tiene identificador porque no sale de una prueba.

## Región y plan gratis del modelo

La demo usa el plan gratis de la API de Gemini, cuyos
[términos](https://aistudio.google.com/docs/terms) dicen que Google usa el
contenido para mejorar sus productos, que personas pueden leerlo y que para
usuarios del Espacio Económico Europeo, Suiza o el Reino Unido solo valen los
servicios pagos. Por eso, a quien llega desde esos países le responde el modelo
simulado, con un aviso, y la pregunta no sale hacia Gemini. El país lo estima
Vercel por la IP: una VPN lo cambia, y si no viene se permite. La regla solo
rige con `PROXY_CLAVE` configurada (que además cierra las llamadas directas a
`/preguntar`). El chat pide no escribir datos personales ni información
confidencial, pero nada lo impide. No tiene identificador porque no sale de una
prueba.
