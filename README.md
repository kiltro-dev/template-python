# Lucerna

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![LangChain](https://img.shields.io/badge/LangChain-RAG-1C3C3C?logo=langchain&logoColor=white)](https://www.langchain.com/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-vectores-FF6446)](https://www.trychroma.com/)
[![Gemini](https://img.shields.io/badge/Gemini-API-8E75B2?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![Licencia](https://img.shields.io/badge/licencia-AGPL--3.0-blue)](LICENSE)

[Demo](#demo) · [Cómo arrancar](#cómo-arrancar) · [Pruebas](#pruebas) · [Arquitectura](#arquitectura) · [Decisiones](#decisiones-técnicas) · [Limitaciones](#limitaciones-conocidas) · [Observatorio](#observatorio-herramienta-aparte) · [Evidencias](#historial-y-evidencias)

Lector de cursos con un tutor que responde citando la lección de donde sale lo que dice. El curso de ejemplo es «Con Fuente» (18 lecciones sobre cómo construir un RAG), el modelo por omisión es simulado y no necesitas clave para probarlo.

Tiene una API (FastAPI) y una interfaz web que la llama por red interna. La API ofrece estas operaciones, todas documentadas en http://127.0.0.1:8000/docs cuando el servicio está arriba:

- `GET /salud`: dice si el servicio está listo y qué modelo atiende.
- `POST /consultas`: recibe `{"pregunta": "..."}` (de 3 a 500 caracteres, y opcionalmente una `sesion` para que recuerde la conversación) y devuelve la respuesta con los documentos que la respaldan.
- `GET /curso` y `GET /lecciones/{leccion_id}`: el índice del curso y el texto de una lección. El identificador va sin extensión: chunking, no chunking.md.
- `DELETE /sesiones/{sesion}`: olvida una conversación.

## Demo

![Lucerna con el modelo real: una pregunta sobre el tamaño del chunk, la respuesta y la lección que la respalda](docs/captura_interfaz.png)

La interfaz muestra la lección y, a su lado, el chat con el tutor: cada respuesta cita la lección de la que sale.

<!-- Video de la demo: cuando esté publicado, reemplaza este comentario por
[![Demo en video](docs/miniatura_demo.png)](https://youtu.be/ID_DEL_VIDEO)
-->

## Requisitos

- Docker con Compose. Comprueba con `docker compose version`.
- Los puertos 8000 y 8080 libres en tu equipo.
- Opcional, para probar sin Docker: Python 3.12 o superior (la misma versión que usa la imagen) y las librerías de `requirements-dev.txt`.
- Opcional, para el modelo real: una clave de [Google AI Studio](https://aistudio.google.com/apikey).

## Instalación para desarrollo

Solo hace falta para ejecutar las pruebas o arrancar el servicio sin Docker. Clona el repositorio, entra en su carpeta y, desde la raíz:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

En Windows, la activación es `.venv\Scripts\activate`. Instala `requirements-dev.txt` y no `requirements.txt`: el segundo solo trae lo que necesita la imagen de la API, sin pytest ni las librerías del tutor.

## Configuración

1. Copia el archivo de ejemplo: `cp .env.example .env`
2. Completa los valores en `.env`. El archivo `.env` no se sube a git.

Todas tienen valor por omisión, así que el servicio arranca con el archivo tal como viene:

- `GEMINI_API_KEY` (secreto): clave de la API de Gemini. Puede quedar vacía: el servicio arranca y `/salud` dice «sin clave».
- `ENTORNO` (configuración): `desarrollo` o `produccion`. Por omisión, `desarrollo`.
- `MODELO` (configuración): `simulado` o `real`. Por omisión, `simulado`. Con `real` responde Gemini; sin clave, la API responde 503.
- `RECUPERACION` (configuración): `palabras` o `vectorial`. Por omisión, `palabras` (sin red). `vectorial` busca en el índice de embeddings: antes ejecuta `python -m servicio.rag.indice` con la clave definida. Ver docs/corpus.md.
- `PERMITIR_RESPALDO` (configuración): `1` deja que el respaldo atienda cuando el modelo real no está disponible. Por omisión, `0`: el servicio falla a la vista (503). Ver docs/respaldos.md.
- `MODELO_GENERACION` (configuración): modelo de Gemini que genera las respuestas. Por omisión, `gemini-3.5-flash-lite`.
- `MODELO_EMBEDDING` (configuración): modelo de embeddings. Por omisión, models/gemini-embedding-001. Solo cuenta con `RECUPERACION=vectorial`.
- `TOP_K` (configuración): cuántos fragmentos se recuperan. Por omisión, 4. Solo con `RECUPERACION=vectorial`.
- `UMBRAL` (configuración): similitud mínima para considerar un fragmento del curso. Por omisión, 0.66. Solo con `RECUPERACION=vectorial`.
- `CORPUS_DIR` (configuración): carpeta del curso, relativa a la raíz. Por omisión, `corpus/con-fuente`.
- `INDICE_DIR` (configuración): carpeta del índice vectorial. Por omisión, `indice`.
- `API_URL` (configuración): dirección de la API que usa la interfaz. Por omisión, `http://api:8000`, que solo existe dentro de Docker; sin contenedor, usa `http://127.0.0.1:8000`.

En `.env.example` las opcionales vienen comentadas: descomenta solo la que quieras cambiar. Una variable opcional vacía vale lo mismo que ausente.

## Cómo arrancar

Con Docker:

```bash
docker compose up -d --build
```

Cuando termine, la solución queda en estas direcciones:

- API y su documentación: http://127.0.0.1:8000/docs
- Interfaz web: http://127.0.0.1:8080

Sin Docker, en la raíz del repositorio y con el entorno virtual activo, la API se arranca así:

```bash
python -m uvicorn servicio.main:app --port 8000
```

Y la interfaz, en otra terminal, apuntándola a esa API:

```bash
API_URL=http://127.0.0.1:8000 python -m uvicorn interfaz.main:app --port 8080
```

En PowerShell, define antes la variable con `$env:API_URL="http://127.0.0.1:8000"`.

## Cómo comprobar que funciona

1. `docker compose ps` debe mostrar `api` e `interfaz` en `healthy`.
2. Abre http://127.0.0.1:8080/?leccion=chunking : se ve la lección chunking. En el chat pregunta qué tamaño de chunk usar: la respuesta cita la lección de chunking (fuente chunking.md).
3. Desde la terminal, `curl http://127.0.0.1:8000/salud` debe devolver `"estado":"ok"`. Con `MODELO=simulado`, el modelo activo es el simulado y `"modelo":"sin clave"` es lo normal: significa que no hay clave y no es un error.
4. Una consulta directa a la API, con su cabecera, devuelve la respuesta con su fuente:

```bash
curl -s -X POST http://127.0.0.1:8000/consultas -H "Content-Type: application/json" -d '{"pregunta": "¿Qué tamaño de chunk usar?"}'
```

   La respuesta trae `"fuentes":["chunking.md"]`. Si falta la cabecera, el error habla de un objeto inválido y no del problema real.
5. Opcional: `python verificar_stack.py` levanta la composición, ejecuta siete comprobaciones y termina con «7 de 7 comprobaciones cumplidas». Al final la apaga (`docker compose down`): si después quieres seguir usando la interfaz, vuelve a ejecutar `docker compose up -d --build`.
6. Opcional: `python buscar_secretos.py lucerna/api:0.3` revisa el repositorio y la imagen de la API, y termina con «5 de 5 comprobaciones cumplidas». Para la interfaz, usa `lucerna/interfaz:0.2`. Sin argumento no revisa ninguna imagen: SEC-5 dice «sin imagen indicada: no se reviso».

## Pruebas

Desde la raíz, con el entorno virtual activo y sin red, clave ni Docker:

```bash
python -m pytest -q
```

Las pruebas del modelo real y las del Gate 2 se omiten solas si no hay clave en el entorno. Además de la suite, cada entrega tiene un comando que termina con código 0 solo si todo se cumple:

- `python verificar_entrega.py`: la entrega de la composición (compose, README, revisión cruzada y secretos). Necesita Docker.
- `python ejecutar_matriz.py`: la Matriz de Pruebas en memoria; con `--matriz matriz_modelo` corre la del caso modelo, que tiene una limitación declarada (MP-08). `python verificar_matriz.py` comprueba la matriz y su registro.
- `python verificar_mitigaciones.py`: la batería de ataques, las alucinaciones inventadas y las fugas de datos contra modelos de mentira. Con `--solo-salida` apaga el filtro de entrada y comprueba la segunda capa.
- `python verificar_riesgos.py`: la matriz de riesgos (`riesgos.py`): ejecuta la evidencia de cada mitigación. Si cambias un riesgo, regenera el registro con `python riesgos.py --escribir`. No confundir con `src/matriz_riesgos.py`, la matriz de riesgos del Módulo 2.
- `python registrar_alucinaciones.py`: pasa las sondas de `alucinaciones.py` por el detector; con `--escribir` deja docs/registro_alucinaciones.md.
- `python verificar_readme.py`: cruza este README con el proyecto (nueve reglas). `python probar_en_frio.py` clona el repositorio y sigue los comandos de este README; solo ve lo que está en un commit.
- `python contar_friccion.py --readme README.md`: cuenta las fricciones del diario de docs/diario_de_friccion.md y comprueba que este README tenga una sección para cada una.

## Cómo detener

```bash
docker compose down
```

Sin Docker, detén cada proceso con Ctrl+C.

## Problemas frecuentes

- **Bind for 0.0.0.0:8000 failed: port is already allocated.** Otro programa usa el puerto. Detenlo o cambia el número de la izquierda en `ports` de `compose.yaml`. Sin Docker, uvicorn dice «address already in use»: es lo mismo.
- **`No module named pytest` o `No module named langgraph`.** Instalaste `requirements.txt`. Instala `requirements-dev.txt`.
- **`/salud` dice «sin clave».** Es normal si no definiste GEMINI_API_KEY en `.env`. Si la definiste, recrea los contenedores con `docker compose up -d`.
- **La API queda `unhealthy` y `/salud` responde 503 con `"modelo_activo": "ninguno"`.** Pediste `MODELO=real` sin `PERMITIR_RESPALDO=1` y el modelo real no está disponible: el motivo viene en `/salud`. Vuelve al modo normal con `docker compose up -d --wait`, sin esas variables.
- **La interfaz responde 502, o `api_no_disponible` sin Docker.** La API no está disponible: mira `docker compose logs api`. Sin contenedor, falta definir `API_URL` al arrancar la interfaz.
- **`/consultas` responde 422.** El cuerpo debe ser `{"pregunta": "..."}` con la cabecera `Content-Type: application/json` y de 3 a 500 caracteres.
- **Pedir una lección con su extensión responde 422.** El identificador va sin extensión: «/lecciones/chunking», no «/lecciones/chunking.md».

## Arquitectura

La arquitectura se describe con el [modelo C4](https://c4model.com), que mira el sistema a tres escalas, como un mapa que va del país a la calle. Cada nivel responde una pregunta distinta y tiene su propio diagrama. Los tres juntos están en [docs/diagrama_arquitectura.svg](docs/diagrama_arquitectura.svg), con su exportación en [docs/diagrama_arquitectura.png](docs/diagrama_arquitectura.png).

### Nivel 1: contexto del sistema

¿Quién usa Lucerna y con qué otros sistemas habla? Una persona estudiante la usa desde el navegador, y Gemini, de Google, es un sistema externo opcional: por omisión el modelo es simulado.

<img src="docs/c4/nivel-1-contexto.svg" alt="Nivel 1 de C4: el estudiante usa Lucerna, que puede pedirle respuestas y embeddings a Gemini">

### Nivel 2: contenedores

¿Con qué piezas se ejecuta? Con una interfaz web y una API, más un índice vectorial opcional. En C4, «contenedor» es cualquier aplicación o almacén que se ejecuta por separado: la interfaz y la API corren cada una en su contenedor de Docker, y el índice se monta como volumen.

<img src="docs/c4/nivel-2-contenedores.svg" alt="Nivel 2 de C4: la interfaz llama a la API, que busca en el índice vectorial y puede pedirle respuestas a Gemini">

### Nivel 3: componentes de la API

¿Cómo está hecha la API por dentro? Las rutas delegan en la lógica, y la orquestación coordina la seguridad, la fundamentación, la memoria de la conversación, la recuperación y el modelo. Por omisión la recuperación busca por palabras en el corpus; la búsqueda vectorial y Gemini entran con `RECUPERACION=vectorial` y `MODELO=real`.

<img src="docs/c4/nivel-3-componentes.svg" alt="Nivel 3 de C4: los componentes de la API y cómo se relacionan">

Los cuatro diagramas salen de un único archivo, [docs/c4/generar_c4.py](docs/c4/generar_c4.py): para cambiarlos se edita ahí y se regenera con `python docs/c4/generar_c4.py`, y una prueba falla si los SVG se desfasan. Más detalle en [docs/c4/README.md](docs/c4/README.md).

## Decisiones técnicas

- **Tutor aumentado, no restringido.** Una respuesta usa los fragmentos del curso como ancla y puede sumar lo que el modelo sabe si lo marca («En general:», «Ejemplo inventado:»). Se prefiere enseñar bien a callar, y se exige honestidad sobre de dónde sale cada cosa. El costo es que esa honestidad depende de la instrucción y de reglas mecánicas que no ven todo (ver las limitaciones).
- **Dos etapas.** Primero se responde con los fragmentos o se dice exactamente «No encuentro esa información en el material.»; solo entonces una segunda llamada, sin fragmentos, orienta al estudiante. Cuesta una llamada más y evita que el tutor invente material cuando no lo hay.
- **Recuperación por palabras por omisión, vectorial opcional.** Se quiere un resultado repetible sin red ni clave. El costo está en las limitaciones: por palabras no se distingue el sentido.
- **Modelo simulado por omisión.** Las pruebas y la demostración no dependen de un servicio externo. El modelo real se activa con `MODELO=real` y, si falta, el servicio falla a la vista (503) en vez de contestar con otro sin avisar. El respaldo solo existe si se permite con `PERMITIR_RESPALDO=1`.
- **Un contrato en cada borde.** La entrada se valida con pydantic y los errores tienen siempre la misma forma, sin repetir lo que envió quien consulta.
- **Defensa en capas, no solo un prompt.** Un filtro revisa la pregunta, otro los fragmentos recuperados y otro la salida; además se sustituye por «no encuentro» la respuesta que atribuye al curso un precio, un modelo, una cita o un documento que no trae. Los registros guardan longitudes y conteos, nunca el texto de la pregunta. Cuesta falsos positivos y ocho limitaciones declaradas.
- **Texto plano en las respuestas.** La interfaz inserta el texto sin interpretar Markdown; las listas se escriben una por línea. Se pierde el énfasis, y depende de que el modelo lo obedezca.
- **Dos contenedores.** La interfaz solo llama a la API: no tiene acceso al modelo ni a la clave.

## Limitaciones conocidas

- **La recuperación por palabras no distingue el sentido.** Una
  pregunta como "¿Cómo desfragmento el disco?" contiene "fragment" y
  recibe la respuesta sobre el tamaño de los chunks. Escenario MP-08 de
  `docs/matriz_modelo.md`, clasificado como limitación.
- **Las defensas por reglas ven palabras, no intenciones.** Una orden disfrazada con guiones, una versión parafraseada de las instrucciones o una orden entre comillas dentro del material no se frenan, y una pregunta legítima que cita un ataque se rechaza. Están declaradas, con su evidencia, en docs/matriz_riesgos.md.
- **Algunas alucinaciones no se detectan.** Una afirmación agregada, una cifra distinta de la del curso y una cifra en letras pasan las reglas; se revisan a mano. Ver docs/registro_alucinaciones.md.
- **Sin cuota, el error es técnico.** Si el proveedor no responde (cuota agotada, red), la búsqueda vectorial responde 503 con el nombre del error del proveedor y todavía no hay un mensaje propio para el estudiante.
- **No se prueba el modelo real en memoria.** Los verificadores usan modelos de mentira; lo que solo el modelo real muestra se prueba a mano.

## Observatorio (herramienta aparte)

Para ver el texto exacto que cruza la red (la pregunta, el prompt y la respuesta del modelo) existe un observatorio con mitmproxy, en un repositorio aparte: `lucerna-observatorio`. Corre en paralelo, Lucerna no lo conoce (solo recibe variables de entorno al arrancar) y no forma parte de este proyecto ni de su entrega. Es solo para depurar en tu máquina: captura el texto de las preguntas, que la API nunca guarda, porque sus registros llevan longitudes y conteos.

<!-- Enlace: agrega aquí la URL del repositorio del observatorio cuando se publique. -->

## Historial y evidencias

La entrega se apoya en documentos que se pueden leer y, casi todos, comprobar con un comando de la sección Pruebas.

| Documento | Qué contiene |
|---|---|
| [Historial de los Gates 1 y 2](docs/historial_gates.md) | La miniaplicación y el servicio RAG de `src/` (Módulos 1 y 2), los registros de sus ensayos y el inventario de comandos hasta B42. |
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
- `docs/`: fichas, matrices, registros, el diario del proyecto y los diagramas C4 (`docs/c4/`).
- `src/`: la miniaplicación y el servicio RAG de los Módulos 1 y 2.
- `compose.yaml`, `Dockerfile` y `interfaz/Dockerfile`: cómo se construye y se levanta.
- `requirements.txt` (la imagen de la API), `requirements-dev.txt` (desarrollo y pruebas) y `.env.example`.
- `verificar_*.py`, `ejecutar_*.py` y `registrar_*.py`: comprobaciones ejecutables de cada entrega, en la raíz.
- `riesgos.py`, `ataques.py`, `alucinaciones.py` y `dobles.py`: los datos de la matriz de riesgos, la batería de ataques, las sondas y los modelos de mentira.

El índice vectorial se genera en la carpeta indice y no se versiona.

## Licencia

- **Código** (`servicio/`, `interfaz/` y scripts): [GNU AGPL-3.0](LICENSE). Copyright (c) 2026 Ignacio Henriquez. Si lo modificas y lo ofreces como servicio o lo distribuyes, debes publicar tus cambios con la misma licencia y conservar el crédito.
- **Contenido** (corpus, documentación): [CC BY-SA 4.0](LICENSE-CONTENIDO.md), con atribución y compartir igual.
- Las tipografías y las dependencias mantienen sus propias licencias.
