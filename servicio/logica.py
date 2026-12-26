"""Funcionalidad del servicio, sin nada de HTTP.

Las consultas las resuelve la cadena de `servicio/cadena.py` (Bloque 39)
con el modelo que elige `servicio/respaldo.py` (Bloque 41). Las lecciones
salen del corpus (`servicio/corpus.py`), la misma fuente que usa el bot.
"""

from servicio import (
    cadena,
    claves,
    config,
    conversacion,
    corpus,
    observabilidad,
    region,
    respaldo,
    seguridad,
)


def construir_lecciones(curso):
    """{id: {titulo, md}} para cada lección del curso."""
    return {
        leccion.id: {"titulo": leccion.metadatos.titulo, "md": leccion.markdown}
        for leccion in curso.lecciones
    }


LECCIONES = construir_lecciones(corpus.curso_activo())


def responder(pregunta, sesion=None):
    """Devuelve (texto, [fuentes]) para una pregunta en lenguaje natural."""
    return cadena.ejecutar(pregunta, respaldo.elegir_modelo(), sesion)


def consultar(pregunta, sesion=None, pais=None):
    """La respuesta completa; si contestó el respaldo, lo dice."""
    with region.visitante(pais), respaldo.recoger_avisos() as avisos:
        if region.restringida():
            observabilidad.anotar(region_restringida=True)
            respaldo.avisar(respaldo.AVISO_REGION)
        texto, fuentes = responder(pregunta, sesion)
        sugerencia = sugerir(pregunta, texto, sesion)
    datos = {"respuesta": texto, "fuentes": fuentes, "sugerencia": sugerencia}
    if avisos:
        datos |= {"modelo": "respaldo", "aviso": avisos[0]}
    return datos


def olvidar(sesion):
    """Borra la memoria de una conversación (Bloque 22)."""
    return conversacion.borrar(sesion)


FALLO_DE_LA_SUGERENCIA = "Ahora no pude responderte. Inténtalo de nuevo en un momento."


def sugerir(pregunta, texto, sesion=None):
    """Mensaje que acompaña a una abstención, o None.

    La respuesta sigue siendo la frase de "no encuentro" (RF-03); esto solo
    orienta, y si falla la consulta no se pierde. Lo que se le dice al
    estudiante queda en la memoria como lo que el tutor respondió.
    """
    if texto != cadena.SIN_INFORMACION:
        return None
    try:
        modelo = respaldo.elegir_modelo()
        orientar = getattr(modelo, "sugerir", None)
        if orientar is None:
            return None
        curso = corpus.curso_activo()
        titulos = [leccion.metadatos.titulo for leccion in curso.lecciones]
        mensaje = orientar(pregunta, curso, titulos, sesion)
        if mensaje:
            # La orientación no pasa por la cadena: también se limpia antes de salir.
            mensaje = seguridad.limpiar_salida(mensaje, internos=cadena.instrucciones_internas(modelo))
    except Exception as error:  # la sugerencia es un extra: nunca tumba la consulta
        observabilidad.anotar(sugerencia_fallo=type(error).__name__)
        if isinstance(error, claves.ClavesAgotadas) and config.respaldo_permitido():
            respaldo.avisar(respaldo.AVISOS[error.motivo])
            return None
        # Sin esto el estudiante vería "No encuentro esa información", igual que una abstención
        # real, aunque lo que falló fue el servicio (cuota, red). Se le dice qué pasó.
        return FALLO_DE_LA_SUGERENCIA
    observabilidad.anotar(sugirio=bool(mensaje))
    return mensaje or None


def obtener_leccion(leccion_id):
    """Devuelve {titulo, md} o None si la lección no existe."""
    entrada = LECCIONES.get(leccion_id)
    if entrada is None:
        return None
    return {"titulo": entrada["titulo"], "md": entrada["md"]}


def describir_curso():
    """Título, módulos y el índice de lecciones (sin su contenido)."""
    curso = corpus.curso_activo()
    modulos = []
    for modulo in curso.modulos:
        lecciones = [
            {
                "id": l.id,
                "titulo": l.metadatos.titulo,
                "orden": l.metadatos.orden,
                "resumen": l.metadatos.resumen,
            }
            for l in curso.lecciones
            if l.metadatos.modulo == modulo.id
        ]
        modulos.append({"id": modulo.id, "titulo": modulo.titulo, "lecciones": lecciones})
    return {
        "id": curso.id,
        "titulo": curso.titulo,
        "subtitulo": curso.subtitulo,
        "descripcion": curso.descripcion,
        "portada": curso.portada or curso.lecciones[0].id,
        "modulos": modulos,
    }
