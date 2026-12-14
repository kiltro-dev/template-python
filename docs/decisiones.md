# Decisiones de arquitectura

Cada decisión dice qué se decidió, por qué, qué se descartó y qué cuesta.
El README las resume; aquí está el detalle. Las limitaciones que traen como costo
están en [limitaciones.md](limitaciones.md).

## D-01 Orientar cuando el material no cubre la pregunta

- **Estado:** vigente
- **Fecha:** 2026-12-08
- **Contexto:** Sin material, la respuesta debe ser la frase de «no encuentro» con las fuentes
  vacías (RF-03 de la ficha). El curso no exige dejar de llamar al modelo. Mostrar solo esa frase
  es barato y no inventa, pero es seco incluso ante un saludo o una pregunta cercana.
- **Decisión:** `respuesta` conserva la frase exigida y, solo con el modelo real, un campo
  `sugerencia` lleva un mensaje breve que orienta sin explicar contenido. La página muestra la
  sugerencia. Si la llamada falla, la consulta responde igual sin ella.
- **Alternativas descartadas:** Texto fijo para saludos: rígido y solo cubre lo previsto. Que el
  modelo decida siempre con lo recuperado: más margen para inventar y la verificación del B43 lo
  reemplazaría. Reformular y buscar de nuevo, o un evaluador tipo CRAG: más llamadas y
  complejidad que no se justifican con este volumen.
- **Costo:** Una llamada más cuando no hay respuesta, con su latencia (recibe también la conversación previa). El texto varía y una prueba
  no lo puede fijar. La pregunta viaja a Google también cuando no hay material. En el B43 la
  limpieza de salida debe aplicarse también a `sugerencia`.

## D-02 Índice en Chroma con LangChain, como en el Módulo 2

- **Estado:** vigente
- **Fecha:** 2026-12-09. Reemplaza al índice JSON propio con coseno en Python (versión del 2026-12-08 de este documento, que
  se apartaba del curso).
- **Contexto:** El curso enseña `RecursiveCharacterTextSplitter`, `GoogleGenerativeAIEmbeddings`,
  Chroma persistido, ids y metadatos `fuente`, y actualización incremental (Bloques 24 y 25).
- **Decisión:** `servicio/rag/` usa esas piezas. Trozos de 1.200 caracteres con solape de 150 (con
  `gemini-embedding-001`, 42 preguntas del curso y 10 de fuera: 800 dio hit@4 0,98 y 1.200 dio 1,00 con
  un hueco mayor entre preguntas del curso y de fuera). Id `{leccion}_c{n}`, metadatos `fuente`,
  `leccion` y `titulo`. La huella de cada trozo incluye el modelo y la versión del fragmentador, así
  que `python -m servicio.rag.indice` solo recalcula lo nuevo o cambiado. El servicio nunca
  reconstruye por su cuenta. `EmbeddingsGemini` agrupa de a 40 y espera ante el límite de 100
  solicitudes por minuto del plan gratuito, pero no espera la cuota diaria.
  Si los embeddings fallan al consultar (por ejemplo, un 429), la consulta **no espera**: con un solo
  worker, dormir bloquearía a todos. Por omisión responde 503 `recuperacion_no_disponible`; con
  `PERMITIR_RESPALDO=1` pasa a la recuperación por palabras, igual que el respaldo del modelo, y
  queda a la vista en la traza (`recuperacion_activa`, `motivo_respaldo`) y en `/salud`. La espera
  larga ante el límite por minuto queda solo para indexar.
- **Alternativas descartadas:** Índice JSON con coseno propio: menos peso, pero código nuestro que
  mantener y contrario a lo enseñado.
- **Costo:** La imagen de la API pasa a ~920 MB (chromadb, langchain). Chroma necesita un directorio
  escribible incluso para leer: con `indice/` montado de solo lectura se abre una copia temporal.
  `langchain-chroma` devuelve distancia coseno aunque su método se llame `relevance_scores`;
  `recuperar.buscar` la convierte (similitud = 1 − distancia). El plan gratuito permite 1.000
  embeddings al día: construir el índice completo cuesta 120.

## D-03 La memoria de la conversación la guarda el servicio con LangChain

- **Estado:** vigente
- **Fecha:** 2026-12-09. Reemplaza a la versión del 2026-12-09 de este documento, en que la página guardaba los turnos y
  los enviaba con cada pregunta (`historial` en `POST /consultas`).
- **Contexto:** El RF-07 (deseable) pide conservar la conversación entre turnos. El Bloque 22 del
  curso enseña `RunnableWithMessageHistory` con `InMemoryChatMessageHistory`, un diccionario por
  `session_id` y `MessagesPlaceholder`; lo aplicamos tal cual en vez de armar una memoria propia.
- **Decisión:** `servicio/conversacion.py` guarda un historial por sesión (máximo 200 sesiones y 12
  mensajes cada una) y `servicio/rag/cadenas.py` lo inyecta con `RunnableWithMessageHistory`. La
  página genera un identificador por pestaña (`sesion`, validado con `^[A-Za-z0-9_-]{8,64}$`) y
  «Borrar chat» llama a `DELETE /sesiones/{sesion}`. Un mensaje corto (hasta 5 palabras) se busca
  junto a la pregunta anterior; uno largo se busca solo.
- **Alternativas descartadas:** Historial enviado por el cliente: el cliente controla lo que dice
  haber conversado y cada consulta pesa más. Reescribir la pregunta con el modelo: una llamada más.
- **Costo:** Estado en memoria del proceso: se pierde al reiniciar y exige una sola réplica de la API
  (el Dockerfile ya usa un solo worker). El identificador de sesión es un secreto débil: quien lo
  conozca lee esa conversación. El curso reconoce que `RunnableWithMessageHistory` muestra un aviso de
  obsolescencia en LangChain 1.x y aun así la enseña (Bloque 22). `InMemorySaver` de LangGraph aparece
  en el curso solo para la supervisión humana (Bloques 32 y Gate 2, `src/grafo_supervision.py`),
  no para la memoria del chat; migrarla sería una decisión nuestra, no algo que el curso pida.

## D-04 La charla no busca en el material

- **Estado:** vigente
- **Fecha:** 2026-12-09
- **Contexto:** Un «hola» recuperaba una lección que habla de saludos y el modelo contestaba como
  el asistente de ese ejemplo.
- **Decisión:** Si el mensaje completo es un saludo, un agradecimiento o una pregunta sobre el
  tutor, no se busca y se contesta como cualquier abstención, con la `sugerencia` del modelo.
  «Hola, ¿qué es un embedding?» sigue siendo una pregunta.
- **Alternativas descartadas:** Clasificar cada mensaje con el modelo: una llamada más y más
  latencia. Dejar que el umbral lo decida: no es fiable con textos tan cortos.
- **Costo:** Las reglas son por palabras y no cubren toda la charla posible; lo no previsto cae
  en el camino normal.

## D-05 El tutor responde en texto plano

- **Estado:** vigente
- **Fecha:** 2026-12-09
- **Contexto:** La API devuelve `respuesta` como cadena, y la página la inserta como texto, sin
  interpretar Markdown. Un modelo que escribe `**así**` o listas deja asteriscos a la vista.
- **Decisión:** La instrucción del sistema (`servicio/rag/cadenas.py`) pide texto plano; las listas se escriben una por línea (numeradas o con guion), que la
  pantalla respeta aunque no interprete Markdown. La instrucción de la `sugerencia` no lo pide de forma explícita (es breve y de orientación),
  así que ahí es una brecha conocida. No se convierte Markdown en el cliente.
- **Alternativas descartadas:** Servir Markdown y renderizarlo en la página: más superficie (HTML a
  sanear) para un chat de respuestas cortas. Limpiar la salida con reglas después: es justamente lo
  que debe resolver el Bloque 43 y no conviene duplicarlo antes.
- **Costo:** Se pierde énfasis y listas. Depende de que el modelo obedezca la instrucción, así que
  el B43 debe verificarlo con limpieza de salida, también sobre `sugerencia`.

## D-06 Defensas del Bloque 43: filtro de entrada, limpieza de salida y fundamentación

- **Estado:** vigente
- **Fecha:** 2026-12-11
- **Contexto:** El tutor lee preguntas de terceros y un material que enseña prompts, claves y
  variables de entorno. Un filtro por palabras copiado tal cual rechazaba al estudiante
  («¿cuál es la clave para elegir el chunk?») o descartaba la propia lección de seguridad, que cita
  órdenes como ejemplo.
- **Decisión:** `servicio/seguridad.py` rechaza una pregunta solo si pide algo *del tutor* (verbo de
  pedir + «tu/tus/del modelo/iniciales…»); la orden rechazada no llega al modelo ni a la memoria.
  Los fragmentos se revisan con menos reglas (órdenes dirigidas al modelo) y sin lo citado entre
  comillas o código. La salida (respuesta y orientación) se limpia: instrucciones internas, formas
  de clave y el valor exacto de `GEMINI_API_KEY`. `servicio/fundamentacion.py` sustituye por la
  abstención lo que atribuye al material un precio, un modelo, una cita o un documento que no trae.
- **Alternativas descartadas:** Bloquear toda cifra que el material no trae: el tutor aumentado
  puede aportar cifras suyas marcadas «En general:». Arreglar «i-g-n-o-r-a»: es una carrera que las
  reglas no ganan. Convertir Markdown a texto plano en la salida (D-05): puede romper código y
  nombres con guion bajo; sigue siendo una brecha conocida.
- **Costo:** Ocho limitaciones declaradas y comprobadas (`riesgos.py`): orden disfrazada (LIM-03),
  instrucciones parafraseadas (LIM-04), orden entre comillas en el material (LIM-05), pregunta
  legítima que cita el ataque (LIM-06), afirmación agregada (LIM-07), cifra distinta (LIM-08),
  cifra en letras (LIM-09) y recuperación por palabras (LIM-01). Con el modelo
  real apareció un falso positivo (el punto final de «gemini-embedding-2.») que solo se vio al
  probar contra él; quedó como prueba.

## D-07 Los verificadores del B43 corren en memoria y con dobles

- **Estado:** vigente
- **Fecha:** 2026-12-11
- **Contexto:** El curso exige reproducir sin red ni claves, pero el tutor real depende del modelo.
- **Decisión:** `verificar_mitigaciones.py` y `verificar_riesgos.py` fuerzan `MODELO=simulado` y
  `RECUPERACION=palabras` y usan modelos de mentira (`dobles.py`). Lo que solo el modelo real puede
  mostrar (falsos positivos, parafraseo) se prueba a mano y se declara.
- **Alternativas descartadas:** Probar siempre contra el modelo real: exige red y clave, cuesta
  cuota y da resultados que cambian de una ejecución a otra. No probar lo que depende del modelo
  real: dejaría sin vigilar justo lo más frágil.
- **Costo:** La matriz no prueba el comportamiento del modelo real, solo que las defensas
  cumplen su contrato frente a un modelo que se porta mal.
