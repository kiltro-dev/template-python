"""Índice vectorial en Chroma, persistido y con actualización incremental.

Sigue los Bloques 24, 25 y 26: los trozos se indexan con ids explícitos y
metadatos de fuente en un vector store de Chroma que vive en disco y no se
reconstruye en cada corrida. Cada trozo guarda una huella de su contenido y
del modelo de embeddings: al actualizar solo se calculan los trozos nuevos o
cambiados y se borran los que ya no existen (add_documents / delete por id).

El servicio nunca actualiza el índice por su cuenta: cuesta llamadas al
proveedor y necesita la clave. Si el índice no coincide con el corpus, el
modo vectorial no atiende y dice cómo reconstruirlo.

Construir o actualizar:  python -m servicio.rag.indice
Comprobar:               python -m servicio.rag.indice --comprobar
"""

import argparse
import functools
import hashlib
import os
import shutil
import sys
import tempfile
from pathlib import Path

from servicio import config, corpus
from servicio.rag import embeddings, fragmentar

COLECCION = "lucerna"


class IndiceNoDisponible(Exception):
    """No hay índice utilizable para el corpus y el modelo actuales."""


def ruta(curso):
    return config.indice_dir() / curso.id


@functools.cache
def _directorio_de_trabajo(origen):
    """Chroma escribe en su carpeta incluso al leer (SQLite). Si la carpeta
    es de solo lectura, como el índice montado en el contenedor, se trabaja
    sobre una copia temporal."""
    origen = Path(origen)
    if not origen.exists():
        return origen
    probe = origen / ".escritura"
    try:
        probe.touch()
        probe.unlink()
        return origen
    except OSError:
        copia = Path(tempfile.mkdtemp(prefix="indice-")) / origen.name
        shutil.copytree(origen, copia, copy_function=shutil.copyfile)
        for raiz, _, _ in os.walk(copia):  # copytree arrastra el solo-lectura
            os.chmod(raiz, 0o700)
        return copia


def abrir(curso, embedding=None):
    """El vector store de Chroma del curso (se crea vacío si no existe)."""
    from chromadb.config import Settings
    from langchain_chroma import Chroma

    carpeta = _directorio_de_trabajo(str(ruta(curso)))
    carpeta.mkdir(parents=True, exist_ok=True)
    return Chroma(
        collection_name=COLECCION,
        embedding_function=embedding or embeddings.gemini(),
        persist_directory=str(carpeta),
        collection_metadata={"hnsw:space": "cosine"},
        client_settings=Settings(
            is_persistent=True, persist_directory=str(carpeta), anonymized_telemetry=False
        ),
    )


def huella(documento):
    """Cambia si cambia el texto, el divisor o el modelo de embeddings."""
    h = hashlib.sha256()
    for parte in (documento.page_content, fragmentar.VERSION, config.modelo_embedding()):
        h.update(parte.encode())
        h.update(b"\0")
    return h.hexdigest()[:16]


def diferencias(curso, almacen):
    """Qué hay que hacer para dejar el índice igual al corpus.

    Devuelve (nuevos, cambiados, obsoletos): documentos por agregar,
    documentos con huella distinta e ids que ya no existen en el corpus.
    """
    esperados = fragmentar.documentos(curso)
    guardado = almacen.get(include=["metadatas"])
    en_indice = {i: (m or {}).get("huella") for i, m in zip(guardado["ids"], guardado["metadatas"])}
    nuevos, cambiados = [], []
    for documento in esperados:
        actual = en_indice.get(documento.id)
        if actual is None:
            nuevos.append(documento)
        elif actual != huella(documento):
            cambiados.append(documento)
    ids = {d.id for d in esperados}
    obsoletos = [i for i in en_indice if i not in ids]
    return nuevos, cambiados, obsoletos


def actualizar(curso, almacen=None):
    """Actualización incremental (Bloque 25): nunca recalcula lo que no cambió."""
    almacen = almacen or abrir(curso)
    nuevos, cambiados, obsoletos = diferencias(curso, almacen)
    if obsoletos:
        almacen.delete(ids=obsoletos)
    if cambiados:
        almacen.delete(ids=[d.id for d in cambiados])
    por_agregar = nuevos + cambiados
    if por_agregar:
        for d in por_agregar:
            d.metadata["huella"] = huella(d)
        almacen.add_documents(por_agregar, ids=[d.id for d in por_agregar])
    return {
        "nuevos": len(nuevos),
        "cambiados": len(cambiados),
        "borrados": len(obsoletos),
        "total": len(almacen.get()["ids"]),
    }


_al_dia = {}


def olvidar():
    """Descarta lo ya comprobado (las pruebas cambian de carpeta)."""
    _al_dia.clear()


def cargar(curso, embedding=None):
    """El índice, si está al día con el corpus; si no, dice por qué.

    La comprobación recorre todo el corpus, así que se hace una vez por
    proceso y carpeta: el servicio nunca modifica el índice mientras corre.
    """
    carpeta = ruta(curso)
    if str(carpeta) in _al_dia:
        return _al_dia[str(carpeta)]
    if not carpeta.exists():
        raise IndiceNoDisponible(
            f"no hay índice en {carpeta}: construye uno con python -m servicio.rag.indice"
        )
    try:
        almacen = abrir(curso, embedding)
        nuevos, cambiados, obsoletos = diferencias(curso, almacen)
    except Exception as error:
        raise IndiceNoDisponible(
            f"el índice no se pudo leer ({type(error).__name__}): reconstrúyelo con "
            "python -m servicio.rag.indice"
        ) from None
    if nuevos or cambiados or obsoletos:
        raise IndiceNoDisponible(
            f"índice desactualizado ({len(nuevos)} nuevos, {len(cambiados)} cambiados, "
            f"{len(obsoletos)} obsoletos): actualízalo con python -m servicio.rag.indice"
        )
    _al_dia[str(carpeta)] = almacen
    return almacen


def main(argv=None):
    parser = argparse.ArgumentParser(description="Índice vectorial del corpus (Chroma).")
    parser.add_argument("--comprobar", action="store_true",
                        help="solo dice si el índice está al día")
    args = parser.parse_args(argv)
    curso = corpus.curso_activo()
    if args.comprobar:
        try:
            almacen = cargar(curso)
        except IndiceNoDisponible as error:
            print(f"NO: {error}")
            return 1
        print(f"OK: {len(almacen.get()['ids'])} trozos al día en {ruta(curso)}")
        return 0
    if not config.modelo_configurado():
        print("Falta GEMINI_API_KEY: defínela en tu .env para calcular los embeddings.")
        return 1
    try:
        resumen = actualizar(curso)
    except Exception as error:
        print(f"No se pudo indexar: {type(error).__name__}")
        return 1
    print(
        f"Índice al día en {ruta(curso)}: {resumen['total']} trozos "
        f"({resumen['nuevos']} nuevos, {resumen['cambiados']} cambiados, "
        f"{resumen['borrados']} borrados) con {config.modelo_embedding()}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
