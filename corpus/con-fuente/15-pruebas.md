---
id: pruebas
titulo: "Pruebas: pytest sin internet y sin gastar"
orden: 15
modulo: calidad
resumen: "Las pruebas con pytest comprueban que el código hace lo que dice, sin red ni cuota: un modelo falso que cita el primer fragmento, embeddings falsos de LangChain y un índice Chroma en memoria. Una prueba que nunca falla no prueba nada, así que se comprueba rompiendo el código a propósito (mutantes) y viendo que alguna prueba lo detecta."
palabras: [pytest, prueba unitaria, pruebas, mock, mutante]
---

Las pruebas de este curso tienen una regla: **corren sin internet y sin gastar un token**. Así corren en cualquier máquina, en segundos y cuantas veces quieras, y un fallo siempre es del código, no de la red ni de la cuota. Lo que no pueden decirte es si el asistente responde bien (eso es la evaluación de la lección 16): solo que las piezas hacen lo que prometen.

## Qué se prueba y con qué se reemplaza lo que usa la red

Hay dos cosas que usan la red: el modelo y los embeddings. LangChain trae reemplazos para ambos:

- **Embeddings falsos**: `DeterministicFakeEmbedding(size=16)` devuelve, para cada texto, el mismo vector inventado siempre. No tienen significado, así que no sirven para medir si la búsqueda es buena, pero sí para probar que el índice, el recuperador y la cadena se conectan bien. Chroma sin `persist_directory` vive en memoria: no toca el disco.
- **Un modelo falso**: un objeto pequeño con el único método que la cadena usa, `with_structured_output`, que cita el primer fragmento que recibe, o falla si se lo pides. Es honesto sobre lo que es: un doble de prueba, no el modelo.

Las pruebas sirven porque el código recibe sus dependencias **por parámetro**: `construir_cadena(modelo, recuperador)` no sabe si el modelo es Gemini o un doble. Eso se decidió en las lecciones 10 y 13 pensando en este momento.

## conftest.py: lo compartido

`tests/conftest.py` guarda lo que varias pruebas necesitan. Una **fixture** es una función que `pytest` ejecuta para entregar un valor a las pruebas que lo piden por nombre:

```python
import pytest
from langchain_chroma import Chroma
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.runnables import RunnableLambda

from consulta_aromos.prompt import Respuesta


class ModeloEco:
    """Un modelo sin red: cita el primer fragmento que recibe, o falla si se le pide."""

    def __init__(self, falla: bool = False):
        self.falla = falla

    def with_structured_output(self, esquema):
        def responder(valor):
            if self.falla:
                raise TimeoutError("sin respuesta")
            texto = valor.to_messages()[-1].content  # el mensaje humano: fragmentos y pregunta
            fuente = texto.split("[", 1)[1].split("]", 1)[0]
            return Respuesta(texto=f"Según {fuente}.", citas=[fuente])
        return RunnableLambda(responder)


@pytest.fixture
def almacen():
    from langchain_core.documents import Document
    docs = [
        Document(page_content="Multa de $300 por día de atraso.", metadata={"fuente": "multas#atraso"}),
        Document(page_content="Abre de lunes a viernes.", metadata={"fuente": "horario#horario-de-atencion"}),
    ]
    almacen = Chroma(collection_name="pruebas", embedding_function=DeterministicFakeEmbedding(size=16),
                     collection_metadata={"hnsw:space": "cosine"})
    almacen.add_documents(docs, ids=["a", "b"])
    return almacen
```

Crea también `tests/__init__.py` vacío (para poder importar `tests.conftest`) y agrega al final de `pyproject.toml`:

```toml
[tool.pytest.ini_options]
# Los embeddings falsos de las pruebas dan puntajes negativos; no es un error del código.
filterwarnings = ["ignore:Relevance scores must be:UserWarning"]
```

## Las pruebas de la cadena, la memoria y la API

Cada prueba comprueba una cosa y su nombre dice cuál. La API se prueba con `TestClient`, que llama a la app sin levantar un servidor:

```python
import pytest
from fastapi.testclient import TestClient

from consulta_aromos.api import crear_app
from consulta_aromos.cadena import BIENVENIDA, ErrorPaso, construir_cadena, es_saludo
from consulta_aromos.memoria import Memoria
from consulta_aromos.prompt import SIN_RESPUESTA, Respuesta, validar_citas
from consulta_aromos.recuperar import crear_recuperador
from tests.conftest import ModeloEco


def cadena(almacen, modelo=None, umbral=-1.0):
    return construir_cadena(modelo or ModeloEco(), crear_recuperador(almacen, umbral=umbral))


def test_un_saludo_no_llama_al_modelo(almacen):
    r = cadena(almacen, ModeloEco(falla=True)).invoke({"pregunta": "¡Hola!"})
    assert r == {"texto": BIENVENIDA, "citas": []}


def test_sin_trozos_sobre_el_umbral_se_abstiene(almacen):
    r = cadena(almacen, umbral=0.99).invoke({"pregunta": "¿tienen cafetería?"})
    assert r == {"texto": SIN_RESPUESTA, "citas": []}


def test_la_respuesta_cita_un_fragmento_entregado(almacen):
    r = cadena(almacen).invoke({"pregunta": "¿cuánto es la multa?"})
    assert r["citas"][0] in {"multas#atraso", "horario#horario-de-atencion"}


def test_una_cita_inventada_se_descarta(almacen):
    docs = almacen.similarity_search("multa", k=1)
    r = validar_citas(Respuesta(texto="x", citas=["salas#inventada"]), docs)
    assert r.texto == SIN_RESPUESTA and r.citas == []


def test_si_el_modelo_falla_se_sabe_en_que_paso(almacen):
    with pytest.raises(ErrorPaso) as error:
        cadena(almacen, ModeloEco(falla=True)).invoke({"pregunta": "¿cuánto es la multa?"})
    assert error.value.paso == "generar"


def test_es_saludo_ignora_tildes_y_signos():
    assert es_saludo("¡Buenos días!") and not es_saludo("¿Buenos días de atención?")


def test_cada_sesion_guarda_su_propio_historial(almacen):
    memoria = Memoria(cadena(almacen))
    memoria.preguntar("¿cuánto es la multa?", "ana-00001")
    memoria.preguntar("¿y el horario?", "ana-00001")
    assert len(memoria.historial("ana-00001")) == 4
    assert memoria.historial("beto-0001") == []
    memoria.olvidar("ana-00001")
    assert memoria.historial("ana-00001") == []


def test_una_sesion_invalida_se_rechaza(almacen):
    with pytest.raises(ValueError):
        Memoria(cadena(almacen)).historial("../x")


def api(almacen, modelo=None):
    return TestClient(crear_app(Memoria(cadena(almacen, modelo))))


def test_api_responde_con_citas(almacen):
    r = api(almacen).post("/preguntas", json={"texto": "¿cuánto es la multa?", "sesion": "ana-00001"})
    assert r.status_code == 200 and r.json()["citas"]


def test_api_valida_la_entrada(almacen):
    r = api(almacen).post("/preguntas", json={"texto": "ok", "sesion": "x"})
    assert r.status_code == 422


def test_api_traduce_el_fallo_del_modelo_a_502(almacen):
    r = api(almacen, ModeloEco(falla=True)).post(
        "/preguntas", json={"texto": "¿cuánto es la multa?", "sesion": "ana-00001"})
    assert r.status_code == 502 and "generar" in r.json()["detail"]


def test_sin_presupuesto_la_api_responde_503(almacen):
    from consulta_aromos.costo import Presupuesto
    agotado = Presupuesto(limite_usd=0.0)
    cliente = TestClient(crear_app(Memoria(cadena(almacen)), agotado))
    r = cliente.post("/preguntas", json={"texto": "¿cuánto es la multa?", "sesion": "ana-00001"})
    assert r.status_code == 503
```

Tres pruebas merecen una mirada. `test_si_el_modelo_falla_se_sabe_en_que_paso` fija que un fallo del modelo se reporta como el paso `generar`, no como un error genérico. `test_una_cita_inventada_se_descarta` fija la regla central de la lección 9. Y `test_sin_presupuesto_la_api_responde_503` prueba el freno de gasto de la lección 4 sin gastar nada.

Y las del costo, que son aritmética pura:

```python
import pytest

from consulta_aromos.costo import Presupuesto, PresupuestoAgotado, costo_usd, tokens

USO = {"gemini-3.5-flash-lite": {"input_tokens": 1200, "output_tokens": 300, "total_tokens": 1500}}


def test_costo_de_una_llamada():
    assert costo_usd(USO) == 0.00024  # (1200 × 0,10 + 300 × 0,40) / 1 000 000


def test_un_modelo_sin_precio_no_suma():
    assert costo_usd({"otro": USO["gemini-3.5-flash-lite"]}) == 0.0


def test_tokens_totales():
    assert tokens(USO) == 1500


def test_el_presupuesto_corta_al_alcanzar_el_limite():
    presupuesto = Presupuesto(limite_usd=0.0003)
    presupuesto.comprobar()
    presupuesto.registrar(USO)
    presupuesto.comprobar()  # 0,00024 < 0,0003: aún alcanza
    presupuesto.registrar(USO)
    with pytest.raises(PresupuestoAgotado):
        presupuesto.comprobar()
```

## Mutantes a mano: ¿tus pruebas detectan algo?

Una prueba que pasa no demuestra que sea buena: tal vez pasaría aunque el código estuviera roto. Se comprueba **rompiendo el código a propósito**, un cambio a la vez (un **mutante**), y viendo si alguna prueba falla. Si ninguna falla, el mutante **sobrevive** y falta una prueba. Antes de cada mutante, corre todo y confirma que pasa; después de cada uno, **devuelve el cambio**.

1. En `prompt.py`, `validar_citas`: cambia `validas = [c for c in respuesta.citas if c in entregadas]` por `validas = list(respuesta.citas)`. Debe fallar `test_una_cita_inventada_se_descarta` (`1 failed, 15 passed`).
2. En `cadena.py`, `es_saludo`: quita `.strip(" ¡!¿?.")`. Deben fallar `test_un_saludo_no_llama_al_modelo` y `test_es_saludo_ignora_tildes_y_signos` (`2 failed, 14 passed`).
3. En `api.py`: cambia `status_code=502` por `status_code=500`. Debe fallar `test_api_traduce_el_fallo_del_modelo_a_502` (`1 failed, 15 passed`).

Si usas un editor que guarda y lo deshace en menos de un segundo, ejecuta cada mutante con `PYTHONDONTWRITEBYTECODE=1 uv run pytest -q`: Python puede reutilizar un `.pyc` viejo cuando el archivo cambió sin cambiar de tamaño.

## En el proyecto

Quedan creados `tests/__init__.py`, `tests/conftest.py`, `tests/test_cadena.py` y `tests/test_costo.py`, y la sección `[tool.pytest.ini_options]` en `pyproject.toml`. Corre todo, y hazlo también **sin conexión** (apaga el wifi o desconecta el cable): debe dar lo mismo.

```bash
uv run pytest -q
```

```text
................                                                         [100%]
16 passed in 1.5s
```

Luego aplica los tres mutantes de arriba, uno a la vez, y comprueba que cada uno falla como se dice.

Las lecciones 17 y 18 agregan sus propias pruebas.
