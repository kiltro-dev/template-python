"""Configuración leída del entorno cuando se necesita, nunca al importar."""

import os
from pathlib import Path


class ConfiguracionIncompleta(Exception):
    """Falta una variable de entorno obligatoria."""


def entorno():
    """Dato de configuracion: no es secreto, tiene valor por omision."""
    return os.environ.get("ENTORNO", "desarrollo")


def claves_modelo():
    """Las claves de Gemini, sin repetir: primero GEMINI_API_KEYS (separadas
    por coma) y después GEMINI_API_KEY."""
    varias = os.environ.get("GEMINI_API_KEYS", "").split(",")
    todas = (clave.strip() for clave in [*varias, os.environ.get("GEMINI_API_KEY", "")])
    return tuple(dict.fromkeys(clave for clave in todas if clave))


def modelo_configurado():
    return bool(claves_modelo())


def modelo_pedido():
    """Que modelo se quiere usar: "simulado" (por omision) o "real"."""
    return os.environ.get("MODELO", "simulado")


def respaldo_permitido():
    """Los respaldos solo se activan si alguien lo permite a proposito.

    Vale para el modelo (ModeloRespaldo) y para la recuperacion: con
    RECUPERACION=vectorial, si los embeddings o el indice fallan, la
    consulta pasa a palabras. Sin el permiso, falla a la vista con 503.
    Ambos casos quedan visibles en la traza y en /salud.
    """
    return os.environ.get("PERMITIR_RESPALDO", "0") == "1"


def clave_modelo():
    """Devuelve la primera clave solo cuando se necesita, nunca al importar."""
    claves = claves_modelo()
    if not claves:
        raise ConfiguracionIncompleta(
            "Falta la variable de entorno GEMINI_API_KEY."
        )
    return claves[0]


# --- Corpus y RAG (fuente única de verdad, ver docs/corpus.md) ---

RAIZ = Path(__file__).resolve().parent.parent
MODOS_RECUPERACION = ("palabras", "vectorial")


def corpus_dir():
    """Carpeta del curso que se sirve: lecciones y material del bot."""
    return Path(os.environ.get("CORPUS_DIR") or RAIZ / "corpus" / "con-fuente")


def indice_dir():
    """Carpeta del índice vectorial generado (fuera de git)."""
    return Path(os.environ.get("INDICE_DIR") or RAIZ / "indice")


def recuperacion():
    """Cómo se buscan los fragmentos: "palabras" (por omisión) o "vectorial"."""
    modo = os.environ.get("RECUPERACION", "palabras")
    if modo not in MODOS_RECUPERACION:
        raise ConfiguracionIncompleta(
            f"RECUPERACION debe ser una de {', '.join(MODOS_RECUPERACION)}."
        )
    return modo


def modelo_generacion():
    return os.environ.get("MODELO_GENERACION") or "gemini-3.5-flash-lite"


def modelo_embedding():
    return os.environ.get("MODELO_EMBEDDING") or "models/gemini-embedding-001"


def top_k():
    return int(os.environ.get("TOP_K") or "4")


def umbral():
    """Similitud mínima para usar un fragmento; bajo esto, el bot se abstiene."""
    # Calibrado con python -m servicio.rag.evaluar --calibrar (2026-12-09,
    # gemini-embedding-001, trozos de 1200, índice final): preguntas del
    # curso >= 0.692, fuera del curso <= 0.633; punto medio del hueco.
    return float(os.environ.get("UMBRAL") or "0.66")
