---
id: recuperacion
titulo: "Recuperación: elegir qué trozos ve el modelo"
orden: 8
modulo: respuesta
resumen: "El recuperador de Chroma devuelve los k trozos más cercanos a la pregunta, pero siempre trae k aunque ninguno sirva. Un umbral de relevancia separa lo parecido de verdad de lo menos malo; si ningún trozo lo alcanza, la lista queda vacía y el asistente se abstiene. El umbral se calibra con preguntas con y sin respuesta, no se adivina."
palabras: [recuperacion, busqueda semantica, top-k, umbral, bm25, hibrid, retriever]
---

Con el índice listo, el **recuperador** (*retriever*) responde a una pregunta con los trozos que más se parecen. En LangChain es una pieza más: recibe una pregunta (`invoke`) y devuelve una lista de `Document`. Se obtiene del índice con `as_retriever`, y eso lo hace compatible con las cadenas que armarás en la lección 10.

## Top-k: siempre trae k

La búsqueda por vecinos cercanos trae los **k** trozos más parecidos. Con `k = 3`, tres trozos. El problema: los trae aunque ninguno sirva. Pregúntale «¿Tienen cafetería?» a un reglamento que no habla de cafeterías y devolverá los tres trozos «menos malos»; si se los entregas al modelo, o los ignora (en el mejor caso) o inventa una respuesta con ellos. Los puntajes de relevancia (`1 − distancia`, de 0 a 1) cuentan la historia:

En estos fragmentos, `almacen = abrir_almacen(crear_embeddings(cfg), cfg.indice_dir)` con `cfg = cargar_config()`:

```python
for pregunta in ["¿Cuántos libros puedo llevar a la casa?", "¿Tienen cafetería?"]:
    pares = almacen.similarity_search_with_relevance_scores(pregunta, k=3)
    print(pregunta, [(round(puntaje, 2), d.metadata["fuente"]) for d, puntaje in pares])
```

```text
¿Cuántos libros puedo llevar a la casa? [(0.78, 'prestamos#prestamo-a-domicilio'), (0.67, 'prestamos#renovacion'), (0.67, 'carne#como-obtenerlo')]
¿Tienen cafetería? [(0.68, 'computadores#wifi'), (0.65, 'carne#vigencia'), (0.64, 'horario#horario-de-atencion')]
```

El mejor trozo de la primera pregunta puntúa claramente más que el segundo y que cualquiera de la cafetería. Cuando la pregunta tiene respuesta, destaca uno; cuando no, el mejor puntaje es mediocre y no destaca.

## El umbral

Un **umbral** de relevancia fija el mínimo: los trozos bajo ese puntaje se descartan, y si no queda ninguno, el recuperador devuelve una lista vacía. Esa lista vacía es la señal para **abstenerse**: no llamar al modelo y contestar «El reglamento no dice nada sobre eso». LangChain lo ofrece como un tipo de búsqueda:

```python
def crear_recuperador(almacen: Chroma, k: int = K, umbral: float = UMBRAL) -> VectorStoreRetriever:
    return almacen.as_retriever(
        search_type="similarity_score_threshold",
        search_kwargs={"k": k, "score_threshold": umbral},
    )
```

Crea `src/consulta_aromos/recuperar.py` con ese código, los imports de `Chroma` y `VectorStoreRetriever`, y las constantes:

```python
"""El recuperador: los trozos más parecidos a la pregunta, o ninguno."""
from langchain_chroma import Chroma
from langchain_core.vectorstores import VectorStoreRetriever

UMBRAL = 0.70  # calibrado en la lección de evaluación
K = 3
```

Con ese umbral (con el mismo `almacen`):

```python
recuperador = crear_recuperador(almacen)
print([d.metadata["fuente"] for d in recuperador.invoke("¿Cuántos libros puedo llevar a la casa?")])
print(recuperador.invoke("¿Tienen cafetería?"))
```

```text
['prestamos#prestamo-a-domicilio']
[]
```

La primera pregunta pasa de tres trozos a uno solo, el correcto; la segunda devuelve una lista vacía. (LangChain imprime además un aviso informativo cuando no queda ningún trozo sobre el umbral; es normal.)

## Cómo se calibra

El número `0.70` no es mágico: sale de medir. Se juntan preguntas que el reglamento responde y otras que no, se guarda el **mejor puntaje de cada una** y se busca un valor que separe los dos grupos. Con este reglamento y estos embeddings, las preguntas con respuesta tienen su mejor trozo entre 0,72 y 0,86, y las que no tienen respuesta, entre 0,63 y 0,69; el punto medio, 0,70, es el umbral. La lección 16 arma ese conjunto y el script de calibración.

Si los grupos se traslapan, ningún umbral los separa: más alto, abstenciones de más; más bajo, trozos inútiles. Y el valor es de **esta** combinación de modelo, prefijos, tamaño de trozo y reglamento: si cambias cualquiera, se recalibra. Por eso el umbral vive como constante con un comentario, no escondido dentro de una función.

Otros tipos de búsqueda de `as_retriever` existen: `similarity` (la básica, siempre k) y `mmr`, que reduce trozos repetidos entre sí. Para un reglamento corto con trozos distintos, el umbral es lo que marca la diferencia.

## En el proyecto

Queda creado `src/consulta_aromos/recuperar.py`. Comprueba las dos preguntas de arriba contra tu índice real (necesita la clave y el índice de la lección 7):

```bash
uv run python -c "
from consulta_aromos.config import cargar_config
from consulta_aromos.indice import abrir_almacen, crear_embeddings
from consulta_aromos.recuperar import crear_recuperador
cfg = cargar_config()
r = crear_recuperador(abrir_almacen(crear_embeddings(cfg), cfg.indice_dir))
print([d.metadata['fuente'] for d in r.invoke('¿Cuántos libros puedo llevar a la casa?')])
print(r.invoke('¿Tienen cafetería?'))"
```

Salida esperada (el aviso de LangChain sobre «no relevant docs» puede aparecer antes):

```text
['prestamos#prestamo-a-domicilio']
[]
```
