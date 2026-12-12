"""Eleccion del modelo y su componente de respaldo.

El respaldo cumple el mismo contrato que la pieza real, se activa
solo si alguien lo permite y siempre se ve en /salud.
"""

from servicio import config
from servicio.cadena import SIN_INFORMACION, ModeloSimulado

# Integrado y probado contra Gemini (servicio/rag/cadenas.py, 2026-12-09).
CLIENTE_INTEGRADO = True


class ModeloNoDisponible(Exception):
    """El modelo pedido no puede responder ahora."""


class ModeloReal:
    """La pieza real: Gemini por LangChain, con reintentos, timeout y memoria."""

    nombre = "real"

    @staticmethod
    def motivo_no_disponible():
        """Devuelve por que no se puede usar, o None si se puede."""
        if not config.modelo_configurado():
            return "falta GEMINI_API_KEY"
        if not CLIENTE_INTEGRADO:
            return "el cliente de Gemini aun no esta integrado"
        return None

    def generar(self, prompt):
        """El contrato del Módulo 3: un texto entra, un texto sale (sin memoria)."""
        instruccion, _, resto = prompt.partition("Contexto:\n")
        contexto, _, pregunta = resto.partition("\nPregunta:")
        return self._responder(pregunta.strip(), contexto, None)

    def responder(self, pregunta, fragmentos, sesion=None):
        """Con memoria: la cadena de LangChain recuerda los turnos de la sesión."""
        from servicio.cadena import formatear_contexto

        return self._responder(pregunta, formatear_contexto(fragmentos), sesion)

    def _responder(self, pregunta, contexto, sesion):
        motivo = self.motivo_no_disponible()
        if motivo:
            raise ModeloNoDisponible(motivo)
        if not contexto.strip():
            # Sin material no se llama al modelo: no hay nada que citar.
            return SIN_INFORMACION
        from servicio.rag import cadenas

        try:
            return cadenas.generar(pregunta, contexto, sesion, SIN_INFORMACION)
        except cadenas.ErrorProveedor as error:
            raise ModeloNoDisponible(str(error)) from None

    @staticmethod
    def instrucciones():
        """Los textos internos que la limpieza de salida no deja salir."""
        from servicio.rag import cadenas

        return [cadenas.INSTRUCCION_SISTEMA, cadenas.INSTRUCCION_SUGERENCIA]

    def sugerir(self, mensaje, curso, titulos, sesion=None):
        """Solo la pieza real conversa cuando no hay material."""
        from servicio.rag import cadenas

        return cadenas.sugerir(mensaje, curso, titulos, sesion)


class ModeloRespaldo(ModeloSimulado):
    """Reemplaza a la pieza real mientras esta incompleta."""

    nombre = "respaldo"


def elegir_modelo():
    """Devuelve el modelo que atiende ahora, o falla a la vista."""
    if config.modelo_pedido() != "real":
        return ModeloSimulado()
    motivo = ModeloReal.motivo_no_disponible()
    if motivo is None:
        return ModeloReal()
    if config.respaldo_permitido():
        return ModeloRespaldo()
    raise ModeloNoDisponible(motivo)
