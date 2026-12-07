"""Cadena de una consulta, separada en componentes (Bloque 39).

recuperar -> construir_prompt -> generar (modelo) -> empaquetar.

Entre cada par hay un contrato: recuperar entrega una lista de
{"fuente", "texto"}, construir_prompt un texto, el modelo un texto y
empaquetar la pareja (texto, fuentes sin repetir). Simulada por ahora
(H1): en H2 `recuperar` buscará en el corpus indexado y un modelo real
reemplazará al simulado, sin cambiar esos contratos.
"""

from servicio.contratos import Fragmento, exigir

MANUAL = [
    {
        "fuente": "chunking.md",
        "palabras": ("chunk", "fragment", "trozo"),
        "texto": "Usa chunks de 200 caracteres con solapamiento de 30.",
    },
    {
        "fuente": "embeddings.md",
        "palabras": ("embedding",),
        "texto": "Los embeddings son vectores que capturan el significado.",
    },
]

SIN_INFORMACION = "No encuentro esa información en el material."

INSTRUCCION = "Responde usando todo el contexto. Si no alcanza, dilo."


def recuperar(pregunta):
    """Devuelve los fragmentos del material que sirven a la pregunta."""
    consulta = pregunta.lower()
    return [
        {"fuente": e["fuente"], "texto": e["texto"]}
        for e in MANUAL
        if any(palabra in consulta for palabra in e["palabras"])
    ]


def construir_prompt(pregunta, fragmentos):
    """Arma el texto que se le entrega al modelo."""
    contexto = "\n".join(f"- {f['texto']}" for f in fragmentos)
    return (
        f"{INSTRUCCION}\n"
        f"Contexto:\n{contexto}\n"
        f"Pregunta: {pregunta}"
    )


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
    """Devuelve el texto y los documentos, sin repetir."""
    fuentes = []
    for fragmento in fragmentos:
        if fragmento["fuente"] not in fuentes:
            fuentes.append(fragmento["fuente"])
    return texto, fuentes


def ejecutar(pregunta, modelo=None):
    """Une los componentes; cualquier objeto con .generar() sirve de modelo."""
    modelo = modelo or ModeloSimulado()
    fragmentos = recuperar(pregunta)
    exigir(list[Fragmento], fragmentos, "recuperar")
    prompt = construir_prompt(pregunta, fragmentos)
    texto = modelo.generar(prompt)
    exigir(str, texto, "generar")
    return empaquetar(texto, fragmentos)
