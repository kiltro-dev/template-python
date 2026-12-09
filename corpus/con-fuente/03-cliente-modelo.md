---
id: cliente-modelo
titulo: "El modelo con LangChain: reintentos, timeouts y límite de ritmo"
orden: 3
modulo: modelo
resumen: "ChatGoogleGenerativeAI de LangChain conecta el proyecto con Gemini. Cada llamada puede fallar por red, saturación o límites; el timeout acota la espera, max_retries repite lo transitorio con espera creciente y un limitador de ritmo evita agotar la cuota. La respuesta es un AIMessage con el texto y el uso de tokens."
palabras: [reintent, backoff, rate limit, timeout, "429", chatgooglegenerativeai, limitador]
---

Una llamada a un modelo cruza internet hacia un servicio compartido. Puede tardar, rechazarte por exceso de pedidos o fallar un instante y funcionar al siguiente. El resto del proyecto debe poder contar con una llamada que se comporta bien ante eso. LangChain ya trae la mayor parte; tu trabajo es configurarla con criterio y entender qué hace.

## El modelo de chat

LangChain llama **modelo de chat** a cualquier objeto que recibe mensajes y devuelve un mensaje. El de Gemini es `ChatGoogleGenerativeAI`. Crea `src/consulta_aromos/modelo.py`:

```python
"""El modelo de chat de Consulta Aromos, con reintentos y timeout."""
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import ChatGoogleGenerativeAI

from consulta_aromos.config import Config

# Una llamada por segundo como máximo: así un bucle o una ráfaga no agota la cuota por minuto.
LIMITADOR = InMemoryRateLimiter(requests_per_second=1, max_bucket_size=1)


def crear_modelo(cfg: Config) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=cfg.modelo_generacion,
        api_key=cfg.api_key,
        timeout=cfg.timeout_segundos,
        max_retries=cfg.reintentos,
        rate_limiter=LIMITADOR,
    )
```

La función recibe un `Config` en vez de leer el entorno: así las pruebas le pasan otro. No se fija `temperature`: los modelos `gemini-3.x` usan valores de muestreo fijos y LangChain avisa que lo ignorarían.

## Lo que devuelve una llamada

```python
from consulta_aromos.config import cargar_config
from consulta_aromos.modelo import crear_modelo

respuesta = crear_modelo(cargar_config()).invoke("Responde solo con la palabra: hola")
print(type(respuesta).__name__, repr(respuesta.text))
print(respuesta.usage_metadata)
```

`invoke` es el verbo común de todas las piezas de LangChain: recibe una entrada y devuelve una salida. Aquí devuelve un `AIMessage`: su `.text` es el texto (el `.content` puede ser una lista de bloques, por eso se usa `.text`), `.usage_metadata` trae los tokens que gastó la llamada (`input_tokens`, `output_tokens`, `total_tokens`) y `.response_metadata` el nombre del modelo que contestó. Los tokens y las mayúsculas del texto varían entre corridas; el resto debe verse así:

```text
AIMessage 'hola'
{'input_tokens': 9, 'output_tokens': 1, 'total_tokens': 10, 'input_token_details': {'cache_read': 0}}
```

## Timeout: no esperar para siempre

Sin límite, una conexión colgada deja tu programa esperando indefinidamente. `timeout` fija cuántos segundos se espera una respuesta antes de dar la llamada por fallida. 20 segundos es holgado para una respuesta corta y evita que un usuario mire una pantalla congelada. Si lo bajas demasiado, cortarás respuestas legítimas de un modelo cargado.

## Reintentos: lo transitorio se repite, lo demás no

`max_retries` repite la llamada cuando el fallo suele ser pasajero: un timeout, una saturación del servicio (503) o un límite por minuto (429). Entre intentos espera cada vez más (**backoff exponencial**: 1 s, 2 s, 4 s…, con algo de azar para que muchos clientes no reintenten a la vez). Lo que no tiene arreglo no se reintenta: una clave inválida o una petición mal formada fallan de inmediato, porque repetirlas solo gasta tiempo. Pruébalo con una clave falsa:

```bash
env GEMINI_API_KEY=clave-falsa uv run python -c "
from consulta_aromos.config import cargar_config
from consulta_aromos.modelo import crear_modelo
crear_modelo(cargar_config()).invoke('hola')"
```

Falla enseguida con un error que contiene `INVALID_ARGUMENT` y el código 400, sin esperas.

El mecanismo, sin red, se ve en cualquier pieza de LangChain con `.with_retry`, que sirve para cualquier paso de una cadena, no solo para el modelo:

```python
from langchain_core.runnables import RunnableLambda

intentos = []


def inestable(texto: str) -> str:
    intentos.append(texto)
    if len(intentos) < 3:
        raise TimeoutError("el servicio no contestó")
    return f"respuesta a {texto!r}"


paso = RunnableLambda(inestable).with_retry(
    retry_if_exception_type=(TimeoutError,), stop_after_attempt=3, wait_exponential_jitter=False
)
print(paso.invoke("hola"), "tras", len(intentos), "intentos")
```

```text
respuesta a 'hola' tras 3 intentos
```

El tercer intento tuvo éxito; con `stop_after_attempt=2` habría terminado con el `TimeoutError`. Reintentar solo `TimeoutError` (y no cualquier `Exception`) es el punto: repetir un error de lógica no lo arregla.

## Límite de ritmo: no pasarte de la cuota

El plan gratuito de Gemini admite una cantidad limitada de pedidos por minuto; al pasarte, el servicio responde 429. Los reintentos lo absorben, pero conviene no provocarlo: `InMemoryRateLimiter` espacia las llamadas **antes** de enviarlas. Con `requests_per_second=1`, tres llamadas seguidas toman al menos dos segundos. Es un límite por proceso, en memoria: si algún día corres varias copias del servicio, cada una tendrá el suyo. Los embeddings del índice tienen su propio límite por minuto, que la lección 7 explica.

## En el proyecto

Queda creado `src/consulta_aromos/modelo.py`. Ojo: desde aquí y hasta la lección 14, cada ejemplo con clave llama de verdad al modelo y gasta cuota; en la lección 15 aprenderás a probar el código sin red y sin gastar, con un modelo falso. Comprueba una llamada real, que requiere tu clave y red:

```bash
uv run python -c "
from consulta_aromos.config import cargar_config
from consulta_aromos.modelo import crear_modelo
r = crear_modelo(cargar_config()).invoke('Responde solo con la palabra: hola')
print(type(r).__name__, repr(r.text.strip().lower()), r.response_metadata['model_name'])"
```

Salida esperada:

```text
AIMessage 'hola' gemini-3.5-flash-lite
```

Si ves un `ResourceWarning` de un socket sin cerrar al terminar una llamada fallida, es del cliente HTTP y puedes ignorarlo. Guarda las pruebas de estos bloques como scripts en la raíz del proyecto (por ejemplo `prueba.py`, con `uv run python prueba.py`): `load_dotenv()` busca el `.env` desde la carpeta del script.
