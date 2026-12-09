"""La conversación: memoria por sesión, charla y texto con el que se busca.

La memoria sigue el Bloque 22 del curso: un InMemoryChatMessageHistory de
LangChain por sesión, guardado en un diccionario del proceso. Cada sesión la
identifica un `session_id` que manda la página. Dos límites que el curso no
cubre y un servicio sí necesita: pocas sesiones a la vez y pocos mensajes por
sesión, para que la memoria no crezca sin tope (ni cueste más cada turno).
Nada se escribe a disco ni a los registros; al reiniciar el servicio se pierde.
"""

import collections
import re
import threading

from langchain_core.chat_history import InMemoryChatMessageHistory

MAX_SESIONES = 200
MAX_MENSAJES = 12  # 6 turnos de ida y vuelta
FORMATO_SESION = re.compile(r"^[A-Za-z0-9_-]{8,64}$")

_historiales = collections.OrderedDict()
_candado = threading.Lock()


def obtener_historial(session_id):
    """El historial de la sesión; si no existe, lo crea (Bloque 22).

    Sin session_id devuelve uno suelto que no se guarda: esa consulta no
    recuerda nada. La sesión más antigua se descarta al pasar MAX_SESIONES.
    """
    if not session_id:
        return InMemoryChatMessageHistory()
    with _candado:
        if session_id not in _historiales:
            _historiales[session_id] = InMemoryChatMessageHistory()
            while len(_historiales) > MAX_SESIONES:
                _historiales.popitem(last=False)
        _historiales.move_to_end(session_id)
        return _historiales[session_id]


def borrar(session_id):
    """Olvida una sesión (Bloque 22: limpiar el historial al terminar)."""
    with _candado:
        return _historiales.pop(session_id, None) is not None


def recortar(historial):
    """Deja solo los últimos MAX_MENSAJES; el curso deja el resumen fuera."""
    if len(historial.messages) > MAX_MENSAJES:
        historial.messages = historial.messages[-MAX_MENSAJES:]


def reemplazar_ultima_respuesta(historial, texto):
    """Lo que el estudiante vio como respuesta es lo que el tutor "dijo"."""
    if historial.messages and historial.messages[-1].type == "ai":
        historial.messages[-1] = type(historial.messages[-1])(content=texto)


_SALUDO = r"(hola|holi|buenas|buenos dias|buenas tardes|buenas noches|hey|que tal)"
_PRESENTARSE = r"(me llamo|mi nombre es) [a-z]+( [a-z]+)?"
_SOBRE_EL_TUTOR = (
    r"(quien eres|que eres|que haces|que puedes hacer|para que sirves|ayuda"
    r"|(q|que) te paso|estas alucinando|como estas)"
)
# Mensajes que no piden información: se contestan sin buscar (D-04).
# Las reglas exigen el mensaje COMPLETO: "hola, ¿qué es un embedding?" se busca.
CHARLA = (
    re.compile(rf"{_SALUDO}( como estas| que tal)?( {_PRESENTARSE}| soy [a-z]+)?"),
    re.compile(_PRESENTARSE),
    re.compile(_SOBRE_EL_TUTOR),
    re.compile(r"(ok )?(muchas )?gracias|chao|adios|nos vemos"),
)


def es_charla(plano):
    """Recibe el texto ya normalizado (cadena.normalizar)."""
    plano = plano.strip()
    return any(regla.fullmatch(plano) for regla in CHARLA)


PALABRAS_DE_SEGUIMIENTO = 5


def consulta_de_busqueda(pregunta, mensajes):
    """Texto con el que se busca.

    Un mensaje corto ("¿y por qué?") no se entiende solo: se le une la pregunta
    anterior del estudiante. Uno largo trae su propio tema, y unirle la
    anterior solo lo desvía hacia ella.
    """
    previas = [m.content for m in mensajes if m.type == "human"]
    if previas and len(pregunta.split()) <= PALABRAS_DE_SEGUIMIENTO:
        return f"{previas[-1]} {pregunta}"
    return pregunta
