"""Contratos entre componentes, comprobados en ejecución (Bloque 39).

Si un componente entrega algo distinto de lo prometido, la cadena se
detiene ahí y el mensaje nombra al culpable y a los campos, nunca el valor
recibido (podría ser un dato del usuario o un secreto).
"""

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError


class ContratoIncumplido(Exception):
    """Un componente entregó algo distinto de lo que prometió."""


class Fragmento(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fuente: str
    texto: str


def exigir(tipo, valor, componente):
    """Comprueba que valor cumple el tipo o falla nombrando al culpable."""
    try:
        TypeAdapter(tipo).validate_python(valor)
    except ValidationError as error:
        problemas = "; ".join(
            f"{'.'.join(str(p) for p in e['loc']) or 'valor'}: {e['msg']}"
            for e in error.errors()
        )
        mensaje = f"{componente} no cumple su contrato: {problemas}"
        raise ContratoIncumplido(mensaje) from None
