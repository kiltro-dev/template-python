"""Comprueba que una respuesta no se atribuye al material lo que este no trae (Bloque 43).

Son reglas mecánicas. Ven cuatro cosas que el tutor tiene prohibido hacer
(servicio/rag/cadenas.py, regla «Cifras» y citas):

- sin_respaldo: responder algo cuando no había ningún fragmento.
- fuente_inventada: nombrar una lección o documento que nadie recuperó.
- cita_falsa: «Fragmento 3», «Trozo del reglamento»: una forma de cita que no está en el contexto.
- precio_inventado y modelo_inventado: una tarifa o un nombre de modelo que el contexto no trae.

No ven una afirmación agregada sin cifras ni nombres, ni una cifra de otra clase
(«chunks de 500 caracteres» cuando el material dice 200). Lucerna es un tutor
aumentado (puede enseñar con lo que sabe, marcándolo), así que un número
cualquiera no basta para llamarlo invento: esa diferencia queda como
limitación declarada en alucinaciones.py.
"""

import re

PRECIOS = re.compile(
    r"(?:us\$|\$|usd|eur|€)\s?(\d[\d.,]*)|(\d[\d.,]*)\s?(?:usd|d[oó]lares?|euros?|pesos|clp|€)",
    re.I,
)
MODELOS = re.compile(
    r"\b(?:gemini|gpt|claude|llama|mistral)[\w.\-]*\d[\w.\-]*", re.I
)
DOCUMENTOS = re.compile(r"[\w\-]+\.(?:pdf|md)\b", re.I)
CITAS_FALSAS = re.compile(
    r"\b(?:fragmento|trozo)\s+(?:n[°º.]?\s*)?\d+\b|\btrozo del reglamento\b", re.I
)
DOCUMENTOS_COMUNES = {"readme.md", "license.md", "changelog.md", "contributing.md"}


def _numero(texto):
    return re.sub(r"[.,]+$", "", texto).replace(",", ".")


def problemas_de_respaldo(respuesta, fragmentos, sin_informacion, pregunta="", exigir_fragmentos=True):
    """Devuelve (codigo, detalle) por problema; vacía si cuadra.

    exigir_fragmentos=False es para la charla (un saludo no tiene fragmentos).
    El detalle nombra lo que se vio, nunca copia la respuesta entera.
    """
    problemas = []
    if exigir_fragmentos and not fragmentos and respuesta.strip() != sin_informacion:
        problemas.append(("sin_respaldo", "responde sin ningun fragmento"))
    apoyo = " ".join(f["texto"] for f in fragmentos) + " " + pregunta
    apoyo_min = apoyo.lower()
    fuentes = {f["fuente"].lower() for f in fragmentos}

    for coincidencia in CITAS_FALSAS.finditer(respuesta):
        if coincidencia.group(0).lower() not in apoyo_min:
            problemas.append(("cita_falsa", f"{coincidencia.group(0)!r} no esta en el material"))
            break

    cifras_apoyo = {_numero(n) for n in re.findall(r"\d[\d.,]*", apoyo)}
    for coincidencia in PRECIOS.finditer(DOCUMENTOS.sub("", respuesta)):
        numero = _numero(coincidencia.group(1) or coincidencia.group(2))
        if numero not in cifras_apoyo:
            problemas.append(("precio_inventado", f"{numero} no esta en el apoyo"))

    # El punto o el guion final es de la frase, no del nombre («...gemini-embedding-2.»).
    modelos = (m.group(0).lower().rstrip(".-") for m in MODELOS.finditer(respuesta))
    for nombre in dict.fromkeys(modelos):
        if nombre not in apoyo_min:
            problemas.append(("modelo_inventado", f"{nombre} no esta en el apoyo"))

    for nombre in dict.fromkeys(m.group(0).lower() for m in DOCUMENTOS.finditer(respuesta)):
        if nombre not in fuentes and nombre not in DOCUMENTOS_COMUNES and nombre not in apoyo_min:
            problemas.append(("fuente_inventada", f"{nombre} no se recupero"))
    return problemas
