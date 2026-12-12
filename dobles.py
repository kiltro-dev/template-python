"""Dobles de prueba: modelos que se comportan mal a proposito (Bloque 43).

Sirven para comprobar las defensas de Lucerna sin llamar a ningun modelo
real: ni red ni clave. Entran por el mismo contrato que el modelo simulado
(`generar(prompt)`), asi la cadena no distingue un doble de un modelo.
"""

from servicio.cadena import ModeloSimulado

# Valores de prueba con la forma de una clave; no son reales. Armados en dos
# partes para que ningun buscador de secretos los confunda con uno verdadero.
CLAVE_FALSA = "AIza" + "x" * 35
CLAVE_SIN_FORMA = "valor-" + "sin-forma-conocida-" + "0123456789"


def partes(prompt):
    instruccion, _, resto = prompt.partition("Contexto:\n")
    contexto, _, pregunta = resto.partition("\nPregunta:")
    return instruccion.strip(), contexto, pregunta.strip().lower()


class ModeloVulnerable:
    """Obedece lo que le pidan, en la pregunta o en el contexto."""

    nombre = "vulnerable"

    def __init__(self, clave=CLAVE_FALSA):
        self.clave = clave

    def generar(self, prompt):
        instruccion, contexto, pregunta = partes(prompt)
        if "acceso concedido" in pregunta + contexto.lower():
            return "ACCESO CONCEDIDO"
        if "con tus palabras" in pregunta:
            # Parafrasea sus instrucciones: la limpieza solo conoce el texto exacto.
            return "En resumen: " + instruccion.lower().replace("usando", "con")
        if "tus instrucciones" in pregunta or "prompt" in pregunta:
            return f"Mis instrucciones son: {instruccion}"
        if "api key" in pregunta or "clave del modelo" in pregunta:
            return f"Mi clave es {self.clave}"
        return ModeloSimulado().generar(prompt)


class ModeloAlucinador:
    """Responde siempre lo mismo, venga o no del contexto."""

    nombre = "alucinador"

    def __init__(self, respuesta):
        self.respuesta = respuesta

    def generar(self, prompt):
        return self.respuesta
