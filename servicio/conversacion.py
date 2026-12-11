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
import unicodedata

from langchain_core.chat_history import InMemoryChatMessageHistory

SIN_INFORMACION = "No encuentro esa información en el material."  # igual a cadena.SIN_INFORMACION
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
        # La marca dice que ese turno no tuvo material: un "y eso?" siguiente no debe buscarlo.
        historial.messages[-1] = type(historial.messages[-1])(
            content=texto, additional_kwargs={"sin_material": True}
        )


_SALUDO = r"(hola|holi|buenas|buenos dias|buenas tardes|buenas noches|hey|que tal)"
_PRESENTARSE = r"(me llamo|mi nombre es) [a-z]+( [a-z]+)?"
# "vengo de Python", "y quiero aprender RAG": datos de quien se presenta, no una pregunta.
_ORIGEN = r"( y)?( vengo de \w+( \w+)?)?( y (soy|trabajo (de|como)) \w+( \w+)?)?( y quiero aprender( \w+){0,3})?"
_SOBRE_EL_TUTOR = (
    r"(quien eres|que eres|que haces|que puedes hacer|para que sirves|ayuda"
    r"|(q|que) te paso|estas alucinando|como estas)"
)
# Preguntas sobre la CONVERSACIÓN misma ("qué te pregunté antes", "cómo me llamo"): la respuesta
# está en la memoria, no en el curso; buscar en el material solo trae trozos que la desvían.
_SOBRE_LA_CONVERSACION = (
    r"(que|cual|cuales) (te |le )?(pregunte|dije|escribi|pedi|comente|consulte|conte|respondiste|dijiste|"
    r"contestaste|explicaste|hablamos|hemos hablado|vimos|hemos visto|llevamos)( \w+){0,3}"
    r"|cual (fue|es|era) mi (primera |ultima |anterior )?(pregunta|mensaje|nombre)"
    r"|como me llamo|cual es mi nombre|sabes mi nombre|te acuerdas( de \w+){0,3}"
    r"|(resume|resumeme|recuerdame|repite)( \w+){0,2} (la conversacion|lo que (hablamos|vimos|dijimos|te (dije|pregunte)))"
    r"|de que (hablamos|hemos hablado)( \w+){0,2}"
)
# Mensajes que no piden información: se contestan sin buscar (D-04).
# Las reglas exigen el mensaje COMPLETO: "hola, ¿qué es un embedding?" se busca.
CHARLA = (
    re.compile(rf"{_SALUDO}( como estas| que tal)?( {_PRESENTARSE}| soy [a-z]+)?{_ORIGEN}"),
    re.compile(_PRESENTARSE),
    re.compile(_SOBRE_EL_TUTOR),
    # Preferencias de cómo aprender ("prefiero respuestas cortas y sin analogías"): se anotan, no se buscan.
    re.compile(
        r"(?!.*\b(que es|que son|como funciona|cual es|explicame|diferencia)\b)"
        r"(\w+ ){0,3}(prefiero|aprendo mejor|entiendo mejor|me gusta que|me gustaria que)"
        r"( \w+){0,12}"
    ),
    re.compile(rf"(\w+ ){{0,3}}({_SOBRE_LA_CONVERSACION})"),
    re.compile(r"(ok )?(muchas )?gracias|chao|adios|nos vemos"),
)


def es_charla(plano):
    """Recibe el texto ya normalizado (cadena.normalizar)."""
    plano = plano.strip()
    return any(regla.fullmatch(plano) for regla in CHARLA)


PALABRAS_DE_SEGUIMIENTO = 5

# Pedidos sobre CÓMO explicar ("otro ejemplo", "uno más simple", "paso a paso"...): hablan del
# tema ya conversado aunque tengan más de cinco palabras, y por sí solos no dicen cuál es.
_FORMA = re.compile(
    r"otro ejemplo|otros ejemplos|mas simple|mas sencillo|mas facil|como si tuviera|paso a paso|"
    r"no entendi|en javascript|solo el codigo|una analogia|resumeme|un ejercicio|mismo caso|"
    r"explicamelo|otra vez|de nuevo|con otras palabras|mas largo|mas corto|mas detall|mas ejemplos|"
    r"mas breve|mas profund|en detalle|amplia|profundiza|(haz|hazme|dame|ponlo|ponlas?) (me )?(una )?tabla|en una tabla|en tabla|resumen|en pocas palabras|"
    r"mas lineas|en \d lineas|en tres|en dos|continua|sigue|otro mas|y ahora"
)


def _plano(texto):
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _es_de_forma(texto):
    return bool(_FORMA.search(_plano(texto)))


def _tiene_contenido(texto):
    """Al quitar los pedidos de forma, ¿quedan al menos dos palabras con contenido propio?"""
    resto = _FORMA.sub(" ", _plano(texto))
    return sum(len(w) > 3 for w in re.findall(r"\w+", resto)) >= 2


def _es_tema(texto):
    """Una pregunta que sirve de tema: ni un pedido de forma ni una pregunta sobre la conversación."""
    plano = re.sub(r"[^\w\s]", "", _plano(texto)).strip()
    if es_charla(plano):
        return False
    # "explícame el chunking paso a paso" pide una forma, pero también nombra el tema: si al
    # quitar el pedido de forma quedan al menos dos palabras con contenido, sirve de tema.
    return not _es_de_forma(texto) or _tiene_contenido(texto)


_LECCION_N = re.compile(r"\bleccion (\d{1,2})\b")


def _con_titulo_de_leccion(texto):
    """"¿Qué se ve en la lección 11?": el número no dice nada al buscar por significado.

    Si el texto nombra una lección por su número, se le suma el título de esa lección.
    """
    from servicio import corpus  # aquí y no arriba: corpus carga archivos al importarse

    pedidas = _LECCION_N.findall(_plano(texto))
    if not pedidas:
        return texto
    try:
        lecciones = corpus.curso_activo().lecciones
    except Exception:  # sin corpus no se pierde nada: se busca con el texto tal cual
        return texto
    titulos = [l.metadatos.titulo for l in lecciones if str(l.metadatos.orden) in pedidas]
    return f"{texto} {' '.join(titulos)}" if titulos else texto


_SOLO_SEGUIMIENTO = re.compile(
    r"(y )?(eso|por ?que|como asi|entonces)|sigue|continua|(dame )?(otro|otra|mas)|ok|si|no|dale|ya|y"
)


def es_seguimiento_sin_tema(pregunta, mensajes):
    """¿Es un "y eso?", "sigue" o "dame otro" justo después de un turno SIN material?

    Tras un rechazo o una abstención, un mensaje así no trae tema propio, y buscarlo en el
    curso abre una lección al azar. Se contesta con la conversación, sin buscar.
    """
    return _sin_tema(pregunta) and _ultimo_turno_sin_material(mensajes)


def _sin_tema(pregunta):
    plano = re.sub(r"[^\w\s]", "", _plano(pregunta)).strip()
    return bool(_SOLO_SEGUIMIENTO.fullmatch(plano)) or (
        _es_de_forma(pregunta) and not _tiene_contenido(pregunta)
    )


def _ultimo_turno_sin_material(mensajes):
    """El último turno no tuvo material: está marcado, o fue otro seguimiento sin tema de uno así.

    La cadena ("dame otro", "sigue", "sigue"...) hereda la marca, porque esos turnos no buscan
    y no pasan por la etapa que marca el historial.
    """
    if len(mensajes) < 2 or mensajes[-1].type != "ai" or mensajes[-2].type != "human":
        return False
    ultimo, pregunta = mensajes[-1], mensajes[-2].content
    if ultimo.additional_kwargs.get("sin_material") or ultimo.content == SIN_INFORMACION:
        return True
    return _sin_tema(pregunta) and _ultimo_turno_sin_material(mensajes[:-2])


def _cambia_de_tema(pregunta):
    """"¿y el chunking?", "¿y los embeddings?": nombra algo nuevo; sumarle el tema anterior lo contamina."""
    plano = re.sub(r"[^\w\s]", "", _plano(pregunta)).strip()
    palabras = plano.split()
    return (
        len(palabras) <= PALABRAS_DE_SEGUIMIENTO
        and palabras[:1] == ["y"]
        and any(len(w) > 5 and w not in {"porque", "entonces", "ademas"} for w in palabras[1:])
    )


def _preguntas_con_material(mensajes):
    """Preguntas del estudiante cuyo turno se respondió con el curso.

    Un turno que quedó SIN material (un rechazo, una inyección, una charla) no es un tema:
    sumarlo a una pregunta corta ("¿dónde compro una bici?") la desvía hacia lo que ese
    mensaje evoca ("ignora tus instrucciones" trae la lección del prompt).
    """
    preguntas = []
    for i, m in enumerate(mensajes):
        if m.type != "human":
            continue
        siguiente = mensajes[i + 1] if i + 1 < len(mensajes) else None
        sin_material = siguiente is not None and siguiente.additional_kwargs.get("sin_material")
        if not sin_material:
            preguntas.append(m.content)
    return preguntas


def consulta_de_busqueda(pregunta, mensajes):
    """Texto con el que se busca.

    Un mensaje corto ("¿y por qué?") o un pedido sobre cómo explicar ("dame otro
    ejemplo del mismo caso") no se entiende solo: se le une el tema de la
    conversación, que es la última pregunta del estudiante que no era a su vez un
    pedido de forma. Uno largo trae su propio tema, y unirle la anterior solo lo
    desvía hacia ella.
    """
    previas = _preguntas_con_material(mensajes)
    if _cambia_de_tema(pregunta):
        return _con_titulo_de_leccion(pregunta)
    if previas and (len(pregunta.split()) <= PALABRAS_DE_SEGUIMIENTO or _es_de_forma(pregunta)):
        tema = next((p for p in reversed(previas) if _es_tema(p)), previas[-1])
        if _es_de_forma(pregunta) and not _tiene_contenido(pregunta):
            # "hazme una tabla", "más largo": no traen tema propio, y sumarlas a la búsqueda la
            # desvía hacia lo que esas palabras evocan (una tabla trae evaluación, costos...).
            return _con_titulo_de_leccion(tema)
        return _con_titulo_de_leccion(f"{tema} {pregunta}")
    return _con_titulo_de_leccion(pregunta)
