---
id: que-es-rag
titulo: "Qué es RAG y qué vas a construir"
orden: 1
modulo: fundamentos
resumen: "RAG (generación aumentada por recuperación) hace que un modelo responda con fragmentos que se buscan en tus documentos y que cita, en vez de recordar de memoria. Sirve cuando la información cambia y hay que mostrar la fuente; el ajuste fino cambia el estilo, no enseña datos. El curso construye Consulta Aromos con LangChain, Chroma, memoria y un agente."
palabras: [que es rag, retrieval, aumentada, fine-tuning, ajuste fino, peft, personalizacion]
---

Un modelo de lenguaje responde con lo que aprendió en el entrenamiento. Si le preguntas por el reglamento de una biblioteca de barrio, no lo conoce: inventará algo que suena razonable. **RAG** (*retrieval-augmented generation*, generación aumentada por recuperación) resuelve eso en tres movimientos: buscar en tus documentos los fragmentos que tocan la pregunta, entregárselos al modelo junto con la pregunta y pedirle que conteste solo con ellos, **citando** de qué fragmento salió cada dato.

Es un examen a libro abierto: el modelo no necesita saberse el reglamento, necesita leer bien la página correcta. Tiene tres ventajas prácticas: el reglamento cambia y basta editar un archivo, la respuesta trae su fuente y cualquiera puede verificarla, y los datos no viajan dentro de un modelo reentrenado.

## Las piezas de un RAG

```text
documentos ─► trozos ─► embeddings ─► índice vectorial        (se hace una vez)
                                          │
pregunta ─► búsqueda ─► mejores trozos ───┘
                              │
              prompt (instrucciones + trozos + pregunta) ─► modelo ─► respuesta con citas
```

- **Trozos** (*chunks*): el texto se parte en fragmentos pequeños y con sentido, porque se recupera por fragmento, no por documento entero.
- **Embeddings**: cada trozo se convierte en una lista de números, un vector, que representa su significado. Textos parecidos quedan cerca.
- **Índice vectorial**: guarda los vectores y encuentra los más cercanos a la pregunta. Aquí será Chroma.
- **Recuperador** (*retriever*): dada una pregunta, devuelve los trozos más cercanos, o ninguno si nada se parece lo bastante. Ese «ninguno» es lo que permite decir «el reglamento no dice nada sobre eso».
- **Cadena** (*chain*): la receta que une los pasos. LangChain la expresa como piezas que se conectan con `|`.

## Cuándo conviene ajuste fino en vez de recuperar documentos

La regla corta: para datos que cambian y deben citarse, RAG (recuperar documentos); para cambiar el estilo, el formato o una tarea del modelo, ajuste fino. El **ajuste fino** (*fine-tuning*) reentrena el modelo con ejemplos y sirve para cambiar su estilo, su formato de salida o una tarea concreta. No es buen camino para enseñarle datos que cambian: queda caro de actualizar, no dice de dónde sacó cada cosa y puede olvidar lo anterior. La **personalización por prompt** (instrucciones y ejemplos en cada llamada; no es lo mismo que el *prompt tuning*, que entrena unos pocos parámetros) es lo más barato y alcanza para muchos casos de tono y formato.

| Necesito… | Uso |
|---|---|
| Que responda con datos que cambian y mostrar la fuente | RAG |
| Que escriba siempre con un formato o estilo propio | Prompt, y ajuste fino si el prompt no alcanza |
| Que ejecute acciones (calcular, consultar un sistema) | Un agente con herramientas |
| Que recuerde lo hablado antes | Memoria de conversación |

Un sistema real mezcla varias. Consulta Aromos usa RAG para el reglamento, memoria para las preguntas de seguimiento y un agente para calcular y condonar multas.

## Qué vas a construir

**Consulta Aromos**: un asistente que responde preguntas sobre el reglamento de la Biblioteca Los Aromos (ficticia) y siempre dice de qué sección sacó la respuesta. Lo construyes en un solo proyecto, lección a lección:

1. **El modelo** (lecciones 3 y 4): un cliente de Gemini con LangChain, con reintentos, límite de tiempo, control de costo y de presupuesto.
2. **Los datos** (5 a 7): el reglamento en Markdown, partido en trozos, vectorizado y guardado en Chroma.
3. **La respuesta** (8 a 12): recuperar con umbral, un prompt con salida estructurada y citas validadas, una cadena con enrutamiento y errores por paso, memoria de conversación y un agente con herramientas.
4. **El servicio** (13 y 14): una API con FastAPI y su contenedor Docker.
5. **Calidad** (15 a 18): pruebas sin red, evaluación con métricas, observabilidad (trazas, latencia y costo) y seguridad.

Las tecnologías son las de hoy: **LangChain 1.x** para modelo, prompts, cadenas y agentes; **LangGraph** para la memoria y la supervisión humana; **Chroma** como índice; **Gemini** como proveedor; **FastAPI**, **pytest**, **Docker** y **uv**.

## Cómo seguir el curso

Cada lección termina con «En el proyecto»: los archivos que quedan creados y un comando con su salida esperada. Si lo que ves difiere, detente ahí, porque lo siguiente se apoya en eso. Los valores que cambian entre corridas (tiempos, conteos de tokens, ids) se avisan en cada lección. Necesitas Python 3.12, `uv`, `git`, Docker y una clave de la API de Gemini.

## En el proyecto

Todavía no hay código. Comprueba tus herramientas:

```bash
python3 --version
uv --version
git --version
docker --version
```

Salida esperada, con versiones iguales o superiores: Python 3.12 o más, `uv` 0.13 o más, y `git` y `docker` instalados. Crea tu clave en Google AI Studio y déjala a mano para la lección 2.
