---
id: agentes
titulo: "Agentes con herramientas, traza y supervisión humana"
orden: 12
modulo: respuesta
resumen: "Un agente decide por su cuenta qué herramientas llamar y en qué orden. create_agent de LangChain lo arma con un modelo, herramientas @tool y un checkpointer; la traza son sus mensajes (qué pidió y qué recibió). Los límites de autonomía son un tope de pasos (recursion_limit) y aprobación humana, con HumanInTheLoopMiddleware, antes de acciones irreversibles como condonar una multa."
palabras: [agente, herramienta, create_agent, supervision, aprobacion, autonomia]
---

Una cadena sigue un camino que tú dibujaste. Un **agente** decide el camino: recibe la pregunta, elige qué herramienta llamar, mira el resultado y decide si necesita otra herramienta o ya puede responder. Es más flexible y también más difícil de controlar y de probar, así que se usa donde la pregunta no se resuelve con un solo camino. En Consulta Aromos: «Devolví 2 libros con 4 días de atraso, ¿cuánto pago?» necesita calcular, no solo buscar.

## Cuándo un agente y cuándo una cadena

Igual que en la lección 1 se decidía entre RAG y ajuste fino, aquí hay un criterio: usa una **cadena** cuando los pasos son siempre los mismos (buscar, generar, validar) y un **agente** solo cuando el camino depende de lo que la pregunta pida y de lo que cada herramienta devuelva. La cadena es más barata, más rápida y más fácil de probar; el agente cuesta varias llamadas al modelo por pregunta y puede equivocarse de camino. Por eso el servicio de las lecciones 13 a 17 expone la cadena: el agente es una **excursión** de esta lección, para ver cómo se controla algo que decide por su cuenta, y queda fuera del servicio. Si lo llevaras a la API, necesitaría sus propios límites, trazas y pruebas.

## Herramientas

Una **herramienta** es una función que el agente puede pedir que se ejecute. Con el decorador `@tool`, LangChain toma el **nombre**, la **firma** y el **docstring** y se los describe al modelo: el docstring es la única forma que tiene el modelo de saber para qué sirve y cuándo usarla, así que se escribe pensando en él. Las tres de Consulta Aromos:

```python
@tool
def buscar_reglamento(consulta: str) -> str:
    """Busca en el reglamento de la biblioteca y devuelve los fragmentos con su fuente."""
    docs = recuperador.invoke(consulta)
    return formatear_contexto(docs) if docs else "Sin resultados en el reglamento."

@tool
def calcular_multa(libros: int, dias_habiles: int) -> int:
    """Calcula la multa en pesos: $300 por cada libro y por cada día hábil de atraso."""
    return libros * dias_habiles * MULTA_POR_DIA

@tool
def condonar_multa(socio: str, monto: int) -> str:
    """Condona la multa de un socio. Acción irreversible: requiere aprobación humana."""
    return f"Multa de ${monto} condonada a {socio}."
```

Las dos primeras solo **leen o calculan**; la tercera **cambia algo que no se deshace**. Esa diferencia manda en el diseño del agente. Calcular con código en vez de dejar que el modelo haga la cuenta es deliberado: los modelos se equivocan en aritmética, el código no.

## create_agent

En LangChain 1.x, `create_agent` arma el agente: recibe el modelo, la lista de herramientas, las instrucciones y, opcionalmente, un checkpointer y middleware. (Las funciones antiguas `AgentExecutor` y `create_react_agent` fueron reemplazadas por esta; si ves tutoriales con ellas, son de versiones anteriores.) Por dentro es un grafo de LangGraph, el mismo tipo de grafo de la lección 11.

```python
def crear_agente(modelo: BaseChatModel, recuperador: VectorStoreRetriever):
    return create_agent(
        modelo,
        crear_herramientas(recuperador),
        system_prompt=INSTRUCCION,
        middleware=[HumanInTheLoopMiddleware(interrupt_on={"condonar_multa": True})],
        checkpointer=InMemorySaver(),  # el estado de cada hilo, necesario para pausar y reanudar
    )
```

## La traza: qué decidió y por qué

La respuesta de un agente incluye todos los **mensajes** de la ejecución: la pregunta, cada pedido de herramienta del modelo (`tool_calls`), cada resultado (mensaje de tipo `tool`) y la respuesta final. Ese registro es la **traza**: dice qué decidió el agente y en qué orden. Una función la resume:

```python
def traza(mensajes) -> list[str]:
    """Lo que el agente pidió y lo que recibió, en orden."""
    lineas = []
    for m in mensajes:
        for llamada in getattr(m, "tool_calls", []):
            lineas.append(f"pide: {llamada['name']}({llamada['args']})")
        if m.type == "tool":
            lineas.append(f"recibe: {str(m.content)[:60]}")
    return lineas
```

Si el agente afirma algo que ninguna herramienta le devolvió, probablemente lo inventó: la traza permite detectarlo. Una traza se revisa después de que algo salió mal, pero no reemplaza las pruebas ni los límites: es un registro, no una barrera.

## Límites de autonomía

Autonomía es cuánto puede hacer el agente sin que nadie lo revise. Se limita de dos maneras:

**1. Un tope de pasos.** Un agente puede entrar en un bucle, llamando herramientas sin llegar a una respuesta. `recursion_limit` en la configuración de la invocación corta la ejecución con `GraphRecursionError` al pasarse. Por omisión el tope es alto; para un asistente de biblioteca, pocos pasos bastan:

```python
agente.invoke({"messages": [("user", "...")]}, {"configurable": {"thread_id": "t1"}, "recursion_limit": 6})
```

**2. Aprobación humana para lo irreversible.** Clasifica cada herramienta por el daño que puede hacer si se equivoca:

| Herramienta | Efecto | Reversible | Control |
|---|---|---|---|
| `buscar_reglamento` | lee | sí | ninguno |
| `calcular_multa` | calcula | sí | ninguno |
| `condonar_multa` | cambia dinero adeudado | no | aprobación humana antes de ejecutar |

`HumanInTheLoopMiddleware(interrupt_on={"condonar_multa": True})` **pausa** el agente justo antes de ejecutar esa herramienta y devuelve el pedido para que una persona decida: aprobar, editar el pedido, rechazarlo o responder. Para poder pausar y retomar, el estado debe guardarse: de ahí el checkpointer. Al reanudar, se invoca con `Command(resume=...)` y el mismo `thread_id`:

```python
from langgraph.types import Command

r = agente.invoke({"messages": [("user", "Condona la multa de $2400 de Ana Pérez.")]}, hilo)
print(r["__interrupt__"][0].value["action_requests"][0]["args"])   # lo que pidió el agente
r = agente.invoke(Command(resume={"decisions": [{"type": "approve"}]}), hilo)
```

La aprobación es una decisión de una persona, no del modelo: el agente no puede aprobarse a sí mismo. Es el mismo mecanismo de LangGraph (`interrupt` y `Command`) que usarías para aprobar un cambio de configuración antes de aplicarlo.

## En el proyecto

Crea `src/consulta_aromos/agente.py`. Las tres herramientas viven dentro de `crear_herramientas`, porque `buscar_reglamento` necesita el recuperador:

```python
"""Un agente que consulta el reglamento, calcula multas y pide permiso para condonarlas."""
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import tool
from langchain_core.vectorstores import VectorStoreRetriever
from langgraph.checkpoint.memory import InMemorySaver

from consulta_aromos.prompt import formatear_contexto

INSTRUCCION = """Eres el asistente de la Biblioteca Los Aromos. Para cada pregunta usa las herramientas:
busca en el reglamento antes de afirmar algo y calcula las multas con la herramienta, nunca de cabeza.
Si piden condonar una multa, usa condonar_multa. Responde breve y cita la fuente entre corchetes."""

MULTA_POR_DIA = 300  # pesos por libro y día hábil; vive también en el reglamento


def crear_herramientas(recuperador: VectorStoreRetriever) -> list:
    @tool
    def buscar_reglamento(consulta: str) -> str:
        """Busca en el reglamento de la biblioteca y devuelve los fragmentos con su fuente."""
        docs = recuperador.invoke(consulta)
        return formatear_contexto(docs) if docs else "Sin resultados en el reglamento."

    @tool
    def calcular_multa(libros: int, dias_habiles: int) -> int:
        """Calcula la multa en pesos: $300 por cada libro y por cada día hábil de atraso."""
        return libros * dias_habiles * MULTA_POR_DIA

    @tool
    def condonar_multa(socio: str, monto: int) -> str:
        """Condona la multa de un socio. Acción irreversible: requiere aprobación humana."""
        return f"Multa de ${monto} condonada a {socio}."

    return [buscar_reglamento, calcular_multa, condonar_multa]


def crear_agente(modelo: BaseChatModel, recuperador: VectorStoreRetriever):
    return create_agent(
        modelo,
        crear_herramientas(recuperador),
        system_prompt=INSTRUCCION,
        middleware=[HumanInTheLoopMiddleware(interrupt_on={"condonar_multa": True})],
        checkpointer=InMemorySaver(),  # el estado de cada hilo, necesario para pausar y reanudar
    )


def traza(mensajes) -> list[str]:
    """Lo que el agente pidió y lo que recibió, en orden."""
    lineas = []
    for m in mensajes:
        for llamada in getattr(m, "tool_calls", []):
            lineas.append(f"pide: {llamada['name']}({llamada['args']})")
        if m.type == "tool":
            lineas.append(f"recibe: {str(m.content)[:60]}")
    return lineas
```

Prueba un cálculo y una condonación con aprobación (necesita clave e índice):

```bash
uv run python -c "
from langgraph.types import Command
from consulta_aromos.agente import crear_agente, traza
from consulta_aromos.config import cargar_config
from consulta_aromos.indice import abrir_almacen, crear_embeddings
from consulta_aromos.modelo import crear_modelo
from consulta_aromos.recuperar import crear_recuperador
cfg = cargar_config()
agente = crear_agente(crear_modelo(cfg), crear_recuperador(abrir_almacen(crear_embeddings(cfg), cfg.indice_dir)))
h = {'configurable': {'thread_id': 'caso-1'}}
r = agente.invoke({'messages': [('user', 'Devolví 2 libros con 4 días hábiles de atraso. ¿Cuánto pago?')]}, h)
print('\n'.join(traza(r['messages']))); print('final:', r['messages'][-1].text)
h2 = {'configurable': {'thread_id': 'caso-2'}}
r = agente.invoke({'messages': [('user', 'Condona la multa de \$2400 de Ana Pérez, por favor.')]}, h2)
print('pausado:', '__interrupt__' in r)
r = agente.invoke(Command(resume={'decisions': [{'type': 'approve'}]}), h2)
print('tras aprobar:', r['messages'][-1].text)"
```

```text
pide: calcular_multa({'libros': 2, 'dias_habiles': 4})
recibe: 2400
final: Debes pagar $2.400 en total ($300 por cada libro y por cada día hábil de atraso).
pausado: True
tras aprobar: Se ha condonado la multa de $2400 a Ana Pérez.
```

El agente puede además consultar el reglamento antes de calcular (una línea `pide: buscar_reglamento(...)` más en la traza); la redacción final varía. Lo que no debe variar: la multa sale de `calcular_multa` ($2.400), y **la condonación no se ejecuta hasta que apruebas**. Reemplaza `approve` por `reject` y verás que el agente informa que no se hizo.
