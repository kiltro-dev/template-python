---
id: chunking
titulo: "Chunking: partir texto para RAG"
orden: 6
modulo: datos
resumen: "El chunking parte los documentos en trozos que se recuperan por separado. Un chunk de 200 caracteres muestra el principio: cortar a ciegas rompe frases, así que RecursiveCharacterTextSplitter respeta párrafos y MarkdownHeaderTextSplitter respeta las secciones. Consulta Aromos parte por sección, limita el tamaño con un solape y guarda la fuente de cada trozo en sus metadatos."
palabras: [chunk, fragment, trozo, solapamiento, splitter, overlap]
---

El recuperador no devuelve documentos enteros sino **trozos** (*chunks*). Si el trozo es muy grande, arrastra texto que no tiene que ver con la pregunta y diluye lo importante; si es muy pequeño, queda sin contexto («siete días» ¿de qué?). Elegir el tamaño del chunk es compromiso entre precisión y contexto, y se ajusta midiendo (lección 16), no por intuición.

## El corte a ciegas

La salida más simple es cortar cada 200 caracteres. Con el capítulo de préstamos (369 caracteres):

```python
from consulta_aromos.config import cargar_config
from consulta_aromos.corpus import cargar_corpus

capitulos = {c.encabezado.id: c for c in cargar_corpus(cargar_config().corpus_dir)}
cuerpo = capitulos["prestamos"].cuerpo
print([len(cuerpo[i:i + 200]) for i in range(0, len(cuerpo), 200)])
print(repr(cuerpo[:200][-35:]))
```

```text
[200, 169]
', por 7 días más, siempre que nadie'
```

El primer trozo termina en «siempre que nadie»: la frase quedó cortada y la condición de la renovación vive en el trozo siguiente. Quien recupere solo el primero leerá que se renueva «por 7 días más» sin la restricción. El corte debe respetar el sentido del texto.

## RecursiveCharacterTextSplitter

LangChain trae cortadores en el paquete `langchain-text-splitters`. El más usado, `RecursiveCharacterTextSplitter`, intenta cortar primero por separadores grandes (párrafos, `\n\n`), luego por líneas, luego por espacios y, solo si no hay más remedio, por caracteres. Así los trozos terminan donde el texto ya iba a hacer una pausa. Dos parámetros lo gobiernan:

- `chunk_size`: tamaño máximo de un trozo, en caracteres.
- `chunk_overlap`: cuántos caracteres del final de un trozo se repiten al inicio del siguiente. Ese **solape** evita que una idea quede partida justo en el borde.

```python
from langchain_text_splitters import RecursiveCharacterTextSplitter

for tamano, solape in [(200, 0), (200, 40)]:
    trozos = RecursiveCharacterTextSplitter(chunk_size=tamano, chunk_overlap=solape).split_text(cuerpo)
    print(tamano, solape, [len(t) for t in trozos])
```

```text
200 0 [126, 118, 121]
200 40 [126, 133, 142]
```

Con 200 caracteres cortó en tres trozos, todos por debajo del máximo, porque en cada caso se detuvo en un párrafo. El solape de 40 hizo crecer los trozos 2 y 3: ahora empiezan repitiendo el título «## Renovación» del trozo anterior. Un solape grande multiplica los trozos y el costo de indexarlos; uno de cero corre el riesgo del borde. Entre el 10 % y el 20 % del tamaño suele bastar.

## MarkdownHeaderTextSplitter: respetar la estructura

El reglamento ya viene dividido por quien lo escribió: cada sección `## Título` es una unidad de sentido. `MarkdownHeaderTextSplitter` parte por esos encabezados y guarda el título de la sección en los **metadatos** del trozo:

```python
from langchain_text_splitters import MarkdownHeaderTextSplitter

secciones = MarkdownHeaderTextSplitter([("##", "seccion")]).split_text(cuerpo)
print([(d.metadata["seccion"], len(d.page_content)) for d in secciones])
```

```text
[('Préstamo a domicilio', 86), ('Renovación', 97), ('Consulta en sala', 121)]
```

Cada sección es un `Document`, el objeto básico de LangChain para un texto con metadatos: `page_content` (el texto) y `metadata` (un diccionario). Los metadatos viajan con el trozo hasta la respuesta, y de ellos saldrán las citas.

## La estrategia de Consulta Aromos

Combina ambos: primero parte por sección y, dentro de cada una, aplica el cortador recursivo solo para acotar las secciones que alguna vez se alarguen (400 caracteres con 60 de solape). Hoy ninguna sección del reglamento supera ese tamaño, así que cada sección es un trozo; el cortador es la red de seguridad para cuando el reglamento crezca.

Cada trozo recibe tres cosas más:

- una **fuente** estable, `capitulo#seccion` (por ejemplo `multas#atraso`), que será la cita;
- el título del capítulo y de la sección, como metadatos para mostrar;
- el texto precedido por «Capítulo › Sección», porque el significado de «hasta 3 libros» depende de saber que es «Préstamos › Préstamo a domicilio».

Crea `src/consulta_aromos/fragmentar.py`:

```python
"""Partir el reglamento en trozos con metadatos de fuente."""
import re
import unicodedata

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from consulta_aromos.corpus import Capitulo

TAMANO = 400
SOLAPE = 60


def _slug(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sin_tildes.lower()).strip("-")


def fragmentar(cap: Capitulo, tamano: int = TAMANO, solape: int = SOLAPE) -> list[Document]:
    por_seccion = MarkdownHeaderTextSplitter([("##", "seccion")]).split_text(cap.cuerpo)
    partir = RecursiveCharacterTextSplitter(chunk_size=tamano, chunk_overlap=solape)
    trozos = []
    for seccion in por_seccion:
        titulo = seccion.metadata.get("seccion", cap.encabezado.titulo)
        fuente = f"{cap.encabezado.id}#{_slug(titulo)}"
        for i, texto in enumerate(partir.split_text(seccion.page_content)):
            trozos.append(Document(
                page_content=f"{cap.encabezado.titulo} › {titulo}\n\n{texto}",
                metadata={"fuente": fuente, "capitulo": cap.encabezado.titulo, "seccion": titulo, "parte": i},
            ))
    return trozos
```

El slug quita tildes y signos: «Cómo obtenerlo» se vuelve `como-obtenerlo`. Si renombras una sección, su fuente cambia y las citas viejas dejan de coincidir; por eso conviene decidir los títulos con cuidado.

## En el proyecto

Queda creado `src/consulta_aromos/fragmentar.py`. Cuenta los trozos del reglamento de ejemplo:

```bash
uv run python -c "
from statistics import median
from consulta_aromos.config import cargar_config
from consulta_aromos.corpus import cargar_corpus
from consulta_aromos.fragmentar import fragmentar
trozos = [t for c in cargar_corpus(cargar_config().corpus_dir) for t in fragmentar(c)]
largos = [len(t.page_content) for t in trozos]
print(f'{len(trozos)} trozos | mín {min(largos)}, mediana {median(largos):.0f}, máx {max(largos)}')
print(trozos[0].metadata)"
```

Salida esperada con el reglamento de la lección 5:

```text
13 trozos | mín 84, mediana 110, máx 151
{'fuente': 'carne#como-obtenerlo', 'capitulo': 'Carné', 'seccion': 'Cómo obtenerlo', 'parte': 0}
```

Si los números difieren, revisa que copiaste los seis archivos del reglamento tal cual. Un reglamento real tendría secciones más largas y más trozos; el método es el mismo.
