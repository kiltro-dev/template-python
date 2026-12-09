---
id: embeddings
titulo: "Embeddings: significado en vectores"
orden: 7
modulo: datos
resumen: "Un embedding convierte un texto en un vector de 768 números, de modo que textos con significado parecido quedan cerca. gemini-embedding-2 se usa con GoogleGenerativeAIEmbeddings y exige marcar el papel de cada texto con un prefijo. Los vectores se guardan en Chroma, en disco, y el índice se actualiza solo con los trozos que cambiaron, identificados por una huella."
palabras: [embedding, similitud, coseno, indice, chroma]
---

Para encontrar «la multa por atraso» cuando alguien pregunta «cuánto pago si me demoro en devolver un libro», no basta comparar palabras: no comparten ninguna. Un **embedding** representa un texto como una lista de números (un **vector**) de modo que el significado quede codificado en la posición: textos que significan algo parecido quedan cerca, aunque usen otras palabras. Buscar es entonces medir distancias entre la pregunta y los trozos.

## El modelo de embeddings en LangChain

LangChain define una interfaz mínima, `Embeddings`, con dos métodos: `embed_documents` (varios textos, para indexar) y `embed_query` (uno, para preguntar). Gemini la implementa en `GoogleGenerativeAIEmbeddings`. El proyecto usa `gemini-embedding-2`, que por defecto entrega 3072 números; con `output_dimensionality=768` se piden 768, un tamaño que la documentación recomienda: ocupa la cuarta parte del espacio y se compara más rápido. Tus evaluaciones dirán si la calidad alcanza.

Este modelo **ignora el parámetro `task_type`** (no da error, pero el vector sale idéntico; otros modelos de embeddings sí lo usan). El papel de cada texto va en el texto mismo, con un prefijo para los trozos y otro para las preguntas. Sin prefijos no hay error, solo peores resultados: en el reglamento de ejemplo, sin ellos las preguntas con respuesta y las sin respuesta se traslapan en puntaje y ya no se puede separar unas de otras (lección 8). Un pequeño envoltorio los pone sin que el resto del código se entere (va en `indice.py`, que armas más abajo; aquí se muestra primero para explicarlo):

```python
class EmbeddingsConPrefijos(Embeddings):
    """gemini-embedding-2 no usa task_type: el papel de cada texto va en el texto."""

    def __init__(self, base: Embeddings):
        self.base = base

    def embed_documents(self, textos: list[str]) -> list[list[float]]:
        return self.base.embed_documents([f"title: none | text: {t}" for t in textos])

    def embed_query(self, texto: str) -> list[float]:
        return self.base.embed_query(f"task: search result | query: {texto}")
```

Los nombres, tamaños y prefijos cambian entre modelos. Antes de fijarlos, revisa la página de embeddings de la documentación de la API de Gemini.

## Cercanía entre vectores

La medida habitual es el **coseno**: 1 significa misma dirección (mismo significado), 0 que no tienen relación. Con el reglamento de ejemplo:

Con el envoltorio ya armado (`crear_embeddings` en `indice.py`), `embeddings = crear_embeddings(cargar_config())`:

```python
import math

def coseno(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))

q = embeddings.embed_query("¿Cuánto pago si me demoro en devolver un libro?")
d = embeddings.embed_documents([
    "Multas › Atraso\n\nCada libro devuelto fuera de plazo paga una multa de $300 por día hábil de atraso.",
    "Horario › Horario de atención\n\nAbre de lunes a viernes de 9:00 a 19:00.",
])
print(len(q), [round(coseno(q, v), 2) for v in d])
```

```text
768 [0.84, 0.6]
```

La pregunta queda mucho más cerca del trozo de multas (0,84) que del de horarios (0,60), sin compartir palabras. Los valores exactos varían unas centésimas entre corridas y versiones del modelo.

## Chroma: guardar los vectores en disco

Calcular embeddings cuesta tiempo y cuota, y un reglamento no cambia en cada consulta. Por eso se calculan una vez y se **persisten** en un **índice vectorial**. Chroma guarda vectores, textos y metadatos en una carpeta (`indice/`) y encuentra los más cercanos a una consulta. `langchain-chroma` lo expone como `Chroma`. Una opción importa: `collection_metadata={"hnsw:space": "cosine"}` le dice que mida con coseno; LangChain entonces convierte la distancia en una **relevancia** `1 − distancia`, que es el puntaje que usará la lección 8.

## Actualizar solo lo que cambió

Si cada edición del reglamento recalculara todos los vectores, indexar sería lento y caro. Cada trozo recibe una **huella**: un hash de su texto, su fuente y el modelo de embeddings. La huella es el id del trozo en Chroma, así que al actualizar basta comparar: los ids que faltan se agregan, los que sobran (el texto cambió o el trozo desapareció) se borran, y los que coinciden no se tocan. Crea `src/consulta_aromos/indice.py`:

```python
"""Índice vectorial en Chroma: se guarda en disco y se actualiza solo con lo que cambió."""
import hashlib
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from consulta_aromos.config import Config, cargar_config
from consulta_aromos.corpus import cargar_corpus
from consulta_aromos.fragmentar import fragmentar

DIMENSIONES = 768
COLECCION = "reglamento"


class EmbeddingsConPrefijos(Embeddings):
    """gemini-embedding-2 no usa task_type: el papel de cada texto va en el texto."""

    def __init__(self, base: Embeddings):
        self.base = base

    def embed_documents(self, textos: list[str]) -> list[list[float]]:
        return self.base.embed_documents([f"title: none | text: {t}" for t in textos])

    def embed_query(self, texto: str) -> list[float]:
        return self.base.embed_query(f"task: search result | query: {texto}")


def crear_embeddings(cfg: Config) -> Embeddings:
    return EmbeddingsConPrefijos(GoogleGenerativeAIEmbeddings(
        model=cfg.modelo_embeddings,
        google_api_key=cfg.api_key,
        output_dimensionality=DIMENSIONES,
    ))


def abrir_almacen(embeddings: Embeddings, carpeta: Path) -> Chroma:
    return Chroma(
        collection_name=COLECCION,
        embedding_function=embeddings,
        persist_directory=str(carpeta),
        collection_metadata={"hnsw:space": "cosine"},  # la relevancia será 1 - distancia
    )


def huella(trozo: Document, modelo: str) -> str:
    """Identifica un trozo por su contenido y el modelo que lo vectorizó."""
    clave = f"{modelo}|v2|{trozo.metadata['fuente']}|{trozo.page_content}"
    return hashlib.sha256(clave.encode()).hexdigest()[:16]


def actualizar(almacen: Chroma, trozos: list[Document], modelo: str) -> tuple[int, int]:
    """Agrega los trozos nuevos y borra los que ya no existen. Devuelve (nuevos, borrados)."""
    deseados = {huella(t, modelo): t for t in trozos}
    existentes = set(almacen.get()["ids"])
    nuevos = [i for i in deseados if i not in existentes]
    sobran = list(existentes - deseados.keys())
    if sobran:
        almacen.delete(ids=sobran)
    if nuevos:
        almacen.add_documents([deseados[i] for i in nuevos], ids=nuevos)
    return len(nuevos), len(sobran)


if __name__ == "__main__":
    cfg = cargar_config()
    capitulos = cargar_corpus(cfg.corpus_dir)
    trozos = [t for c in capitulos for t in fragmentar(c)]
    almacen = abrir_almacen(crear_embeddings(cfg), cfg.indice_dir)
    nuevos, borrados = actualizar(almacen, trozos, cfg.modelo_embeddings)
    print(f"Índice: {len(trozos)} trozos ({nuevos} nuevos, {borrados} borrados)")
```

El `__main__` guarda el corpus en `capitulos` para reutilizarlo después. El `v2` de la huella es una versión de la receta: si cambias los prefijos o la forma de armar el texto, súbelo y todo el índice se recalcula una vez.

Dos límites que conviene conocer. La cuota gratuita de embeddings de Gemini es de 100 textos por minuto y un tope diario; un reglamento de 13 trozos la roza apenas, pero un corpus grande debe indexarse en tandas, y al pasarte recibirás un error 429 (`RESOURCE_EXHAUSTED`) que no se arregla reintentando de inmediato. Y el índice solo se actualiza a mano, con este comando: el servicio nunca lo hace por su cuenta, porque cuesta llamadas pagas y exige la clave.

## En el proyecto

Queda creado `src/consulta_aromos/indice.py`. Con `GEMINI_API_KEY` en tu `.env` (que `cargar_config()` lee) o en el entorno, corre dos veces el indexador:

```bash
uv run python -m consulta_aromos.indice
uv run python -m consulta_aromos.indice
```

```text
Índice: 13 trozos (13 nuevos, 0 borrados)
Índice: 13 trozos (0 nuevos, 0 borrados)
```

La segunda corrida no calcula nada: todo estaba al día. Comprueba la actualización incremental: cambia `$300` por `$350` en `corpus/reglamento/multas.md` y corre de nuevo; debe decir `(1 nuevos, 1 borrados)`, porque solo el trozo de atraso cambió. Devuelve `$300`, corre otra vez (`1 nuevos, 1 borrados`) y una más (`0 nuevos, 0 borrados`). La carpeta `indice/` contiene `chroma.sqlite3` y una subcarpeta con los vectores; está en el `.gitignore` y se puede borrar y regenerar cuando quieras.
