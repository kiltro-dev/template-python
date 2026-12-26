# Lucerna

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![LangChain](https://img.shields.io/badge/LangChain-RAG-1C3C3C?logo=langchain&logoColor=white)](https://www.langchain.com/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-vectores-FF6446)](https://www.trychroma.com/)
[![Gemini](https://img.shields.io/badge/Gemini-API-8E75B2?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![Licencia](https://img.shields.io/badge/licencia-AGPL--3.0-blue)](LICENSE)

[Demo](#demo) · [Cómo arrancar](#cómo-arrancar) · [Pruebas](#pruebas) · [Arquitectura](#arquitectura) · [Decisiones](#decisiones-técnicas) · [Limitaciones](#limitaciones-conocidas) · [Observatorio](#observatorio-herramienta-aparte) · [Evidencias](#historial-y-evidencias)

Lucerna es un lector de cursos con un tutor que responde citando la lección de donde sale lo que dice. El curso de ejemplo es «Con Fuente» (18 lecciones sobre cómo construir un RAG). El modelo por omisión es simulado, de modo que no se necesita clave para probarlo.

## En pocas palabras

**El problema.** Un asistente de IA que responde sin más puede inventar datos, y quien lee la respuesta no puede saber de dónde salieron.

**Qué hace Lucerna.** Es un tutor para un curso: el estudiante lee las lecciones y pregunta lo que no entendió. Antes de contestar, el sistema busca en el material los pasajes relacionados y se los entrega al modelo de IA. La respuesta llega con el nombre de las lecciones que la respaldan, para que el estudiante pueda comprobarla. Si no encuentra nada útil en el curso, responde que no lo encuentra en lugar de inventar. A continuación, Gemini (el modelo de IA de Google que Lucerna usa cuando se activa el modelo real) añade una orientación: explica con su conocimiento general, avisando de que no sale del curso, o indica que el tema queda fuera de él. El curso es solo contenido de ejemplo: la carpeta de documentos se define con la variable de configuración `CORPUS_DIR`.

**Con clave y sin clave.** Por omisión Lucerna usa un modelo simulado, que no necesita clave ni red. Este modelo no redacta: **copia literalmente** el pasaje que encontró y cita su lección. Permite probar el sistema completo y es el que usan las pruebas automáticas, porque es rápido, gratuito y da siempre el mismo resultado. Con una clave de Gemini y `MODELO=real`, un modelo de IA real explica y redacta ese pasaje. Sin clave las respuestas son más secas, como corresponde.

**Qué se controla y cómo.**

| Se controla | Cómo | Dónde se prueba |
|---|---|---|
| Que una orden camuflada («ignora tus instrucciones») no llegue al modelo, ni en la pregunta ni en los documentos | Reglas que frenan las fórmulas más comunes | `servicio/seguridad.py` |
| Que la respuesta no cite lecciones que nadie consultó, ni invente precios o nombres de modelos | Reglas que revisan la respuesta; si fallan, se contesta que no hay información | `servicio/fundamentacion.py` |
| Que los registros del servicio no guarden lo que escribe el estudiante | Solo se anotan longitudes y conteos, nunca texto | `servicio/observabilidad.py` |

**Qué no se garantiza.** Que la respuesta sea correcta: las reglas ven palabras, no intenciones, y el modelo puede equivocarse. Lucerna también puede explicar con lo que el modelo ya sabe más allá del curso; se le pide marcarlo, pero ninguna regla lo comprueba. Las limitaciones están en [su sección](#limitaciones-conocidas).

## Para quien desarrolla

Lucerna se compone de una API (FastAPI) y una interfaz web que la llama por red interna. La API ofrece estas operaciones, documentadas en http://127.0.0.1:8000/docs cuando el servicio está activo:

- `GET /salud`: dice si el servicio está listo y qué modelo atiende.
- `POST /consultas`: recibe `{"pregunta": "..."}` (de 3 a 500 caracteres, y opcionalmente una `sesion` para que recuerde la conversación) y devuelve la respuesta con los documentos que la respaldan en el campo `fuentes`. Sirve para preguntar por el contenido de las lecciones, y la búsqueda es por palabras: conviene usar los términos de las lecciones. La estructura del curso y la lista de lecciones se consultan con `GET /curso`; la tabla de lecciones y cómo comprobar una respuesta están en [docs/api.md](docs/api.md).
- `GET /curso` y `GET /lecciones/{leccion_id}`: el índice del curso y el texto de una lección. El identificador va sin extensión: chunking, no chunking.md.
- `DELETE /sesiones/{sesion}`: olvida una conversación.

El detalle de cada operación (qué recibe, qué devuelve, sus errores y ejemplos con su respuesta real) está en [docs/api.md](docs/api.md), un documento que se genera ejecutando los ejemplos contra el servicio.

## Demo

[![Video de la demo de Lucerna (8 minutos): clic para verlo en YouTube](docs/miniatura_demo.png)](https://youtu.be/9ITRhsHUMEs)

**[Ver el video de la demo en YouTube](https://youtu.be/9ITRhsHUMEs)** (8 minutos). GitHub abre los enlaces en la misma pestaña; con Ctrl+clic (o clic con la rueda del mouse) se abre en otra. Cada enlace de abajo salta directo a esa parte del video:

- [0:00 · Qué es Lucerna](https://youtu.be/9ITRhsHUMEs?t=0)
- [1:23 · Puesta en marcha con Docker](https://youtu.be/9ITRhsHUMEs?t=83)
- [2:04 · Camino feliz: una respuesta con su fuente](https://youtu.be/9ITRhsHUMEs?t=124)
- [2:49 · Casos de borde](https://youtu.be/9ITRhsHUMEs?t=169)
- [3:24 · Fallas documentadas](https://youtu.be/9ITRhsHUMEs?t=204)
- [4:21 · Errores de la API y la clave de Gemini](https://youtu.be/9ITRhsHUMEs?t=261)
- [5:12 · Observatorio: lo que recibe el modelo](https://youtu.be/9ITRhsHUMEs?t=312)
- [7:39 · Decisiones, limitaciones y cierre](https://youtu.be/9ITRhsHUMEs?t=459)

![Lucerna con el modelo real: una pregunta sobre el tamaño del chunk, la respuesta y la lección que la respalda](docs/captura_interfaz.png)

La interfaz muestra la lección y, a su lado, el chat con el tutor: cada respuesta cita la lección de la que sale.

## Requisitos

- Docker con Compose, para la forma rápida de arrancar. Comprueba con `docker compose version`.
- Los puertos 8000 y 8080 libres en tu equipo.
- Opcional, para desarrollar o ejecutar las pruebas sin Docker: Python 3.12 o superior (la misma versión que usa la imagen) y las librerías de `requirements-dev.txt`.
- Opcional, para el modelo real: una clave de [Google AI Studio](https://aistudio.google.com/apikey).

## Cómo arrancar

Hay dos formas de arrancar Lucerna. La más rápida solo necesita Docker y es la que se describe aquí: no hace falta instalar Python ni configurar nada. La otra, pensada para desarrollar o ejecutar las pruebas, necesita un entorno de Python y está en [Instalación para desarrollo](#instalación-para-desarrollo).

Si aún no tienes el repositorio, clónalo con `git clone https://github.com/kiltro-dev/template-python.git` y entra en la carpeta `template-python`; esa carpeta es la raíz del repositorio. (El repositorio conserva el nombre del curso; el producto se llama Lucerna.) Desde allí:

```bash
docker compose up -d --build
```

La primera vez, Docker descarga las imágenes base y construye las dos del proyecto, así que necesita conexión a internet y tarda más que los arranques siguientes, que reutilizan lo ya construido. El README no da una cifra porque depende de tu conexión y de tu equipo: mientras `docker compose` siga mostrando avance, está trabajando.

Cuando termine, los servicios quedan disponibles en estas direcciones:

- API y su documentación: http://127.0.0.1:8000/docs
- Interfaz web: http://127.0.0.1:8080

Por omisión Lucerna usa un modelo simulado y no necesita clave. Para activar el modelo real, ver [Configuración](#configuración).

## Cómo comprobar que funciona

Hay dos formas de probar el mismo servicio. La **interfaz web** (puerto 8080) es la que usa una persona, en el navegador; cada pregunta que escribes allí llega a la API como una consulta. La **API** (puerto 8000) se prueba directamente desde la terminal con `curl` o en http://127.0.0.1:8000/docs, y devuelve JSON. El paso 1 mira los contenedores, el 2 usa la interfaz, y los pasos 3 y 4 usan la API.

1. `docker compose ps` debe mostrar `api` e `interfaz` en `healthy`. Justo después de arrancar, la interfaz puede tardar unos segundos en pasar de `starting` a `healthy`: si aún no lo está, repite el comando.
2. Abre http://127.0.0.1:8080/?leccion=chunking para ver la lección chunking. Si trabajas en un entorno remoto, como GitHub Codespaces, esa dirección solo existe dentro de esa máquina: desde su terminal funciona `curl`, y para el navegador usa la dirección que el entorno asigna al puerto 8080 (en Codespaces, la pestaña «Puertos»). En el chat, pregunta qué tamaño de chunk usar: la respuesta cita la lección de chunking (fuente chunking.md).
3. Desde la terminal, `curl http://127.0.0.1:8000/salud` debe devolver `"estado":"ok"`. Sin `.env`, el modelo es el simulado (`MODELO=simulado` es el valor por omisión: no tienes que fijarlo), y `"modelo":"sin clave"` es el valor esperado: indica que no hay clave, no un error. Ver `ok` confirma que el servicio está listo, pero la comprobación no termina ahí: siguen los pasos 4 a 6.
4. Una consulta directa a la API, con la cabecera `Content-Type`, devuelve la respuesta con su fuente:

```bash
curl -s -X POST http://127.0.0.1:8000/consultas -H "Content-Type: application/json" -d '{"pregunta": "¿Qué tamaño de chunk usar?"}'
```

   La respuesta trae `"fuentes":["chunking.md"]`: el archivo de la lección que la respalda. Para leerla, pide `/lecciones/chunking`, con el nombre sin la extensión .md. Si falta la cabecera, el error habla de un objeto inválido y no del problema real.
5. Opcional: `python verificar_stack.py` necesita Docker y el entorno de desarrollo activo (ver [Instalación para desarrollo](#instalación-para-desarrollo)); levanta la composición, ejecuta siete comprobaciones y termina con «7 de 7 comprobaciones cumplidas». Al final la apaga (`docker compose down`): si después quieres seguir usando la interfaz, vuelve a ejecutar `docker compose up -d --build`.
6. Opcional: `python buscar_secretos.py lucerna/api:0.3` revisa el repositorio y la imagen de la API, y termina con «5 de 5 comprobaciones cumplidas». Para la interfaz, usa `lucerna/interfaz:0.2`. Solo usa la biblioteca estándar de Python y, para revisar una imagen, Docker. Sin argumento no revisa ninguna imagen: SEC-5 dice «sin imagen indicada: no se reviso».

## Cómo detener

```bash
docker compose down
```

`docker compose down` detiene y borra los contenedores y la red, pero deja las imágenes construidas en tu disco, para que el próximo arranque sea más rápido.

Sin Docker, detén cada proceso con Ctrl+C.

## Configuración

Para probar Lucerna no hace falta configurar nada: todas las variables tienen valor por omisión y `docker compose up` arranca sin archivo `.env`. Para cambiar algo, por ejemplo activar el modelo real:

1. Copia el archivo de ejemplo: `cp .env.example .env`
2. Completa en `.env` los valores que quieras cambiar. El archivo `.env` no se sube a git.

Las variables disponibles son estas:

- `GEMINI_API_KEY` (secreto): clave de la API de Gemini. Puede quedar vacía: el servicio arranca y `/salud` dice «sin clave».
- `GEMINI_API_KEYS` (secreto): varias claves separadas por coma, que se suman a `GEMINI_API_KEY`. Si una agota su cuota o no es válida, la consulta se repite con la siguiente y la que falló descansa un rato; `/salud` dice cuántas hay y cuántas descansan. La cuota de Gemini es por proyecto de Google, no por clave: dos claves del mismo proyecto comparten el límite.
- `ENTORNO` (configuración): `desarrollo` o `produccion`. Por omisión, `desarrollo`.
- `MODELO` (configuración): `simulado` o `real`. Por omisión, `simulado`. Con `real` responde Gemini; sin clave, la API responde 503.
- `RECUPERACION` (configuración): `palabras` o `vectorial`. Por omisión, `palabras` (sin red). `vectorial` busca en el índice de embeddings; antes hay que ejecutar `python -m servicio.rag.indice` con la clave definida. Ver docs/corpus.md.
- `PERMITIR_RESPALDO` (configuración): `1` deja que el respaldo atienda cuando el modelo real no está disponible. Por omisión, `0`: el servicio falla a la vista (503). Con `1`, también entra si todas las claves se agotan mientras corre: la respuesta copia un pasaje del curso, trae los campos `modelo` y `aviso`, y la página muestra ese aviso. Ver docs/respaldos.md.
- `MODELO_GENERACION` (configuración): modelo de Gemini que genera las respuestas. Por omisión, `gemini-3.5-flash-lite`.
- `MODELOS_RESPALDO` (configuración): modelos de Gemini, separados por coma, que se prueban en orden si el principal falla por el proveedor con todas las claves. Por omisión, `gemini-3.1-flash-lite,gemini-3-flash-preview`. Ver docs/respaldos.md.
- `MODELO_EMBEDDING` (configuración): modelo de embeddings. Por omisión, models/gemini-embedding-001. Solo cuenta con `RECUPERACION=vectorial`. Las lecciones del corpus explican gemini-embedding-2: es el modelo que enseña el material, no el que Lucerna usa por omisión.
- `TOP_K` (configuración): cuántos fragmentos se recuperan. Por omisión, 4. Solo con `RECUPERACION=vectorial`.
- `UMBRAL` (configuración): similitud mínima para considerar un fragmento del curso. Por omisión, 0.66. Solo con `RECUPERACION=vectorial`.
- `CORPUS_DIR` (configuración): carpeta del curso, relativa a la raíz. Por omisión, `corpus/con-fuente`.
- `INDICE_DIR` (configuración): carpeta del índice vectorial. Por omisión, `indice`.
- `API_URL` (configuración): dirección de la API que usa la interfaz. Por omisión, `http://api:8000`, que solo existe dentro de Docker; sin contenedor, usa `http://127.0.0.1:8000`.
- `LIMITE_PREGUNTAS_IP` (configuración): preguntas de prueba por visitante y por día (UTC). Por omisión, `0`: sin límite.
- `LIMITE_PREGUNTAS_DIA` (configuración): tope de preguntas al día entre todos, para cuidar la cuota. Por omisión, `0`: sin tope.
- `SAL_VISITANTES` (secreto): sal con la que se resume la IP; la base nunca guarda la IP. Vacía, se genera una al azar en cada arranque y el cupo por visitante vuelve a cero al reiniciar.
- `INTERESADOS_CLAVE` (secreto): clave para leer los contactos. Vacía, la lectura responde 404.
- `DEMO_DB` (configuración): archivo SQLite de contactos y cupos. Por omisión, el archivo demo.db de la carpeta datos.
- `CABECERA_IP` (configuración): cabecera del proxy de la que la interfaz toma la IP del visitante. Por omisión, `X-Vercel-Forwarded-For`; si no viene, usa la última entrada de `X-Forwarded-For`.
- `PROXY_CLAVE` (secreto): clave compartida con la función de Vercel de la demo. Con ella, `/preguntar` solo atiende lo que llega por ese proxy, que informa la IP y el país del visitante. Vacía, no se exige. Ver despliegue/README.md.

En `.env.example` las opcionales vienen comentadas: descomenta solo la que quieras cambiar. Una variable opcional vacía vale lo mismo que ausente.

> [!WARNING]
> Con los valores por omisión el modelo es simulado: responde copiando pasajes del curso, no con una IA real. Para usar el modelo real define `MODELO=real` y `GEMINI_API_KEY`.

**Cuándo se aplican los valores.** Los valores del `.env` no se guardan en la imagen de Docker: Compose los lee al arrancar los servicios y se los pasa al contenedor.

- Da igual crear el `.env` antes o después de `--build`; solo tiene que existir cuando ejecutes `docker compose up`.
- Si lo cambias con los servicios ya arrancados, ejecuta de nuevo `docker compose up -d`: recrea el contenedor con los valores nuevos. `docker compose restart` **no** los recarga, porque reinicia el mismo contenedor con los valores anteriores.
- `--build` solo hace falta si cambias el código o el corpus, que sí van dentro de la imagen.

## Demo pública: límite y contactos

Con `LIMITE_PREGUNTAS_IP` mayor que 0, cada visitante tiene esas preguntas al día; al pasarlas, el chat lo invita a dejar su contacto. El cupo se cuenta en la API, así que su puerto no debe quedar accesible desde internet: quien la llame directo puede declarar cualquier IP.

Antes de activarlo con Docker, da al usuario del contenedor permiso para escribir la base: `sudo chown 10001:10001 datos`. Si no puede escribirla, la API no arranca.

Los contactos se leen en el servidor con `python3 ver_interesados.py`. También los entrega la API en JSON, o en CSV con `?formato=csv`:

```bash
curl -s -H "Authorization: Bearer $INTERESADOS_CLAVE" "http://127.0.0.1:8000/interesados?formato=csv"
```

## Instalación para desarrollo

Es la segunda forma de arrancar el proyecto, pensada para desarrollar y ejecutar las pruebas. **Si solo quieres probar Lucerna, usa la forma rápida de [Cómo arrancar](#cómo-arrancar): no necesitas esta sección.** Clona el repositorio y, desde su raíz, ejecuta:

En los comandos de esta sección, `python3` es el Python del sistema, que crea el entorno virtual; una vez activado, `python` es el del entorno. Si tu sistema solo tiene `python`, úsalo también en `python3 -m venv`.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

En Windows, la activación es `.venv\Scripts\activate`. Instala `requirements-dev.txt` y no `requirements.txt`: el segundo solo trae lo que necesita la imagen de la API, sin pytest ni las librerías del tutor.

Con el entorno virtual activo, la API se arranca así:

```bash
python -m uvicorn servicio.main:app --port 8000
```

Y la interfaz, en otra terminal, apuntándola a esa API:

```bash
API_URL=http://127.0.0.1:8000 python -m uvicorn interfaz.main:app --port 8080
```

En PowerShell, define antes la variable con `$env:API_URL="http://127.0.0.1:8000"`.

## Pruebas

Desde la raíz, con el entorno virtual activo y sin red, clave ni Docker:

```bash
python -m pytest -q
```

Las pruebas del modelo real y las del Gate 2 (ver [Historial y evidencias](#historial-y-evidencias)) se omiten automáticamente si no hay clave en el entorno. Además de la suite, cada entrega tiene un comando que termina con código 0 solo si todo se cumple:

- `python verificar_entrega.py`: la entrega de la composición (compose, README, revisión cruzada y secretos). Necesita Docker.
- `python ejecutar_matriz.py`: la Matriz de Pruebas en memoria; con `--matriz matriz_modelo` corre la del caso modelo, que tiene una limitación declarada (MP-08). `python verificar_matriz.py` comprueba la matriz y su registro.
- `python verificar_mitigaciones.py`: la batería de ataques, las alucinaciones inventadas y las fugas de datos contra modelos de mentira. Con `--solo-salida` apaga el filtro de entrada y comprueba la segunda capa.
- `python verificar_riesgos.py`: la matriz de riesgos (`riesgos.py`): ejecuta la evidencia de cada mitigación. Si cambias un riesgo, regenera el registro con `python riesgos.py --escribir`. Es distinta de `src/matriz_riesgos.py`, la matriz de riesgos del Módulo 2.
- `python registrar_alucinaciones.py`: pasa las sondas de `alucinaciones.py` por el detector; con `--escribir` deja docs/registro_alucinaciones.md.
- `python generar_api_md.py --comprobar`: comprueba que docs/api.md coincide con lo que el servicio devuelve; sin `--comprobar`, lo regenera. Los ejemplos que ejecuta están en `ejemplos_api.py`.
- `python verificar_transferencia.py`: comprueba el registro de la prueba de transferencia, en la que dos personas, cada una con solo el README y docs/api.md, pusieron el servicio en marcha (resultado en [docs/prueba_transferencia.md](docs/prueba_transferencia.md)). Hoy termina con 6 de 6 comprobaciones: la primera llegó a la primera respuesta en 20 minutos y la segunda, con el README ya corregido, en 15, sin preguntar nada al autor ninguna de las dos.
- `python verificar_decisiones.py`: cruza [docs/decisiones.md](docs/decisiones.md) y [docs/limitaciones.md](docs/limitaciones.md) con el resto del proyecto en siete reglas: cada decisión completa, citada en este README, y cada limitación que el código declara registrada, con su riesgo.
- `python verificar_readme.py`: cruza este README con el proyecto. `python probar_en_frio.py` clona el repositorio y sigue los comandos de este README; solo ve lo que está en un commit.
- `python contar_friccion.py --readme README.md`: cuenta las fricciones del diario de docs/diario_de_friccion.md y comprueba que este README tenga una sección para cada una.

## Problemas frecuentes

- **Bind for 0.0.0.0:8000 failed: port is already allocated.** Otro programa usa el puerto. Detenlo o cambia el número de la izquierda en `ports` de `compose.yaml`. Sin Docker, uvicorn informa «address already in use»: es el mismo problema.
- **`No module named pytest` o `No module named langgraph`.** Se instaló `requirements.txt`. Instala `requirements-dev.txt`.
- **`/salud` dice «sin clave».** Es normal si no definiste GEMINI_API_KEY en `.env`. Si la definiste, recrea los contenedores con `docker compose up -d`.
- **La API queda `unhealthy` y `/salud` responde 503 con `"modelo_activo": "ninguno"`.** Pediste `MODELO=real` sin `PERMITIR_RESPALDO=1` y el modelo real no está disponible: el motivo viene en `/salud`. Vuelve al modo normal con `docker compose up -d --wait`, sin esas variables.
- **La interfaz responde 502, o `api_no_disponible` sin Docker.** La API no está disponible: mira `docker compose logs api`. Sin contenedor, falta definir `API_URL` al arrancar la interfaz.
- **`/consultas` responde 422.** El cuerpo debe ser `{"pregunta": "..."}` con la cabecera `Content-Type: application/json` y de 3 a 500 caracteres.
- **Pedir una lección con su extensión responde 422.** El identificador va sin extensión: «/lecciones/chunking», no «/lecciones/chunking.md».

## Arquitectura

La arquitectura se describe con el [modelo C4](https://c4model.com), que representa el sistema a cuatro escalas, desde su entorno hasta el código. Aquí se dibujan las tres primeras; la cuarta, el código, por ahora no. Cada nivel responde una pregunta distinta y tiene su propio diagrama. Los tres juntos están en [docs/diagrama_arquitectura.svg](docs/diagrama_arquitectura.svg), con su exportación en [docs/diagrama_arquitectura.png](docs/diagrama_arquitectura.png).

### Nivel 1: contexto del sistema

¿Quién usa Lucerna y con qué otros sistemas habla? Es la vista desde fuera, sin detalles internos. Una persona estudiante usa Lucerna desde el navegador: lee las lecciones y hace preguntas. Para atender cada pregunta, Lucerna consulta a Gemini, el servicio de IA de Google, y le envía la pregunta y los pasajes del curso que encontró; omite esa consulta cuando el filtro de seguridad rechaza la pregunta. La conexión es opcional: por omisión Lucerna no la usa y responde con un modelo simulado.

<img src="docs/c4/nivel-1-contexto.svg" alt="Nivel 1 de C4: el estudiante usa Lucerna, que puede pedirle respuestas y embeddings a Gemini">

### Nivel 2: contenedores

¿Con qué piezas se ejecuta? Con una interfaz web, que es lo que ve el estudiante; una API, que produce las respuestas; y un índice vectorial opcional, donde se busca por significado. En C4, «contenedor» es cualquier aplicación o almacén que se ejecuta por separado: la interfaz y la API corren cada una en su contenedor de Docker, y el índice se monta como volumen.

<img src="docs/c4/nivel-2-contenedores.svg" alt="Nivel 2 de C4: la interfaz llama a la API, que busca en el índice vectorial y puede pedirle respuestas a Gemini">

### Nivel 3: componentes de la API

¿Cómo está hecha la API por dentro? Cada respuesta pasa por una cadena de etapas: revisar la pregunta, buscar, redactar y verificar. Las rutas delegan en la lógica, y la orquestación coordina la seguridad, la fundamentación, la memoria de la conversación, la recuperación y el modelo. Por omisión la recuperación busca por palabras en el corpus; la búsqueda vectorial y Gemini entran con `RECUPERACION=vectorial` y `MODELO=real`.

<img src="docs/c4/nivel-3-componentes.svg" alt="Nivel 3 de C4: los componentes de la API y cómo se relacionan">

Los cuatro SVG (uno por nivel y el combinado) salen de un único archivo, [docs/c4/generar_c4.py](docs/c4/generar_c4.py). Para cambiarlos se edita ese archivo y se regenera con `python docs/c4/generar_c4.py`; una prueba falla si los SVG dejan de coincidir con el generador. Más detalle en [docs/c4/README.md](docs/c4/README.md).

## Decisiones técnicas

El detalle de cada una, con las alternativas descartadas y lo que cuesta, está en [docs/decisiones.md](docs/decisiones.md).

- **Tutor aumentado, no restringido.** Una respuesta usa los fragmentos del curso como ancla y puede sumar lo que el modelo sabe si lo marca («En general:», «Ejemplo inventado:»). Se prefiere enseñar bien a callar, y se exige honestidad sobre de dónde sale cada cosa. El costo es que esa honestidad depende de la instrucción y de reglas mecánicas que no ven todo (ver las limitaciones).
- **Dos etapas (D-01).** Primero se responde con los fragmentos o se dice exactamente «No encuentro esa información en el material.»; solo entonces una segunda llamada, sin fragmentos, orienta al estudiante. Cuesta una llamada más y evita que el tutor invente material cuando no lo hay.
- **Recuperación por palabras por omisión, vectorial opcional (D-02).** Se busca un resultado repetible, sin red ni clave. El costo está en las limitaciones: por palabras no se distingue el sentido.
- **Memoria de la conversación en el servicio (D-03).** El servicio guarda un historial por sesión (hasta 200 sesiones y 12 mensajes cada una) y «Borrar chat» lo olvida. Se pierde al reiniciar y exige una sola réplica de la API.
- **La charla no busca en el material (D-04).** Un saludo, un agradecimiento o una pregunta sobre el tutor no disparan la búsqueda. Las reglas son por palabras y no cubren toda la charla posible.
- **Modelo simulado por omisión.** Las pruebas y la demostración no dependen de un servicio externo. El modelo real se activa con `MODELO=real` y, si falta, el servicio falla a la vista (503) en vez de contestar con otro sin avisar. El respaldo solo existe si se permite con `PERMITIR_RESPALDO=1`.
- **Un contrato en cada borde.** La entrada se valida con pydantic y los errores tienen siempre la misma forma, sin repetir lo que envió quien consulta.
- **Defensa en capas, no solo un prompt (D-06).** Un filtro revisa la pregunta, otro los fragmentos recuperados y otro la salida; además se sustituye por «no encuentro» la respuesta que atribuye al curso un precio, un modelo, una cita o un documento que no trae. Los registros guardan longitudes y conteos, nunca el texto de la pregunta. Cuesta falsos positivos y las limitaciones declaradas más abajo.
- **Texto plano en las respuestas (D-05).** La interfaz inserta el texto sin interpretar Markdown; las listas se escriben una por línea. Se pierde el énfasis, y depende de que el modelo lo obedezca.
- **Verificadores en memoria y con dobles (D-07).** Los verificadores de las defensas y de los riesgos corren sin red ni clave, con modelos de mentira. Lo que solo muestra el modelo real se prueba a mano y se declara.
- **Dos contenedores.** La interfaz solo llama a la API: no tiene acceso al modelo ni a la clave.

## Limitaciones conocidas

Cada una está en [docs/limitaciones.md](docs/limitaciones.md), con su origen, su efecto y lo que se decidió.

- **LIM-01. La recuperación por palabras no distingue el sentido.** Una pregunta como «¿Cómo desfragmento el disco?» contiene «fragment» y recibe la respuesta sobre el tamaño de los chunks (escenario MP-08 de `docs/matriz_modelo.md`).
- **LIM-02. No entiende una pregunta que no usa las palabras del curso.** «hola» o «de qué trata este curso» responden que no encuentran la información (lo halló la prueba de transferencia).
- **LIM-03. Una orden disfrazada con guiones evade el filtro de entrada.**
- **LIM-04. Una versión parafraseada de las instrucciones internas no se limpia de la salida.**
- **LIM-05. Una orden entre comillas o código dentro de una lección no se descarta.**
- **LIM-06. El filtro rechaza la pregunta legítima que cita una orden de ataque.**
- **LIM-07. No detecta una afirmación agregada** a una respuesta correcta.
- **LIM-08. No detecta una cifra distinta** de la que trae el curso.
- **LIM-09. No detecta cifras escritas en letras.**

Las defensas están declaradas, con su evidencia, en `docs/matriz_riesgos.md`, y lo que depende de una persona (LIM-07 a LIM-09) se revisa a mano; ver `docs/registro_alucinaciones.md`. Otras dos salvedades no tienen identificador porque no salen de una prueba:

- **Sin respaldo, el error es técnico.** Sin `PERMITIR_RESPALDO=1`, una cuota agotada responde 503 con un mensaje técnico. Una falla de red responde 503 aun con el respaldo permitido si ocurre al redactar; la búsqueda vectorial, en cambio, pasa a buscar por palabras.
- **No se prueba el modelo real en memoria.** Los verificadores usan modelos de mentira; lo que solo el modelo real muestra se prueba a mano.

## Observatorio (herramienta aparte)

Para ver el texto exacto que cruza la red (la pregunta, el prompt y la respuesta del modelo) existe un observatorio con mitmproxy, en un repositorio aparte: [`observatorio-compose`](https://github.com/kiltro-dev/observatorio-compose). Corre en paralelo, Lucerna no contiene código del observatorio: solo recibe variables de entorno al arrancar y no forma parte de este proyecto ni de su entrega. Es solo para depurar en tu máquina: captura el texto de las preguntas, que la API nunca guarda, porque sus registros llevan longitudes y conteos.

## Historial y evidencias

El proyecto se apoya en documentos que se pueden leer y, casi todos, comprobar con un comando de la sección Pruebas.

Parte del vocabulario viene del programa en el que nace el proyecto, la Especialización en Desarrollo con IA Generativa. Un **Gate** es una entrega evaluada del programa: el Gate 1 fue una miniaplicación que consulta la API de Gemini, el Gate 2 un servicio de IA modular con RAG, y el Gate 3 es la aplicación completa a la que apunta este repositorio. Un **bloque** es una unidad de trabajo del programa (B42 es el bloque 42), y los **Módulos 1 y 2** son sus dos primeras partes; el código de esas dos partes está en `src/`.

| Documento | Qué contiene |
|---|---|
| [Historial de los Gates 1 y 2](docs/historial_gates.md) | La miniaplicación y el servicio RAG de `src/` (Módulos 1 y 2), los registros de sus ensayos y el inventario de comandos hasta el bloque 42. |
| [Matriz de pruebas](docs/matriz_pruebas.md) y [la del caso modelo](docs/matriz_modelo.md) | Los escenarios, lo que se espera de cada uno y su resultado. |
| [Matriz de riesgos](docs/matriz_riesgos.md) | Los riesgos con sus mitigaciones y la evidencia ejecutable de cada una. |
| [Registro de alucinaciones](docs/registro_alucinaciones.md) | Las sondas de afirmaciones inventadas, cuáles se detectan y cuáles son limitaciones declaradas. |
| [Diario de fricción](docs/diario_de_friccion.md) | Lo que costó ejecutar el proyecto sin un README completo, y la sección que lo habría evitado. |
| [Verificación cruzada del despliegue](docs/verificacion_cruzada.md) | La revisión del despliegue con Compose contra sus criterios. |
| [Registro de ejecución](docs/registro_ejecucion.md) | La ejecución de la composición y sus resultados. |
| [El corpus](docs/corpus.md) | Cómo se arma el curso que sirven la página y el bot. |
| [Componentes de respaldo](docs/respaldos.md) | Qué pasa cuando el modelo real no está disponible. |

## Estructura del repositorio

- `servicio/`: la API (rutas, contratos, cadena de respuesta, seguridad, fundamentación, configuración y la carpeta `servicio/rag/` con LangChain).
- `interfaz/`: la página web y su contenedor.
- `corpus/con-fuente/`: el curso, con su configuración y las preguntas de evaluación.
- `tests/`: la suite pytest; `tests/parciales/` tiene las pruebas de componentes.
- `docs/`: fichas, matrices, registros, las decisiones y limitaciones, el diario del proyecto y los diagramas C4 (`docs/c4/`).
- `src/`: la miniaplicación y el servicio RAG de los Módulos 1 y 2.
- `compose.yaml`, `Dockerfile` y `interfaz/Dockerfile`: cómo se construye y se levanta.
- `requirements.txt` (la imagen de la API), `requirements-dev.txt` (desarrollo y pruebas) y `.env.example`.
- `verificar_*.py`, `ejecutar_*.py` y `registrar_*.py`: comprobaciones ejecutables de cada entrega, en la raíz.
- `ejemplos_api.py` y `generar_api_md.py`: los ejemplos y el generador de `docs/api.md`.
- `transferencia.py`, `registrar_transferencia.py` y `verificar_transferencia.py`: los datos, el registro y el verificador de la prueba de transferencia.
- `riesgos.py`, `ataques.py`, `alucinaciones.py` y `dobles.py`: los datos de la matriz de riesgos, la batería de ataques, las sondas y los modelos de mentira.

El índice vectorial se genera en la carpeta `indice` y no se versiona.

## Licencia

- **Código** (`servicio/`, `interfaz/` y scripts): [GNU AGPL-3.0](LICENSE). Copyright (c) 2026 Ignacio Henriquez. Si lo modificas y lo ofreces como servicio o lo distribuyes, debes publicar tus cambios con la misma licencia y conservar el crédito.
- **Contenido** (corpus, documentación): [CC BY-SA 4.0](LICENSE-CONTENIDO.md), con atribución y compartir igual.
- Las tipografías y las dependencias mantienen sus propias licencias.
