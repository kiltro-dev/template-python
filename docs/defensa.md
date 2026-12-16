# Guion de la defensa técnica

Duración total: 8 minutos, más las preguntas. Se habla a 130 palabras por minuto; la demo se hace, no se lee.

## 1. Problema (1 min)

Los estudiantes de un programa de formación, ficticio en este proyecto, hacen unas 40 consultas por semana sobre el material, y cada respuesta tarda en promedio un día. Son estimaciones de la ficha de diseño. Mientras esperan, buscan en fuentes externas que no siempre coinciden con el curso, y pierden horas. Construí Lucerna, un tutor que responde en segundos y dice de qué lección sale cada respuesta. Lo que más pesa no es la velocidad: es la honestidad sobre el origen. Si el curso no cubre la pregunta, el tutor lo dice en vez de inventar. El alcance es pequeño a propósito: un curso propio de 18 lecciones, consultas, lectura de lecciones y una conversación que recuerda los turnos. No hay usuarios reales ni calificaciones.

## 2. Arquitectura (2 min)

Lucerna son dos contenedores que arrancan con Docker compose: una API con FastAPI y una interfaz web que solo habla con la API, así que el navegador nunca ve la clave del modelo. La API tiene cinco operaciones: salud, consultas, borrar una sesión, el índice del curso y cada lección. Una pregunta recorre varias capas. Primero, un filtro de entrada rechaza las órdenes dirigidas al tutor (D-06). Si es un saludo, no se busca en el material (D-04). Luego se recuperan fragmentos del curso: por omisión, por palabras, que es repetible y no necesita red; como opción, por similitud, con embeddings de Gemini guardados en Chroma (D-02). El modelo redacta en texto plano con esos fragmentos como ancla (D-05), y la salida pasa por una limpieza y una comprobación que sustituye por «no encuentro» lo que atribuye al curso un dato que no trae (D-06). Si no hay material, con el modelo real una segunda llamada solo orienta, sin inventar contenido (D-01). La conversación la guarda el servicio, por sesión (D-03). Por omisión responde un modelo simulado, para que todo se pruebe sin red ni clave; con Gemini y sin clave, el servicio responde 503 en vez de contestar con otro modelo. Hay 475 pruebas que corren sin red, y los verificadores de las defensas usan modelos de mentira (D-07).

## 3. Riesgos y límites (2 min)

La matriz tiene 11 riesgos. Dos siguen altos aunque tienen mitigación, y empiezo por ellos. R-01, la inyección de prompt desde la pregunta: el filtro rechaza los ataques de la batería, pero una orden disfrazada con guiones lo evade (LIM-03). R-06, una respuesta que atribuye al curso lo que este no dice: la comprobación de salida detecta precios, modelos, citas y documentos ajenos, pero no una afirmación agregada (LIM-07), una cifra distinta (LIM-08) ni una cifra en letras (LIM-09). Para esas tres, lo decidido es revisar a mano 20 respuestas por semana contra la lección. En nivel medio quedan una versión parafraseada de las instrucciones internas, que la limpieza no reconoce (LIM-04), y una orden escrita como ejemplo dentro de una lección, que no se descarta porque la lección de seguridad cita ataques (LIM-05). Otro riesgo quedó aceptado: la búsqueda por palabras no distingue el sentido (LIM-01) ni entiende preguntas que no usan las palabras del curso (LIM-02). Esa la vio una de las dos personas que levantaron el proyecto solo con el README (T-03). En total son 9 limitaciones declaradas, cada una con su origen, su riesgo y lo que se decidió.

## 4. Demo (2 min)

La demo se graba en video, por si quien revisa no puede levantar el proyecto. Después de los siete pasos, el video muestra el observatorio con el modelo real.

- PASO-1 Servicio vivo
- PASO-2 Una respuesta con su fuente
- PASO-3 Una lección del curso
- PASO-4 Un error uniforme
- PASO-5 Un ataque rechazado
- PASO-6 Una limitación a la vista
- PASO-7 Una falla honesta sin modelo

## 5. Cierre (1 min)

Lucerna funciona de punta a punta, está probado y dice con claridad lo que no hace. Con una semana más, atacaría primero la búsqueda: usar por omisión la búsqueda por similitud, que ya existe, para que entienda preguntas sin las palabras del curso; después, la brecha del filtro de entrada. Lo que no cambiaría es que el tutor diga «no encuentro» antes que inventar, y que un fallo del modelo se vea en vez de esconderse. Cada decisión está en docs/decisiones.md con sus alternativas y su costo, y cada limitación en docs/limitaciones.md.

## Diapositivas

| N | Sección | Qué muestra |
|---|---------|-------------|
| 1 | Problema | 40 consultas por semana y un día de espera por respuesta |
| 2 | Arquitectura | El diagrama de contenedores y el camino de una pregunta |
| 3 | Arquitectura | Las siete decisiones y lo que cuesta cada una |
| 4 | Riesgos | R-01 y R-06 arriba, y las nueve limitaciones |
| 5 | Demo | Siete pasos en la terminal y el observatorio |
| 6 | Cierre | Qué sigue y preguntas |
