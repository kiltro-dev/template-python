# El corpus: una sola fuente para la página y para el bot

Lucerna (antes ALINEA) muestra un curso y responde preguntas sobre él citando
la lección. El curso que trae es **Con Fuente**, un curso breve que enseña a
construir un RAG con un proyecto hilo conductor: un asistente del reglamento
de la Biblioteca Los Aromos, que es ficticia. Lucerna no sabe de qué trata el
curso: todo lo lee de `corpus/<curso>/`.

## Tres capas que no se mezclan

| Capa | Qué es | Dónde vive |
|---|---|---|
| Curso original | El programa que este repositorio sigue bloque a bloque | `docs/`, verificadores, `README.md` |
| Lucerna | La app: API, página lectora y bot RAG | `servicio/`, `interfaz/` |
| Con Fuente | El contenido que Lucerna sirve | `corpus/con-fuente/` |

El corpus del Módulo 2 (`src/indexar_corpus.py`, `vectorstore/`) es otro:
quedó congelado como evidencia de ese módulo y el Módulo 3 no lo usa.

## Formato

```text
corpus/con-fuente/
├── curso.yaml          # id, título, subtítulo, descripción, portada y módulos en orden
├── 01-que-es-rag.md    # NN-id.md: NN es el orden; id es la URL y la cita
├── ...
└── evaluacion.jsonl    # preguntas de prueba con las lecciones esperadas
```

Cada lección empieza con un encabezado YAML:

```yaml
---
id: chunking
titulo: "Chunking: partir texto para RAG"
orden: 6
modulo: datos
resumen: "Respuesta autosuficiente de una o dos frases."
palabras: [chunk, fragment, trozo, solapamiento]
---
```

`servicio/corpus.py` lo valida con Pydantic en modo estricto, sin campos
extra y sin conversiones. Si algo falla, el servicio no arranca y el error
nombra el archivo y el campo. Reglas:

- `id` en minúsculas con guiones, igual al nombre del archivo; `orden` entero,
  igual al prefijo `NN`. Ids y órdenes no se repiten.
- `modulo` declarado en `curso.yaml`.
- Textos entre comillas. YAML lee `id: 01` como un número, `no` como un
  booleano, y `resumen: Uso: algo` sin comillas no se puede leer.
- El cuerpo no lleva `# Título`: el título sale del encabezado. Lleva
  secciones `##`, y la última es `## En el proyecto`.

## Quién consume qué

| Consumidor | Usa | Cómo |
|---|---|---|
| `GET /curso` | `curso.yaml` y el encabezado de cada lección | Índice de la página: módulos, títulos, resúmenes |
| `GET /lecciones/{id}` | Título y cuerpo | Markdown completo (`# título` y el cuerpo) |
| Bot, modo `palabras` (por omisión) | `palabras` y `resumen` | Si la pregunta contiene una palabra clave, responde con el resumen y cita `id.md` |
| Bot, modo `vectorial` | Cuerpo, partido por secciones | Busca por significado en el índice y el modelo redacta con esos trozos |
| Evaluación | `evaluacion.jsonl` | hit@k, recall@k, precisión, MRR y acierto al abstenerse |

### Palabras clave: cuidado con las subcadenas

El modo `palabras` busca cada palabra clave dentro de la pregunta, ya en
minúsculas, sin tildes y sin puntuación. Una clave corta salta dentro de
otras palabras: `rag` dentro de "fragmento", `vector` dentro de "vectorial",
`imagen` dentro de "imágenes". Por eso las claves son raíces específicas, y
`tests/test_corpus.py` comprueba que ninguna salte con palabras frecuentes
ni con la pregunta fuera de alcance de la ficha (CA-03). La limitación
"desfragmento" activa la lección de chunking (MP-08 en `docs/matriz_modelo.md`)
se conserva a propósito: es la que la matriz declara.

## Modos de recuperación

| Variable | Valores | Por omisión |
|---|---|---|
| `RECUPERACION` | `palabras`, `vectorial` | `palabras` (sin red, determinista) |
| `MODELO` | `simulado`, `real` | `simulado` |
| `MODELO_GENERACION` | id de Gemini | `gemini-3.5-flash-lite` |
| `MODELOS_RESPALDO` | ids de Gemini separados por coma | `gemini-3.1-flash-lite,gemini-3-flash-preview` |
| `MODELO_EMBEDDING` | id de Gemini | `models/gemini-embedding-001` (3072 dimensiones) |
| `TOP_K`, `UMBRAL` | entero y similitud mínima | `4` y el valor calibrado en `servicio/config.py` |
| `CORPUS_DIR`, `INDICE_DIR` | carpetas | `corpus/con-fuente`, `indice/` |

Las pruebas, los verificadores del curso y la demo del Gate 3 usan los
valores por omisión, así que corren sin red ni clave. El modo real es
`RECUPERACION=vectorial MODELO=real` con `GEMINI_API_KEY` definida.

## El índice vectorial

```bash
python -m servicio.rag.indice              # fragmenta, embebe y actualiza indice/con-fuente (Chroma)
python -m servicio.rag.indice --comprobar  # dice si está al día
```

- Fragmentación (`RecursiveCharacterTextSplitter`, 1.200/150): cada trozo lleva antepuesto el título de
  su lección y un id estable `leccion_cN`; los metadatos son `fuente`, `leccion` y `titulo`.
- Es incremental: cada trozo tiene una huella (texto, versión del fragmentador, modelo). Solo se
  embeben los nuevos o cambiados y se borran los que ya no existen. Si el índice no coincide con el
  corpus, `/salud` responde 503 con el motivo y las consultas 503 `recuperacion_no_disponible`.
  El servicio nunca lo reconstruye por su cuenta: cuesta llamadas y necesita la clave.
- En contenedores, `indice/` se monta de solo lectura (`compose.yaml`); no va en la imagen ni en git.
- Búsqueda: `GoogleGenerativeAIEmbeddings` para la pregunta y Chroma (coseno) para los trozos.
- Plan gratuito: 100 embeddings por minuto y 1.000 al día. Si se agota el día, las consultas
  vectoriales responden 503 hasta que se renueve.

## Evaluación

```bash
python -m servicio.rag.evaluar                         # modo palabras: sin red
python -m servicio.rag.evaluar --modo vectorial        # necesita índice y clave
python -m servicio.rag.evaluar --modo vectorial --calibrar   # sugiere UMBRAL
```

Se evalúa a nivel de lección comparando ids, sin el modelo que redacta. La
fidelidad de la respuesta (si lo que dice el modelo está en los trozos) se
revisa a mano o con un juez LLM a demanda; no corre en las pruebas.

Medido el 2026-12-09, con el curso rehecho en 18 lecciones (Chroma, `gemini-embedding-001`, trozos de 1200, umbral 0,66), con las 43 preguntas de `evaluacion.jsonl` (35 del curso, 8 fuera):

| Modo | hit@4 | recall@4 | precisión@4 | MRR | abstención fuera del curso |
|---|---|---|---|---|---|
| palabras | 0.57 | 0.56 | 0.56 | 0.56 | 1.00 |
| vectorial | 1.00 | 0.97 | 0.82 | 0.94 | 1.00 |

Examen a ciegas (`evaluacion_ciega.jsonl`, 2026-12-09): 15 preguntas, 12 coloquiales escritas por
un agente antes de leer las lecciones; el umbral no se ajustó con ellas, y 3 de seguimiento
(`previa`: el mensaje anterior) tomadas de una conversación real, que miden la búsqueda con la regla de
la conversación. Vectorial: 13 de 13 del curso (hit@4 1,00) y 2 de 2 abstenciones. Las 12 originales:
10 de 10 y 2 de 2; en modo palabras, 2 de 10 y 2 de 2. Es una muestra pequeña.

## Cuando no hay respuesta y la conversación

La `respuesta` es la frase de «no encuentro», sin fuentes. Con el modelo real se agrega
`sugerencia`: la respuesta conversacional que muestra la página (un saludo, una orientación).
El servicio guarda la conversación por sesión con la memoria de LangChain del Bloque 22: la página manda
un identificador (`sesion`) y `DELETE /sesiones/{sesion}` la borra. Ver las decisiones D-01 a D-04 de las decisiones de arquitectura.

## Trazas

Cada línea lleva `camino`: `respuesta`, `sin_material`, `abstencion_modelo` o `charla`. 

Cada petición a la API deja una línea JSON en stdout con: `trace_id` (el de la
cabecera `X-Request-ID` que propaga la interfaz, o uno nuevo), la plantilla
de la ruta, el estado, la latencia total y por etapa (`recuperar`,
`embed_consulta`, `buscar`, `generar`), el modo, el modelo activo, las
fuentes, las similitudes y, en modo real, los tokens y el costo estimado con
la tabla fechada de `servicio/observabilidad.py`. Nunca registra la pregunta,
la respuesta ni el texto de los trozos. La página muestra los primeros 8
caracteres del `trace_id` bajo cada respuesta, para buscarla en los registros.

## Cambiar o agregar contenido

1. Edita o crea `corpus/<curso>/NN-id.md` con su encabezado.
2. `python -m pytest -q tests/test_corpus.py` valida el formato, las palabras
   clave y los criterios de la ficha.
3. Agrega preguntas a `evaluacion.jsonl` y corre `python -m servicio.rag.evaluar`.
4. Si usas el modo vectorial, reconstruye el índice: el manifiesto ya
   detectó que el corpus cambió.

Otro curso: crea `corpus/<otro>/` con el mismo formato y define `CORPUS_DIR`.
