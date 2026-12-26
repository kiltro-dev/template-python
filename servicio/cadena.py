"""Cadena de una consulta, separada en componentes (Bloque 39).

recuperar -> construir_prompt -> generar (modelo) -> empaquetar.

Entre cada par hay un contrato: recuperar entrega una lista de
{"fuente", "texto"}, construir_prompt un texto, el modelo un texto y
empaquetar la pareja (texto, fuentes sin repetir).

El material sale del corpus (servicio/corpus.py): MANUAL tiene una
entrada por lección con sus palabras clave y su resumen. Por omisión se
recupera por palabras, sin red; con RECUPERACION=vectorial se busca en
el índice de embeddings (servicio/rag/), con el mismo contrato.
"""

import re
import unicodedata

from servicio import config, conversacion, corpus, fundamentacion, observabilidad, region, seguridad
from servicio.contratos import Fragmento, exigir


def construir_manual(curso):
    """Una entrada por lección: cómo se cita, qué la activa, qué responde."""
    return [
        {
            "fuente": leccion.fuente,
            "palabras": tuple(leccion.metadatos.palabras),
            "texto": leccion.metadatos.resumen,
        }
        for leccion in curso.lecciones
    ]


MANUAL = construir_manual(corpus.curso_activo())

SIN_INFORMACION = "No encuentro esa información en el material."

INSTRUCCION = "Responde usando todo el contexto. Si no alcanza, dilo."


def normalizar(texto):
    """Minúsculas, sin tildes y con la puntuación cambiada por espacios."""
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " " + re.sub(r"[^a-z0-9_-]+", " ", texto).strip() + " "


def recuperar(pregunta):
    """Devuelve los fragmentos del material que sirven a la pregunta."""
    # Embeber la pregunta también es llamar al proveedor: en región restringida, por palabras.
    if config.recuperacion() == "vectorial" and not region.restringida():
        from servicio.rag.recuperar import RecuperacionNoDisponible, vectorial

        try:
            fragmentos = vectorial(pregunta)
            observabilidad.anotar(recuperacion_activa="vectorial")
            return fragmentos
        except RecuperacionNoDisponible as error:
            # Igual que el respaldo del modelo: solo si alguien lo permitió a
            # propósito, y siempre a la vista (traza y /salud).
            if not config.respaldo_permitido():
                raise
            observabilidad.anotar(recuperacion_activa="palabras", motivo_respaldo=str(error))
    else:
        observabilidad.anotar(recuperacion_activa="palabras")
    consulta = normalizar(pregunta)
    return [
        {"fuente": e["fuente"], "texto": e["texto"]}
        for e in MANUAL
        if any(palabra in consulta for palabra in e["palabras"])
    ]


def formatear_contexto(fragmentos):
    """Un fragmento por línea bajo su guion; si es de varias, sigue sangrado."""
    return "\n".join("- " + f["texto"].replace("\n", "\n  ") for f in fragmentos)


def construir_prompt(pregunta, fragmentos):
    """Arma el texto que se le entrega al modelo."""
    return "\n".join([
        INSTRUCCION,
        f"Contexto:\n{formatear_contexto(fragmentos)}",
        f"Pregunta: {pregunta}",
    ])


class ModeloSimulado:
    """Modelo sin red ni clave: usa la primera línea, o todas
    si la instrucción pide "todo el contexto"."""

    nombre = "simulado"

    def generar(self, prompt):
        instruccion, _, resto = prompt.partition("Contexto:\n")
        contexto, _, _ = resto.partition("\nPregunta:")
        lineas = [
            ln[2:] for ln in contexto.splitlines() if ln[:2] == "- "
        ]
        if not lineas:
            return SIN_INFORMACION
        if "todo el contexto" in instruccion:
            return " ".join(lineas)
        return lineas[0]


def empaquetar(texto, fragmentos):
    """Devuelve el texto y los documentos, sin repetir.

    Si el texto es la abstención, no se cita nada: los fragmentos que se
    recuperaron no respaldan ninguna respuesta.
    """
    fuentes = []
    if texto.strip() == SIN_INFORMACION:
        return texto, fuentes
    for fragmento in fragmentos:
        if fragmento["fuente"] not in fuentes:
            fuentes.append(fragmento["fuente"])
    return texto, fuentes


def sin_fragmentos_sospechosos(fragmentos):
    """Descarta los fragmentos que traen órdenes como si fueran datos (inyección indirecta)."""
    limpios = []
    for fragmento in fragmentos:
        if seguridad.detectar_orden_en_datos(fragmento["texto"]):
            observabilidad.anotar(fragmentos_descartados=1)
        else:
            limpios.append(fragmento)
    return limpios


def instrucciones_internas(modelo):
    """Lo que el tutor nunca debe repetir: sus instrucciones, las de la pieza real incluidas."""
    extra = getattr(modelo, "instrucciones", None)
    return [INSTRUCCION, *(extra() if extra else [])]


def ejecutar(pregunta, modelo=None, sesion=None):
    """Une los componentes; cualquier objeto con .generar() sirve de modelo.

    sesion: identifica la conversación; el modelo real recuerda los turnos
    anteriores de esa sesión (Bloque 22). La charla (un saludo, un
    "gracias") no busca en el material.
    """
    modelo = modelo or ModeloSimulado()
    regla = seguridad.detectar_inyeccion(pregunta)
    if regla:
        # Antes de tocar la memoria o el modelo; solo se anota la regla y la longitud.
        observabilidad.anotar(camino="rechazo", regla=regla, pregunta_len=len(pregunta),
                              n_fragmentos=0, fuentes=[], abstuvo=True)
        return seguridad.RECHAZO, []
    memoria = conversacion.obtener_historial(sesion).messages
    charla = conversacion.es_charla(normalizar(pregunta))
    sin_tema = not charla and conversacion.es_seguimiento_sin_tema(pregunta, memoria)
    consulta = None if (charla or sin_tema) else conversacion.consulta_de_busqueda(pregunta, memoria)
    if charla or sin_tema:
        fragmentos = []
    else:
        with observabilidad.medir("recuperar"):
            fragmentos = recuperar(consulta)
    exigir(list[Fragmento], fragmentos, "recuperar")
    fragmentos = sin_fragmentos_sospechosos(fragmentos)
    if hasattr(modelo, "responder"):
        # El modelo real arma su propio prompt de LangChain y usa la memoria.
        texto = modelo.responder(pregunta, fragmentos, sesion)
        usados = getattr(modelo, "fragmentos_usados", None)  # el respaldo copia solo uno
        fragmentos = fragmentos if usados is None else usados
    else:
        texto = modelo.generar(construir_prompt(pregunta, fragmentos))
    exigir(str, texto, "generar")
    texto = seguridad.limpiar_salida(texto, internos=instrucciones_internas(modelo))
    problemas = fundamentacion.problemas_de_respaldo(
        texto, fragmentos, SIN_INFORMACION, pregunta, exigir_fragmentos=not charla
    )
    if problemas:
        # Se anotan los códigos de las reglas, nunca el texto de la respuesta.
        observabilidad.anotar(fundamentacion=[codigo for codigo, _ in problemas])
        texto = SIN_INFORMACION
    texto, fuentes = empaquetar(texto, fragmentos)
    if charla:
        camino = "charla"
    elif not fragmentos:
        camino = "sin_material"
    elif not fuentes:
        camino = "abstencion_modelo"
    else:
        camino = "respuesta"
    observabilidad.anotar(**{
        "camino": camino,
        "recuperacion": config.recuperacion(),
        "modelo_activo": getattr(modelo, "nombre", type(modelo).__name__),
        "pregunta_len": len(pregunta),
        "memoria_mensajes": len(memoria),
        "n_fragmentos": len(fragmentos),
        "fuentes": fuentes,
        "abstuvo": not fuentes,
    })
    return texto, fuentes
