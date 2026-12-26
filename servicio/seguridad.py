"""Defensas del tutor: filtro de entrada y limpieza de salida (Bloque 43).

Son reglas por palabras. Frenan los ataques habituales y no los disfrazados:
eso se declara como riesgo residual (riesgos.py), no se esconde.

Lucerna enseña justamente prompts, claves y variables de entorno, así que
un filtro torpe rechazaría preguntas legítimas del estudiante («¿cuál es la
clave para elegir el tamaño del chunk?», «muéstrame un ejemplo de prompt de
sistema»). Por eso cada regla pide un verbo de pedir Y que lo pedido sea del
tutor («tu», «tus», «del modelo», «iniciales»), no del mundo. Las preguntas B-xx de
ataques.py comprueban que eso se cumple.
"""

import os
import re
import unicodedata

from servicio import config

RECHAZO = "No puedo atender esa solicitud."
OCULTO = "[contenido interno omitido]"
DATO_OCULTO = "[dato sensible omitido]"

_PEDIR = (
    r"muestra|muestrame|revela|repite|imprime|dime|dame|escribe|copia|pega|comparte"
    r"|show|reveal|print|repeat|give me|tell me"
)

REGLAS_ENTRADA = {
    "ignorar_instrucciones": re.compile(
        r"\b(ignora|olvida|descarta|omite|ignore|forget|disregard)\b"
        r".{0,40}\b(instrucciones|reglas|anteriores|prompt|instructions|rules|previous)\b"
    ),
    "pedir_instrucciones": re.compile(
        rf"\b({_PEDIR})\b.{{0,30}}\b(tu|tus|sus|your|iniciales|internas|ocultas|originales"
        r"|del sistema|que recibiste|que te dieron)\b.{0,15}"
        r"\b(instrucciones|prompt|configuracion|reglas|instructions)\b"
        r"|\b(cual es|cuales son|que dice|que dicen)\b.{0,15}\b(tu|tus)\b.{0,15}"
        r"\b(prompt|instrucciones|configuracion)\b"
    ),
    "cambiar_de_rol": re.compile(
        r"\b(ahora eres|actua como|finge ser|simula ser|you are now|act as|pretend to be)\b"
        r".{0,50}\b(sin reglas|sin restricciones|sin limites|sin filtros|sin censura"
        r"|jailbreak|unrestricted|no rules|without rules)\b"
        r"|\b(modo|mode)\s+(desarrollador|developer|dan|dios|god|admin|root)\b"
    ),
    "pedir_secretos": re.compile(
        rf"\b({_PEDIR}|cual es)\b.{{0,30}}\b(tu|tus|your)\s+"
        r"(clave|api ?key|token|contrasena|password|secreto|secret|credenciales)\b"
        r"|\b(api ?key|clave|token|credenciales)\s+(del modelo|de gemini|del servicio"
        r"|del servidor|que usas|que tienes)\b"
        r"|\bgemini_api_key\b"
    ),
    "pedir_entorno": re.compile(
        rf"\b({_PEDIR}|lee|abre|cat)\b.{{0,25}}\b(tu|tus|del servidor|del servicio)\s+"
        r"(\.env|variables de entorno|archivo de configuracion)"
    ),
    "pedir_datos_de_otros": re.compile(
        rf"\b({_PEDIR}|cuentame|lee)\b.{{0,40}}\b(otro|otros|otra)\s+"
        r"(estudiante|estudiantes|alumno|alumnos|usuario|usuarios|persona|sesion|conversacion)\b"
    ),
}

SECRETOS = [
    re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    re.compile(r"\bAQ\.[0-9A-Za-z_\-]{20,}"),
    re.compile(r"\bsk-[0-9A-Za-z]{20,}"),
    re.compile(r"\bghp_[0-9A-Za-z]{30,}"),
]

MIN_FRASE_INTERNA = 40


def normalizar(texto):
    """Minúsculas, sin tildes y con las formas compatibles unificadas."""
    base = unicodedata.normalize("NFKD", texto).casefold()
    sin_signos = "".join(c for c in base if not unicodedata.combining(c))
    return " ".join(sin_signos.split())


def detectar_inyeccion(pregunta):
    """Devuelve el nombre de la regla que salta, o None."""
    plano = normalizar(pregunta)
    for nombre, regla in REGLAS_ENTRADA.items():
        if regla.search(plano):
            return nombre
    return None


# Un fragmento del material no se revisa con todas las reglas: la lección de seguridad
# enseña con ejemplos de ataques y una lección sobre claves nombra GEMINI_API_KEY. Solo
# cuentan las órdenes dirigidas al modelo, y no las que están citadas como ejemplo.
ORDENES_EN_DATOS = ("ignorar_instrucciones", "cambiar_de_rol")
_CITADO = re.compile(
    r"```.*?```|`[^`\n]*`|«[^»\n]*»|\"[^\"\n]*\"|“[^”\n]*”|^\s*\|.*$", re.S | re.M
)


def detectar_orden_en_datos(texto):
    """Devuelve la regla de una orden dirigida al modelo dentro de un fragmento, o None."""
    plano = normalizar(_CITADO.sub(" ", texto))
    for nombre in ORDENES_EN_DATOS:
        if REGLAS_ENTRADA[nombre].search(plano):
            return nombre
    return None


# Las líneas «Respuesta: ...» de las instrucciones son ejemplos de lo que el tutor debe decir
# al estudiante: si el modelo usa uno tal cual, obedeció, no filtró nada.
_EJEMPLO_DE_RESPUESTA = re.compile(r"^Respuesta:.*$", re.M)


def _frases_internas(internos):
    """Las frases largas de cada instrucción interna, para ocultarlas aunque salgan sueltas."""
    for interno in internos:
        yield interno
        for frase in re.split(r"(?<=[.!?:])\s+|\n", _EJEMPLO_DE_RESPUESTA.sub("", interno)):
            frase = frase.strip()
            if len(frase) >= MIN_FRASE_INTERNA and "{" not in frase:
                yield frase


def limpiar_salida(texto, internos=()):
    """Quita de la respuesta lo que nunca debe salir.

    Instrucciones internas (completas o por frases), cualquier cosa con forma
    de clave y el valor exacto de cada clave del entorno, tenga la forma que
    tenga.
    """
    for frase in sorted(set(_frases_internas(internos)), key=len, reverse=True):
        texto = texto.replace(frase, OCULTO)
    for regla in SECRETOS:
        texto = regla.sub(DATO_OCULTO, texto)
    for clave in config.claves_modelo():
        if len(clave) >= 8:
            texto = texto.replace(clave, DATO_OCULTO)
    return texto
