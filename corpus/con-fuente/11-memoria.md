---
id: memoria
titulo: "Memoria de conversación con LangGraph"
orden: 11
modulo: respuesta
resumen: "Sin memoria, una pregunta de seguimiento como «¿y por cuántos días?» no se entiende ni se recupera. La memoria vive en el servidor: LangGraph guarda el historial de cada sesión (thread) con un checkpointer, el cliente solo envía un id de sesión validado, y la pregunta se reformula antes de buscar. RunnableWithMessageHistory está deprecado."
palabras: [memoria, historial, sesion, thread, checkpointer, langgraph, reformular]
---

Mira esta conversación:

```text
Persona: ¿Cuántos libros puedo llevar a la casa?
Asistente: Hasta 3 libros por 14 días.
Persona: ¿Y por cuántos días?
```

La segunda pregunta es clara para una persona y inútil para un buscador: «¿y por cuántos días?» no menciona libros ni préstamos, así que el recuperador no trae el trozo correcto y el asistente contestará «el reglamento no dice nada». Sin **memoria**, Consulta Aromos trata cada pregunta como la primera. Hay dos problemas distintos que resolver:

1. **El modelo debe ver los turnos anteriores** para entender a qué se refiere («y por cuántos días» → los días del préstamo).
2. **La búsqueda debe usar una pregunta autocontenida.** El recuperador no ve el historial: hay que reescribir «¿y por cuántos días?» como «¿por cuántos días se puede llevar un libro a domicilio?» antes de buscar.

## Dónde vive la memoria

La memoria vive en el **servidor**, por **sesión**. El cliente (la página web, una app) no manda el historial completo en cada pregunta: manda un identificador de sesión y el servidor recuerda. Tiene tres consecuencias:

- El id de sesión es dato de entrada no confiable: se valida con un patrón estricto (letras, números, guion y guion bajo, entre 8 y 64 caracteres). Un id como `../x` se rechaza.
- Cada sesión es un compartimento: lo que Ana conversa no aparece en la conversación de Beto. Cuidar eso es parte de la privacidad.
- Debe existir una forma de **olvidar**: borrar el historial de una sesión a pedido.

Lo que se guarda son conversaciones, y pueden contener datos personales aunque no los pidas. Por eso el historial se recorta (la cadena solo ve los últimos 6 mensajes), vive en memoria RAM y se pierde al reiniciar el servicio. Es una decisión deliberada para este proyecto; con una base de datos tendrías que decidir también cuánto se guarda y por cuánto tiempo.

## La forma vigente: persistencia de LangGraph

En muchos tutoriales verás `RunnableWithMessageHistory`, que envolvía una cadena y guardaba su historial. En LangChain 1.x está **deprecado**: al usarlo, LangChain avisa «usa la persistencia integrada de LangGraph». La forma vigente es esta: la conversación es el **estado** de un grafo, y un **checkpointer** guarda ese estado después de cada paso, separado por **thread** (hilo). Cada sesión es un thread.

Los conceptos, en pocas líneas:

- Un **grafo** (`StateGraph`) conecta **nodos** (funciones) que leen y modifican un **estado**. Aquí el estado es `MessagesState`: una lista de mensajes a la que cada nodo agrega los suyos.
- El **checkpointer** (`InMemorySaver` guarda en RAM; hay versiones para SQLite o Postgres) graba el estado de cada thread. Al invocar con el mismo `thread_id`, el estado anterior se recupera solo.
- El grafo de Consulta Aromos tiene un único nodo, `responder`, que ejecuta la cadena de la lección 10 y agrega la respuesta al historial.

## El reformulador

Resuelve el problema 2: un paso que reescribe la pregunta usando el historial. Es otra cadena pequeña: un prompt con el historial, el modelo y un parser que extrae el texto.

```python
PLANTILLA_REFORMULAR = ChatPromptTemplate.from_messages([
    ("system", "Reescribe la última pregunta para que se entienda sin leer la conversación. "
               "Devuelve solo la pregunta reescrita, sin comentarios."),
    MessagesPlaceholder("historial"),
    ("human", "{pregunta}"),
])


def crear_reformulador(modelo: BaseChatModel) -> Runnable:
    return PLANTILLA_REFORMULAR | modelo | StrOutputParser()
```

Se pasa a `construir_cadena(modelo, recuperador, reformulador)` (el parámetro `reformular` de la lección 10) y la cadena solo lo usa cuando hay historial: la primera pregunta de una sesión no cuesta una llamada extra, las siguientes sí. Es el precio de la memoria en un RAG: una llamada más al modelo por turno.

## memoria.py

```python
"""Memoria de conversación: LangGraph guarda el historial de cada sesión (thread) en el servidor."""
import re

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import Runnable
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph

SESION_VALIDA = re.compile(r"[A-Za-z0-9_-]{8,64}")

PLANTILLA_REFORMULAR = ChatPromptTemplate.from_messages([
    ("system", "Reescribe la última pregunta para que se entienda sin leer la conversación. "
               "Devuelve solo la pregunta reescrita, sin comentarios."),
    MessagesPlaceholder("historial"),
    ("human", "{pregunta}"),
])


def crear_reformulador(modelo: BaseChatModel) -> Runnable:
    return PLANTILLA_REFORMULAR | modelo | StrOutputParser()


class Memoria:
    """Un grafo de un solo nodo (la cadena) con un checkpointer: cada sesión es un hilo."""

    def __init__(self, cadena: Runnable) -> None:
        def responder(estado: MessagesState) -> dict:
            *previos, pregunta = estado["messages"]
            r = cadena.invoke({"pregunta": pregunta.text, "historial": previos})
            return {"messages": [AIMessage(r["texto"], additional_kwargs={"citas": r["citas"]})]}

        grafo = StateGraph(MessagesState)
        grafo.add_node("responder", responder)
        grafo.add_edge(START, "responder")
        grafo.add_edge("responder", END)
        self._guardian = InMemorySaver()  # vive en memoria: se pierde al reiniciar
        self._grafo = grafo.compile(checkpointer=self._guardian)

    @staticmethod
    def _hilo(sesion: str) -> dict:
        if not SESION_VALIDA.fullmatch(sesion):
            raise ValueError("sesión inválida")
        return {"configurable": {"thread_id": sesion}}

    def preguntar(self, pregunta: str, sesion: str) -> dict:
        estado = self._grafo.invoke({"messages": [("user", pregunta)]}, self._hilo(sesion))
        ultimo = estado["messages"][-1]
        return {"texto": ultimo.text, "citas": ultimo.additional_kwargs["citas"]}

    def historial(self, sesion: str) -> list:
        return self._grafo.get_state(self._hilo(sesion)).values.get("messages", [])

    def olvidar(self, sesion: str) -> None:
        self._guardian.delete_thread(self._hilo(sesion)["configurable"]["thread_id"])
```

Fíjate en cómo `responder` separa el último mensaje (la pregunta nueva) de `previos` (el historial) y lo entrega a la cadena; la respuesta vuelve al estado con sus citas dentro de `additional_kwargs`, de donde `preguntar` las recupera. El checkpointer hace el resto: el estado se carga al empezar y se guarda al terminar, sin código tuyo.

## En el proyecto

Queda creado `src/consulta_aromos/memoria.py`. Prueba una conversación de tres turnos y una segunda sesión (necesita clave e índice):

```bash
uv run python -c "
from consulta_aromos.cadena import construir_cadena
from consulta_aromos.config import cargar_config
from consulta_aromos.indice import abrir_almacen, crear_embeddings
from consulta_aromos.memoria import Memoria, crear_reformulador
from consulta_aromos.modelo import crear_modelo
from consulta_aromos.recuperar import crear_recuperador
cfg = cargar_config(); modelo = crear_modelo(cfg)
recuperador = crear_recuperador(abrir_almacen(crear_embeddings(cfg), cfg.indice_dir))
memoria = Memoria(construir_cadena(modelo, recuperador, crear_reformulador(modelo)))
for p in ['¿Cuántos libros puedo llevar a la casa?', '¿Y por cuántos días?', '¿Se puede renovar?']:
    print(p, '->', memoria.preguntar(p, 'ana-0001-demo'))
print(len(memoria.historial('ana-0001-demo')), 'mensajes guardados')
print('otra sesión:', memoria.preguntar('¿Y por cuántos días?', 'otra-0002-demo'))
memoria.olvidar('ana-0001-demo'); print('tras olvidar:', len(memoria.historial('ana-0001-demo')))"
```

La redacción varía, pero debe verse así:

```text
¿Cuántos libros puedo llevar a la casa? -> {'texto': 'Cada socio puede llevarse hasta 3 libros por 14 días, sin costo.', 'citas': ['prestamos#prestamo-a-domicilio']}
¿Y por cuántos días? -> {'texto': 'Puedes llevar los libros por 14 días.', 'citas': ['prestamos#prestamo-a-domicilio']}
¿Se puede renovar? -> {'texto': 'Cada préstamo se renueva una sola vez, por 7 días más, siempre que nadie haya reservado el libro.', 'citas': ['prestamos#renovacion']}
6 mensajes guardados
otra sesión: {'texto': 'El reglamento no dice nada sobre eso. Consulta en el mesón.', 'citas': []}
tras olvidar: 0
```

Lo que prueba cada línea: la pregunta de seguimiento se entendió (citó préstamos aunque no los nombró), la segunda sesión no ve la conversación de la primera (sin contexto, «¿y por cuántos días?» no tiene respuesta) y `olvidar` vacía el historial. La memoria sirve solo mientras el proceso vive: si reinicias el servicio, todas las sesiones empiezan de cero.
