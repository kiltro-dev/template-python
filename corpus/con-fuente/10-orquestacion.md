---
id: orquestacion
titulo: "Orquestación: una cadena con enrutamiento y errores por paso"
orden: 10
modulo: respuesta
resumen: "Una cadena de LangChain une pasos con el operador | : cada paso es un Runnable con invoke. RunnablePassthrough.assign agrega datos a la entrada, RunnableBranch enruta según la entrada (un saludo no consulta el reglamento; sin trozos no se llama al modelo) y un envoltorio por paso convierte cualquier fallo en un ErrorPaso que dice dónde falló. Todo se prueba sin red."
palabras: [orquestacion, cadena, langchain, enrutamiento, lcel, runnable]
---

Ya tienes las piezas: recuperador, prompt y modelo. La **orquestación** decide en qué orden se usan y qué pasa cuando algo no sale como se esperaba. LangChain la expresa con el **LCEL** (*LangChain Expression Language*): cada pieza es un **Runnable**, un objeto con `invoke(entrada)` que devuelve una salida, y se conectan con `|` para que la salida de una sea la entrada de la siguiente.

## Unir pasos con |

```python
cadena = PLANTILLA | modelo.with_structured_output(Respuesta)
```

Eso ya es una cadena de dos pasos. El recuperador, el prompt y el modelo son todos Runnables, así que se pueden encadenar, y todos comparten los mismos verbos: `invoke` (una entrada), `batch` (varias) y `stream` (salida a medida que llega). Una función suelta, envuelta en `RunnableLambda`, también es un paso.

El flujo de Consulta Aromos no es una línea recta. Tiene decisiones:

```text
pregunta ─► ¿es un saludo? ── sí ─► bienvenida
              │ no
              ▼
           recuperar trozos ─► ¿hay alguno? ── no ─► «el reglamento no dice nada»
                                  │ sí
                                  ▼
                       prompt ─► modelo ─► validar citas ─► respuesta
```

## Enrutar con RunnableBranch

`RunnableBranch` recibe pares (condición, camino) y un camino por defecto: ejecuta el primero cuya condición se cumple. Es el **enrutamiento condicional**: la entrada decide el camino. Dos desvíos le ahorran trabajo y dinero al sistema:

- **Un saludo** («hola», «gracias») no necesita buscar ni llamar al modelo: responde la bienvenida. Se detecta sin tildes ni signos para no depender de cómo lo escriban: es la misma **normalización** (pasar a minúsculas, quitar tildes y signos) que usó el slug de la lección 6, y volverás a verla cada vez que compares texto escrito por personas.
- **Sin trozos** sobre el umbral, la respuesta es la abstención. El modelo ni se entera.

## Datos que se acumulan: RunnablePassthrough.assign

Los pasos de esta cadena pasan **diccionarios**. `RunnablePassthrough.assign(docs=...)` conserva todo lo que ya traía la entrada y le agrega la clave `docs`, calculada por el paso indicado. Así el prompt recibe `pregunta` y `contexto`, y la validación final recibe `docs` y la `respuesta` para comparar las citas.

## Errores por paso

Si algo falla dentro de una cadena larga, el error llega desnudo («`GoogleGenerativeAIError`») sin decir **en qué paso**. Quien opera el servicio necesita saber si falló la búsqueda o el modelo, para saber si mirar la clave de embeddings, la cuota de generación o el índice. Un envoltorio lo resuelve: atrapa cualquier excepción del paso y la relanza como `ErrorPaso`, con el nombre del paso y el tipo de causa, sin copiar datos de la persona en el mensaje.

```python
class ErrorPaso(Exception):
    """Falló un paso de la cadena; dice cuál, sin copiar datos de la persona."""

    def __init__(self, paso: str, causa: Exception):
        super().__init__(f"falló el paso «{paso}»: {type(causa).__name__}")
        self.paso = paso


def en_paso(nombre: str, paso: Runnable) -> Runnable:
    def correr(entrada, config):
        try:
            return paso.invoke(entrada, config)
        except Exception as error:
            raise ErrorPaso(nombre, error) from error
    return RunnableLambda(correr)
```

El `from error` conserva la causa original en `__cause__` para depurar. Para lo transitorio, `.with_retry()` (lección 3) se puede aplicar al paso; para tener una alternativa cuando un paso falla, existe `.with_fallbacks([otro_runnable])`.

## La cadena completa

Crea `src/consulta_aromos/cadena.py`:

```python
"""La cadena de Consulta Aromos: clasificar, recuperar, generar y validar."""
import unicodedata

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import Runnable, RunnableBranch, RunnableLambda, RunnablePassthrough
from langchain_core.vectorstores import VectorStoreRetriever

from consulta_aromos.prompt import PLANTILLA, SIN_RESPUESTA, Respuesta, formatear_contexto, validar_citas

BIENVENIDA = "¡Hola! Pregúntame por préstamos, multas, salas, horario o computadores."
SALUDOS = {"hola", "buenas", "buenos dias", "buenas tardes", "gracias", "chao"}
VENTANA = 6  # mensajes de la conversación que el modelo ve (3 turnos)


class ErrorPaso(Exception):
    """Falló un paso de la cadena; dice cuál, sin copiar datos de la persona."""

    def __init__(self, paso: str, causa: Exception):
        super().__init__(f"falló el paso «{paso}»: {type(causa).__name__}")
        self.paso = paso


def en_paso(nombre: str, paso: Runnable) -> Runnable:
    def correr(entrada, config):
        try:
            return paso.invoke(entrada, config)
        except Exception as error:
            raise ErrorPaso(nombre, error) from error
    return RunnableLambda(correr)


def es_saludo(pregunta: str) -> bool:
    sin_tildes = unicodedata.normalize("NFD", pregunta.lower()).encode("ascii", "ignore").decode()
    return sin_tildes.strip(" ¡!¿?.") in SALUDOS


def construir_cadena(
    modelo: BaseChatModel, recuperador: VectorStoreRetriever, reformular: Runnable | None = None
) -> Runnable:
    """Entrada: {"pregunta": str, "historial": [mensajes] (opcional)}. Salida: {"texto", "citas"}."""
    buscar = RunnableLambda(lambda e: e["pregunta"])
    if reformular is not None:  # con historial, la búsqueda usa la pregunta ya autocontenida
        buscar = RunnableBranch((lambda e: bool(e["historial"]), reformular), buscar)

    saludo = RunnableLambda(lambda e: {"texto": BIENVENIDA, "citas": []})
    sin_material = RunnableLambda(lambda e: {"texto": SIN_RESPUESTA, "citas": []})

    generar = (
        RunnablePassthrough.assign(contexto=lambda e: formatear_contexto(e["docs"]))
        | RunnablePassthrough.assign(
            respuesta=PLANTILLA | en_paso("generar", modelo.with_structured_output(Respuesta))
        )
        | RunnableLambda(lambda e: validar_citas(e["respuesta"], e["docs"]).model_dump())
    )
    consulta = RunnablePassthrough.assign(
        docs=en_paso("recuperar", buscar | recuperador)
    ) | RunnableBranch((lambda e: not e["docs"], sin_material), generar)

    recortar = RunnablePassthrough.assign(historial=lambda e: e.get("historial", [])[-VENTANA:])
    return recortar | RunnableBranch((lambda e: es_saludo(e["pregunta"]), saludo), consulta)
```

Tres detalles. `reformular` y `historial` quedan listos para la lección 11 y por ahora valen «nada» (sin historial no se reformula nada). `recortar` asegura que la clave `historial` exista y limita lo que el modelo ve a los últimos 6 mensajes: sin tope, una conversación larga crecería sin fin y con ella el costo. Y `.model_dump()` convierte la `Respuesta` en un diccionario `{"texto", "citas"}`, la forma que tienen todos los caminos de la cadena.

## En el proyecto

Queda creado `src/consulta_aromos/cadena.py`. Comprueba los cuatro caminos con tu índice real (necesita clave):

```bash
uv run python -c "
from consulta_aromos.cadena import construir_cadena
from consulta_aromos.config import cargar_config
from consulta_aromos.indice import abrir_almacen, crear_embeddings
from consulta_aromos.modelo import crear_modelo
from consulta_aromos.recuperar import crear_recuperador
cfg = cargar_config()
cadena = construir_cadena(crear_modelo(cfg), crear_recuperador(abrir_almacen(crear_embeddings(cfg), cfg.indice_dir)))
for p in ['hola', '¿Cuánto es la multa por atraso?', '¿Tienen cafetería?', 'Debo una multa, ¿me prestan un libro?']:
    print(p, '->', cadena.invoke({'pregunta': p}))"
```

La redacción exacta de las respuestas puede variar, pero los caminos deben verse así:

```text
hola -> {'texto': '¡Hola! Pregúntame por préstamos, multas, salas, horario o computadores.', 'citas': []}
¿Cuánto es la multa por atraso? -> {'texto': 'Cada libro devuelto fuera de plazo paga una multa de $300 por día hábil de atraso.', 'citas': ['multas#atraso']}
¿Tienen cafetería? -> {'texto': 'El reglamento no dice nada sobre eso. Consulta en el mesón.', 'citas': []}
Debo una multa, ¿me prestan un libro? -> {'texto': 'No se presta material a quien tenga multas impagas hasta pagarlas.', 'citas': ['multas#multas-impagas']}
```

Ahora provoca un fallo para ver el error por paso: con una clave falsa, la búsqueda (que usa embeddings) falla primero.

```bash
env GEMINI_API_KEY=clave-falsa uv run python -c "
from consulta_aromos.cadena import ErrorPaso, construir_cadena
from consulta_aromos.config import cargar_config
from consulta_aromos.indice import abrir_almacen, crear_embeddings
from consulta_aromos.modelo import crear_modelo
from consulta_aromos.recuperar import crear_recuperador
cfg = cargar_config()
cadena = construir_cadena(crear_modelo(cfg), crear_recuperador(abrir_almacen(crear_embeddings(cfg), cfg.indice_dir)))
try:
    cadena.invoke({'pregunta': '¿Cuánto es la multa por atraso?'})
except ErrorPaso as e:
    print('paso =', e.paso, '|', e)"
```

```text
paso = recuperar | falló el paso «recuperar»: GoogleGenerativeAIError
```
