# Prueba de transferencia

Fecha: 2026-12-12
Lector: agentes de IA sin contexto del proyecto, uno distinto por pasada (no personas); cada uno informó por su cuenta
Meta: llegar a la primera respuesta en 30 minutos o menos y sin preguntas.
Huella del registro: 7a301ad86ce4

## Pasadas

| Pasada | Minutos | Preguntas al autor | Resultado |
|--------|---------|--------------------|-----------|
| 1 | 1 | 4 | no cumple |
| 2 | 1 | 4 | no cumple |
| 3 | 1 | 4 | no cumple |
| 4 | 1 | 4 | no cumple |
| 5 | 1 | 4 | no cumple |

## Observaciones

| ID | Pasada | Momento | Qué pasó | Causa | Arreglo | Estado |
|----|--------|---------|----------|-------|---------|--------|
| T-01 | 1 | arrancar | Tras el up, la interfaz aparecia en starting y el README decia healthy. | documentacion | El README avisa de que puede tardar y pide repetir el comando. | resuelta |
| T-02 | 1 | hacer preguntas | Pregunto como se guardan las claves de API y recibio No encuentro, aunque la leccion de seguridad lo trata. | producto | Se declara como limitacion: la busqueda es por palabras y no entiende el sentido. | declarada |
| T-03 | 1 | hacer preguntas | Pregunto cuantos modulos tiene el curso y recibio No encuentro; no supo si era un fallo. | documentacion | api.md dice que el tutor responde sobre el contenido de las lecciones y que la estructura se consulta con GET /curso. | resuelta |
| T-04 | 1 | comprobar | No supo si los scripts opcionales funcionan sin un entorno de Python preparado. | documentacion | El README dice que necesitan Docker y el entorno de desarrollo. | resuelta |
| T-05 | 1 | hacer preguntas | fuentes trae chunking.md y /lecciones pide chunking; lo dedujo. | documentacion | api.md explica que la respuesta no repite el nombre de la leccion y que el id va sin .md. | resuelta |
| T-06 | 1 | provocar un error | El error por falta de Content-Type habla de un objeto invalido y no del problema. | documentacion | Ejemplo E-15 con el error real y nota de que el texto de problema esta en ingles. | resuelta |
| T-07 | 1 | detener | Tras el down quedan las imagenes en el disco y no se decia. | documentacion | El README explica que down las deja para el proximo arranque. | resuelta |
| T-08 | 2 | hacer preguntas | No sabia que temas cubre el curso; solo vio 18 lecciones. | documentacion | El README apunta a GET /curso y a la tabla de lecciones de api.md. | resuelta |
| T-09 | 2 | hacer preguntas | Pregunto como evitar que el modelo invente datos y recibio No encuentro; no supo si era fallo. | producto | Es la misma limitacion de la busqueda por palabras; api.md da consejos para formular la pregunta. | declarada |
| T-10 | 2 | juzgar respuestas | No supo como comprobar una respuesta sin leer la leccion entera. | documentacion | api.md explica como comprobar los datos de una respuesta con un comando. | resuelta |
| T-11 | 2 | leer una leccion | El contenido llega como JSON con saltos de linea escritos; dificil de leer en la terminal. | documentacion | api.md da un comando que lo imprime legible y la direccion de la interfaz. | resuelta |
| T-12 | 3 | arrancar | No sabia si el primer arranque necesita red ni cuanto tarda. | documentacion | El README dice que la primera vez descarga imagenes y necesita conexion. | resuelta |
| T-13 | 3 | leer una leccion | El comando para leer la leccion usa python3 y el README decia que no hace falta Python. | documentacion | api.md ofrece la alternativa sin Python: el JSON sin filtrar, o la interfaz. | resuelta |
| T-14 | 3 | juzgar respuestas | Busco en la leccion la frase de la respuesta y no aparecia; api.md decia que si. | documentacion | Se corrigio api.md: la respuesta copia tambien el resumen de la leccion, que no esta en contenido_md; se comprueban los datos, con un comando. | resuelta |
| T-15 | 3 | juzgar respuestas | No supo distinguir el curso no lo cubre de la busqueda no lo encontro. | documentacion | api.md da un comando que busca una palabra en las lecciones de la tabla. | resuelta |
| T-16 | 4 | arrancar | El README decia desde la raiz del repositorio sin decir como obtenerlo. | documentacion | El README da el comando git clone y dice cual es la raiz. | resuelta |
| T-17 | 4 | comprobar | El README citaba MODELO=simulado sin decir donde se fija. | documentacion | El README dice que es el valor por omisión y que no hace falta fijarlo. | resuelta |
| T-18 | 4 | juzgar respuestas | El modelo simulado devolvio un resumen que no contestaba lo preguntado y no habia criterio de correcta. | documentacion | api.md define cuando cuenta como correcta una respuesta del modelo simulado. | resuelta |
| T-19 | 4 | juzgar respuestas | La respuesta nombra gemini-embedding-2 y el README declara gemini-embedding-001 por omision. | producto | Se declara como limitacion: el corpus ensena un modelo de embeddings distinto del que Lucerna usa por omision. | declarada |
| T-20 | 5 | arrancar | El repositorio se llama template-python y el producto Lucerna; no se explicaba. | documentacion | El README aclara que el repositorio conserva el nombre del curso. | resuelta |
| T-21 | 5 | arrancar | No supo cuanto tarda el primer arranque y dudo si estaba colgado. | entorno | No se promete una cifra: depende de la conexion y del equipo. El README dice como saber que sigue trabajando. | resuelta |
| T-22 | 5 | juzgar respuestas | El modelo simulado repitio la respuesta general ante una pregunta especifica; la explicacion estaba en un parrafo largo. | documentacion | api.md pone ese aviso en una vineta propia al principio de Como leer la respuesta. | resuelta |
| T-23 | 5 | juzgar respuestas | Para comprobar un dato sin cifra improviso un filtro. | documentacion | api.md da un ejemplo con grep para un termino sin cifra. | resuelta |
