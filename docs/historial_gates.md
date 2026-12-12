# Historial de los Gates 1 y 2 y del inventario hasta B42

Este documento reúne, tal como estaban en el README, la evidencia y las instrucciones
de las entregas anteriores: la miniaplicación y el servicio RAG de la carpeta `src/`
(Módulos 1 y 2), los registros de sus ensayos y el inventario de comandos hasta B42.
No es la guía para poner en marcha Lucerna: eso está en el [README](../README.md).

> **Especialización en Desarrollo con IA Generativa (Accenture) — Gate 1 aprobado · Módulo 2 en curso**
>
> Miniaplicación que envía preguntas a la API de Gemini vía REST y devuelve la respuesta. El proyecto incluye además el cálculo del costo real por petición, manejo de errores, prompts de sistema, salida JSON estructurada, un banco de prompts con validación de consistencia y un cliente modular con reintento y clasificación de errores. En el Módulo 2 creció a un servicio RAG con recuperación citada, personalización fundamentada, observabilidad y gobernanza (ver Gate 2).

Este repositorio es el proyecto único del programa: nace como esta miniaplicación (Módulo 1) y crece hasta la aplicación generativa completa del Gate 3 (Módulo 2: LangChain, agentes y RAG · Módulo 3: FastAPI, Docker y QA).

---

## Requisitos de los scripts de src/

- Python 3.12+ · Git · una API key de [Google AI Studio](https://aistudio.google.com/apikey) para los scripts de los Gates 1 y 2 (carpeta `src/`)

Para levantar el servicio con contenedores no hace falta nada de esta parte: sigue [Cómo arrancar con Docker Compose](../README.md#cómo-arrancar), que tiene sus propios requisitos y donde la clave es opcional.

## Instalación de los scripts de src/

```bash
git clone https://github.com/kiltro-dev/template-python.git
cd template-python

python3 -m venv venv
source venv/bin/activate          # Windows: .\venv\Scripts\Activate.ps1

pip install -r requirements-dev.txt   # entorno local: ejecución + pruebas
cp .env.example .env              # Windows: Copy-Item .env.example .env
```

Abrir `.env` y completar `GEMINI_API_KEY` con tu credencial real: los scripts de `src/` la necesitan. `.env.example` trae además `ENTORNO`, que solo lee la API de `servicio/` y tiene valor por omisión (ver [Configuración](../README.md#configuración) del despliegue). `.env` nunca se sube a Git (excluido en `.gitignore`); solo `.env.example` viaja en el repositorio.

## Ejecutar

```bash
python src/main.py
```

```
¡Conexión establecida y funcionando al 100%!
```

✅ Éxito = respuesta del modelo impresa y proceso terminado sin `Traceback` (el texto varía en cada corrida). Con red lenta puede fallar con `TimeoutError` (timeout fijo de 10 s, código Gate 1 sin reintento): reintentar.

## Ejecutar el servicio RAG (Gate 2)

```bash
python verificar_entorno.py      # si falta el índice: indexar primero
python src/indexar_corpus.py     # 9 chunks con metadata e ids → vectorstore/
python src/servicio_rag.py       # consulta punta a punta + supervisión
python -m pytest tests/test_gate2.py -v   # 4 no compensables
```

✅ Éxito = `Entorno listo`, respuesta con cita `[docN.md]`, interrupt que pausa y reanuda, `4 passed` y `Proceso terminado sin errores`.

## Estructura del repositorio (inventario hasta B42)

```
├── src/
│   ├── consumir_gemini.py     # M1: cliente REST de la API
│   ├── cliente.py             # M2: consultar_modelo con reintento y clasificación
│   ├── main.py                # punto de entrada de la miniaplicación (Gate 1)
│   ├── probar_costo.py        # pruebas de calcular_costo
│   ├── comparar_modelos.py    # medición latencia/costo/calidad (evidencia ADR)
│   ├── monolitico.py          # legado de bloques previos
│   ├── test_conexion.py       # legado de bloques previos
│   ├── pipeline_texto.py      # limpieza, tokenización, bolsa de palabras
│   ├── metricas.py            # precisión, cobertura, F1
│   ├── evaluar_cliente.py     # métricas sobre salidas reales
│   ├── cadena_tres_pasos.py   # chain LangChain clasificar→redactar→revisar
│   ├── enrutamiento.py        # clasificación + RunnableBranch + fallbacks
│   ├── agente_con_herramientas.py  # agente ReAct postventa + memoria
│   ├── agente_supervision.py  # reembolso con aprobación humana + trazas
│   ├── indexar_corpus.py      # chunking + embeddings + Chroma persistido
│   ├── recuperacion.py        # retriever + prompt dinámico con citas
│   ├── evaluacion_recuperacion.py  # P/R sobre 11 casos etiquetados
│   ├── registro_rag.py        # latencia y tokens reales por consulta (JSONL)
│   ├── dataset_tuning.py      # 12 ejemplos postventa para PEFT
│   ├── decision.py            # método de decisión RAG/full/PEFT
│   ├── logging_rag.py         # JSON + trace_id + consumo + filtro inyección
│   ├── registro_prompts.py    # versionado de prompts con huellas
│   ├── grafo_supervision.py   # interrupt/resume para desplegar prompts
│   ├── matriz_riesgos.py      # 7 riesgos puntuados con supervisión
│   └── servicio_rag.py        # Gate 2: servicio integrado punta a punta
├── servicio/                  # M3: API FastAPI de Lucerna, antes ALINEA (sin lógica en la capa HTTP)
│   ├── __init__.py
│   ├── main.py                # endpoints /salud, /consultas, /curso, /lecciones/{id}; traza por petición
│   ├── esquemas.py            # contrato Pydantic de entrada y salida
│   ├── errores.py             # formato único de errores (422, 404/405, 503, 500)
│   ├── logica.py              # delega las consultas en la cadena; lecciones desde el corpus
│   ├── cadena.py              # B39: recuperar → construir_prompt → generar → empaquetar (material desde el corpus)
│   ├── contratos.py           # B39: guardias de contrato entre componentes (Pydantic)
│   ├── respaldo.py            # B41: elige el modelo (real = Gemini); respaldo solo con PERMITIR_RESPALDO=1
│   ├── config.py              # configuración leída del entorno (clave, MODELO, RECUPERACION, carpetas, k, umbral)
│   ├── corpus.py              # fuente única de verdad: carga y valida corpus/<curso>/ (Pydantic estricto)
│   ├── observabilidad.py      # una línea JSON por petición: trace_id, latencias, tokens y costo, sin texto
│   └── rag/                   # LangChain: cadenas, embeddings, fragmentar, indice (Chroma), recuperar, evaluar
├── corpus/con-fuente/         # el curso "Con Fuente": 18 lecciones .md, curso.yaml, evaluacion.jsonl
├── indice/                    # índice vectorial generado (python -m servicio.rag.indice; no se versiona)
├── interfaz/                  # M3: lector del curso con chat que cita; llama a la API por red interna
│   ├── main.py                # página armada en el servidor + /preguntar, /leccion, /curso
│   ├── plantilla.html
│   ├── static/                # lucerna.css, lucerna.js, ícono y fuentes (OFL)
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .dockerignore
├── prompts/                   # banco de 5 prompts + validación de consistencia
├── docs/                      # corpus.md (fuente de verdad y RAG), arquitectura, decisiones, ficha, límites, evidencias, bitácora de ajustes, registro de ejecución, respaldos, matrices de pruebas
├── tests/                     # suite pytest (257 sin red + 4 Gate 2 con API real)
│   └── parciales/             # B39-B42: 65 pruebas (componentes y ejecutor de la matriz) y 3 omitidas (modelo real), sin red, clave ni Docker
├── vectorstore/               # índice Chroma (generado, no se versiona)
├── resultados_evaluacion.txt  # P 0.364 / R 1.000 (Bloque 27)
├── registros_latencia_costo.jsonl  # corridas instrumentadas (Bloque 28)
├── trazas_agente.jsonl        # trazas del agente supervisado (Bloque 23)
├── revision_manual.py         # rúbrica cualitativa sobre muestra (Bloque 17)
├── revision_manual.json       # veredictos de la revisión manual
├── resultados_metricas.json   # P/C/F1 sobre salidas reales (Bloque 16)
├── verificar_entorno.py       # chequeo pre-corrida del Gate 2
├── rubrica_gate2.py           # rúbrica del Gate 2: promedio ponderado + autoevaluación
├── crear_ficha.py             # B33: esqueleto de la ficha de diseño funcional
├── verificar_ficha.py         # B33: reglas de las secciones 1 a 3 de la ficha
├── presupuesto_alcance.py     # B33: pedido vs presupuesto de horas
├── ficha_datos.py             # B34: lee la ficha como datos
├── resumen_ficha.py           # B34: hechos objetivos de la ficha
├── verificar_ficha_completa.py  # B34: coherencia de las 5 secciones + revisión
├── verificar_fastapi.py       # B35: chequeo de entorno de FastAPI
├── verificar_servicio.py      # B35: DOC-1/2 y criterios de aceptación contra la app
├── datos_tema.py              # B36: único lugar con datos del tema para las pruebas
├── casos.py                   # B36: tabla de 14 casos válidos e inválidos
├── cliente_externo.py         # B36: corre la tabla contra el servicio en marcha
├── registrar_pruebas.py       # B36: cobertura + ejecución + registro de pruebas
├── Dockerfile                 # B37: imagen de la API
├── .dockerignore              # B37: lo que no entra al contexto de construcción
├── verificar_dockerfile.py    # B37: 7 reglas de un Dockerfile
├── verificar_imagen.py        # B37: 6 comprobaciones contra el contenedor
├── compose.yaml               # B38: API + interfaz
├── buscar_secretos.py         # B38: secretos en repositorio e imagen
├── verificar_stack.py         # B38: levanta, comprueba y apaga la composición
├── verificar_entrega.py       # B38: comprobaciones de la entrega
├── diagnostico.py             # B39: ejecuta la cadena paso a paso y muestra cada salida
├── verificar_defectos.py      # B39: mete un defecto en una copia y dice si una prueba lo ve
├── verificar_parciales.py     # B39: 5 reglas del plan de pruebas parciales
├── escenarios.py              # B40: 14 escenarios de extremo a extremo (7 categorías)
├── ejecutar_escenarios.py     # B40: los corre por la interfaz (o la API) y compara
├── verificar_ejecucion.py     # B40: 5 comprobaciones EJE de la ejecución y la bitácora
├── registrar_ejecucion.py     # B41: escribe la zona automática de docs/registro_ejecucion.md
├── verificar_registro.py      # B41: 6 comprobaciones REG del registro (sin levantar la solución)
├── matriz_modelo.py           # B42: caso modelo, 9 escenarios (8 de 9: MP-08 es una limitación declarada)
├── matriz_pruebas.py          # B42: Matriz de Pruebas, 8 escenarios válidos, inválidos y de borde
├── ejecutar_matriz.py         # B42: corre una matriz en memoria (o por red) y escribe su registro
├── mirar.py                   # B42: muestra la respuesta a una petición, sin red
├── verificar_matriz.py        # B42: 6 comprobaciones MAT de la matriz y su registro
├── requirements.txt           # dependencias de la imagen de la API
├── requirements-dev.txt       # entorno local: ejecución + pruebas
├── README.md
├── .env.example
└── .gitignore
```

## Comandos disponibles

Desde la raíz del repositorio, con el entorno virtual activo:

| Comando | Qué hace | Evidencia | Gate |
| :--- | :--- | :--- | :--- |
| `python src/main.py` | Miniaplicación: pregunta → respuesta | consola | 1 |
| `python src/cliente.py` | Ensayo de rate limit: 10 consultas seguidas con reintento y costo | consola | 1 |
| `python src/probar_costo.py` | Pruebas de `calcular_costo` (datos sintéticos + petición real) | consola | 1 |
| `python src/comparar_modelos.py` | Latencia, costo y calidad de 2 modelos | `docs/tarea_modulo1_bloque9/comparativa_modelos.json` | 1 |
| `python prompts/test_consistencia.py` | Banco de prompts, 3 repeticiones c/u | `prompts/registro_resultados.json` | 1 |
| `python src/indexar_corpus.py` | Indexa 9 chunks con metadata e ids | `vectorstore/` | 2 |
| `python src/recuperacion.py` | 2 preguntas → longitudes + citas (sin texto crudo) | consola | 2 |
| `python src/evaluacion_recuperacion.py` | P/R sobre 11 casos | `resultados_evaluacion.txt` | 2 |
| `python src/registro_rag.py` | 3 consultas instrumentadas | `registros_latencia_costo.jsonl` | 2 |
| `python src/dataset_tuning.py` | 12 ejemplos + balance + validación | consola | 2 |
| `python src/decision.py` | Puntaje RAG/full/PEFT del caso propio | `docs/decision_personalizacion.md` | 2 |
| `python src/logging_rag.py` | Demo traza + filtro + consumo | consola (JSON) | 2 |
| `python src/registro_prompts.py` | 2 versiones + diff | consola | 2 |
| `python src/grafo_supervision.py` | Interrupt: approve + reject | consola | 2 |
| `python src/matriz_riesgos.py` | 7 riesgos puntuados | consola | 2 |
| `python verificar_entorno.py` | Chequeo pre-corrida Gate 2 | consola, exit 0/1 | 2 |
| `python src/servicio_rag.py` | Servicio integrado + supervisión | consola | 2 |
| `python -m pytest tests/ -v` | Suite: 257 sin red (modelo real) + 4 Gate 2 (API real, carga `.env`) | consola | 1–3 |
| `python -m pytest tests/parciales -q` | 65 pruebas (componentes y ejecutor de la matriz) y 3 omitidas: el contrato del modelo real, que corre solo con clave (sin red, clave ni Docker) | consola | 3 |
| `python crear_ficha.py` | Genera esqueleto de la ficha (no sobrescribe) | `docs/ficha_diseno_funcional.md` | 3 |
| `python verificar_ficha.py` | Reglas de ficha 1–3 | consola, exit 0/1 | 3 |
| `python presupuesto_alcance.py` | Pedido vs presupuesto con tu lista | consola | 3 |
| `python resumen_ficha.py` | Hechos objetivos de la ficha | consola | 3 |
| `python verificar_ficha_completa.py` | Coherencia 5 secciones + revisión | consola, exit 0/1 | 3 |
| `python verificar_fastapi.py` | Chequeo de entorno U3.2 | consola | 3 |
| `python verificar_servicio.py` | DOC-1/2 + CA-01/02/03 contra la app | consola, exit 0/1 | 3 |
| `uvicorn servicio.main:app --reload` | Sirve la API en :8000 | `/docs` | 3 |
| `python verificar_dockerfile.py [Dockerfile]` | 7 reglas del Dockerfile (sin construir); DF-6 lee el `.dockerignore` de su carpeta. Interfaz: `interfaz/Dockerfile` | consola, exit 0/1 | 3 |
| `python verificar_imagen.py lucerna/api:0.3` | 6 checks contra contenedor real | consola, exit 0/1 | 3 |
| `python buscar_secretos.py [imagen]` | 5 checks de secretos en repo e imagen (ej. lucerna/api:0.3) | consola, exit 0/1 | 3 |
| `docker compose up -d --build` | Levanta API + interfaz | contenedores healthy | 3 |
| `python verificar_stack.py` | 7 checks del stack + apaga limpio | consola, exit 0/1 | 3 |
| `python verificar_entrega.py` | 7 checks de entrega B38 | consola, exit 0/1 | 3 |
| `python diagnostico.py [pregunta]` | La cadena paso a paso: forma de cada salida o el paso que falla | consola, exit 0/1 | 3 |
| `python verificar_defectos.py ARCHIVO "ACTUAL" "NUEVO" PRUEBA` | Defecto en una copia: DETECTADO / NO DETECTADO (comandos en `docs/pruebas_parciales.md`) | consola, exit 0/1/2 | 3 |
| `python verificar_parciales.py` | 5 reglas PAR del plan de pruebas parciales | consola, exit 0/1 | 3 |
| `python -m servicio.rag.indice [--comprobar]` | Fragmenta el corpus, lo embebe con Gemini y actualiza el índice de Chroma de forma incremental (o dice si está al día) | `indice/con-fuente/` (Chroma) | 3 |
| `python -m servicio.rag.evaluar [--modo vectorial] [--calibrar]` | hit@k, recall@k, precisión, MRR y abstención sobre `corpus/con-fuente/evaluacion.jsonl` | consola | 3 |
| `python ejecutar_escenarios.py [--destino interfaz\|api] [--dos-veces]` | 14 escenarios de extremo a extremo contra la composición en marcha | consola, exit 0/1 | 3 |
| `python verificar_ejecucion.py` | 5 comprobaciones EJE: escenarios, bitácora, código igual al de los contenedores, cumplimiento y repetición | consola, exit 0/1 | 3 |
| `python registrar_ejecucion.py` | Corre escenarios y pruebas con la composición en marcha; pregunta a `/salud` qué modelo atiende | `docs/registro_ejecucion.md` (solo la zona automática) | 3 |
| `python verificar_registro.py` | 6 comprobaciones REG: estructura, secciones manuales, commit vigente, cifras, respaldo declarado y sin secretos | consola, exit 0/1 | 3 |
| `python ejecutar_matriz.py [--matriz matriz_modelo] [--escribir]` | Corre la Matriz de Pruebas en memoria, sin red ni servicio; con `--url` y `--url-interfaz`, contra la composición | `docs/matriz_pruebas.md` (con `--escribir`) | 3 |
| `python mirar.py MÉTODO RUTA ['{json}']` | Estado y cuerpo de una petición a la API, en memoria | consola | 3 |
| `python verificar_matriz.py` | 6 comprobaciones MAT: estructura, esperado claro, trazabilidad con la ficha, registro vigente, fallas clasificadas y sin 5xx | consola, exit 0/1 | 3 |

## El módulo (`src/consumir_gemini.py`)

Cliente REST con funciones separadas y su propio manejo de errores: `armar_peticion` (arma la petición, acepta `system_instruction` y `response_schema`), `enviar_peticion` (envía, clasifica el error y expone el detalle real de la API), `extraer_texto` (camino texto), `calcular_costo` (camino costo, desde `usageMetadata`), `parsear_respuesta_json` (camino JSON) y `obtener_dato_de_prueba` (orquesta el flujo principal). Cada consumidor usa el subconjunto que necesita: la miniaplicación usa el flujo texto; los scripts usan costo y JSON.

**Clasificación de errores (Módulo 2):** `enviar_peticion` distingue lo que no se resuelve reintentando (`ValueError`: credencial inválida o sin permiso) de lo que es temporal (`TimeoutError`: límite de uso, falla del proveedor o de red).

## El cliente modular (`src/cliente.py`)

Punto de entrada único `consultar_modelo(pregunta, system_instruction="", modelo="gemini-3.5-flash-lite")`: arma la petición, la envuelve en `con_reintento` (3 intentos, backoff exponencial con tope de 30 s y jitter cuando el error es temporal), registra el costo de cada operación con `registrar_costo` (entrada y salida por separado con los precios del modelo, acumulado de sesión), extrae el texto y traduce los reintentos agotados a un `RuntimeError` con mensaje claro. El `ValueError` de credencial se propaga sin reintentar.

## Documentación y evidencias

- 🏗️ **[Diagrama de arquitectura](tarea_modulo1_bloque8/diagrama_arquitectura.png)** — flujo completo, credenciales, errores y cálculo de costo
- ⚖️ **[Decisión de modelo](tarea_modulo1_bloque9/cambio-decision-modelo.md)** — `gemini-3.5-flash-lite` por defecto desde el 2026-11-02 (reemplaza a la [decisión original](tarea_modulo1_bloque9/decision-arquitectura.md) de `gemini-2.5-flash`), con datos reales de costo, latencia, calidad y disponibilidad
- 🧩 **[Banco de prompts](../prompts/README.md)** — 5 prompts, consistencia 3/3 medida contra la API
- 🤖 **[Límites de autonomía del agente](limites_autonomia_agente.md)** — riesgos por herramienta, aprobación humana y revisión de trazas
- 🎯 **[Decisión de personalización](decision_personalizacion.md)** — RAG 2-1-0 sobre el caso propio, con evidencia y monitoreo comprometido
- 📏 **[Límites de la métrica](limites_metrica.md)** — documento de límites del pipeline de evaluación

## Seguridad

```bash
git ls-files | grep .env         # debe listar solo .env.example
git log --all --oneline -- .env  # no debe devolver nada
```

## Registro del ensayo limpio Gate 1

- **Fecha:** 2026-10-22
- **Método:** clonado del repositorio remoto a una carpeta limpia, entorno virtual nuevo desde cero, instalación únicamente desde `requirements.txt`, y ejecución siguiendo los pasos de este README
- **Encontrado:** sin hallazgos
- **Resultados:**
  - entorno virtual nuevo: solo `pip 24.0` antes de instalar (Python 3.12.3) — sin librerías heredadas
  - `pip install -r requirements.txt`: 26 paquetes instalados sin errores
  - `python src/main.py`: respuesta del modelo, proceso terminado sin errores
  - seguridad en la copia clonada: `git status` no lista `.env` · `git ls-files | grep .env` solo `.env.example` · `git log --all -- .env` sin resultados (la credencial nunca se commiteó)
- **Corregido:** —

## Registro del ensayo de rate limit (Bloque 13)

- **Fecha:** 2026-10-26 · **Modelo:** `gemini-3.6-flash` (cupos más bajos que el modelo por defecto; elegido a propósito para provocar el límite)
- **Peticiones enviadas:** 10 (bucle de `python src/cliente.py`, sin esperas entre llamadas)
- **Petición donde apareció el primer 429:** la número 2 (Respuesta 1) — reintento exitoso
- **Esperas observadas:** 2.2s · 2.0s → 4.1s · 2.0s → 4.4s · 2.0s → 4.0s · 2.0s — crecimiento exponencial con jitter (2 → 4), correcto
- **Costo total del ensayo:** `$0.001223 USD` — registrado solo en las 8 peticiones que completaron
- **Resultado:** 8/10 con éxito (2 de ellas tras reintentar); 2 agotaron los 3 intentos y terminaron en `RuntimeError` con mensaje claro. Las peticiones fallidas no registraron costo. Se observó además un 429 real en vivo con backoff funcionando (esperas 2 → 4 s).

## Registro del ensayo del pipeline (Bloque 15)

- **Fecha:** 2026-10-30 · **Modelo:** `gemini-2.5-flash` (por defecto)
- **Comando:** `python src/pipeline_texto.py` (3 consultas reales contra referencias propias, con registro impreso del antes y el después)
- **Resultado por caso:** Caso 1 ("¿Qué es Python?") crudo 85.7% → procesado 100.0% (1 reintento; respuesta de 782 tokens de salida); Caso 2 (capital de Chile) 50.0% → 100.0%; Caso 3 (color del cielo) 75.0% → 100.0%
- **Costo total del ensayo:** `$0.002679 USD` — solo éxitos, como en el Bloque 13
- **Pruebas:** `python -m pytest tests/ -v` → 13 passed en ~0.1 s (11 del cliente modular + 2 del pipeline). Rápida porque todo es mock: nada toca la red.

## Pruebas unitarias (Bloque 14)

- **Qué cubre:** `tests/test_cliente.py`, 11 pruebas con mocks sobre el cliente modular — 5 de `enviar_peticion` (401/403 → `ValueError`, 429/503 → `TimeoutError`, éxito con `candidates`), 3 de `con_reintento` (reintenta `TimeoutError`, no toca `ValueError`, 3 intentos = 2 esperas), 1 de `registrar_costo` (entrada y salida por separado + acumulado igual) y 2 de `consultar_modelo` (`TimeoutError` agotado → `RuntimeError` claro, `ValueError` se propaga).
- **Convención de mocks:** `patch` apunta donde se usa el nombre (cliente.requests.post, cliente.time.sleep), no donde se define. `enviar_peticion` está duplicada en `src/cliente.py` para que el cliente quede autocontenido (a pedido del curso).

## Gate 2: dónde está cada dimensión

| Dimensión (peso) | Evidencia |
| :--- | :--- |
| Pipeline RAG funcional (25 %) | `src/servicio_rag.py` + `vectorstore/` (9 chunks, metadata e ids) |
| Recuperación y citación (15 %) | `src/recuperacion.py`, `src/evaluacion_recuperacion.py`, `resultados_evaluacion.txt` (P 0.364 / R 1.000) |
| Costo y latencia (10 %) | `src/registro_rag.py`, `registros_latencia_costo.jsonl` (tiempos + tokens reales) |
| Personalización (15 %) | `src/dataset_tuning.py`, `src/decision.py`, `docs/decision_personalizacion.md` |
| Observabilidad (15 %) | `src/logging_rag.py`, `src/registro_prompts.py` (huellas + diff) |
| Seguridad y gobernanza (20 %) | filtro en `src/logging_rag.py`, `src/grafo_supervision.py`, `src/matriz_riesgos.py` |

No compensables: `tests/test_gate2.py` (4 tests contra servicio y grafo reales) · `python src/servicio_rag.py` (traza + interrupt + approve) · sin PII en logs (longitudes y huellas, jamás texto crudo).

## Registro del ensayo limpio Gate 2

- **Fecha:** 2026-11-23
- **Método:** `git archive HEAD` + archivos nuevos a `/tmp/gate2-ensayo`, venv nuevo, `pip install -r requirements.txt` (122 paquetes, sin errores), `.env` con clave propia
- **Encontrado:** `verificar_entorno.py` detectó índice faltante (exit 1) → `src/indexar_corpus.py` → 9 chunks → `Entorno listo`; pregunta demo de devoluciones no la responde el corpus (el modelo admite sin citar) → se cambió a pregunta del corpus en servicio y tests
- **Resultados:** `src/servicio_rag.py` exit 0 (respuesta con `[doc0.md]`, interrupt + approve OK) · `tests/test_gate2.py` 4 passed · suite total 34 passed · `src/main.py` Gate 1 intacto
- **Corregido:** pregunta demo/test al corpus propio; `src/registro_rag.py` a huella+longitud (sin pregunta cruda); `src/decision.py` no sobrescribe el doc manual; demo de `src/recuperacion.py` sin prompt completo en consola
