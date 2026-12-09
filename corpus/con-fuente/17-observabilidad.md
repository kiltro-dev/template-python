---
id: observabilidad
titulo: "Observabilidad: trazas, latencia, tokens y costo por consulta"
orden: 17
modulo: calidad
resumen: "Observar un servicio es poder responder qué pasó con una consulta concreta. Cada petición lleva un trace_id (en una ContextVar y en la cabecera X-Request-ID), el servicio escribe un registro JSON por consulta con latencia, tokens, costo, citas y la huella del prompt, y jamás el texto de la pregunta. Con el trace_id se reconstruye una consulta lenta o fallida."
palabras: [observabilidad, traza, trace_id, latencia, logging, x-request-id]
---

Alguien reporta: «le pregunté algo al asistente y se demoró mucho». Para ayudarle necesitas saber **qué pasó con esa consulta**: cuánto tardó, cuántos tokens gastó, si falló y en qué paso. Un `print` no alcanza: mezcla líneas de todas las consultas, no se puede filtrar y suele filtrar también lo que la persona escribió. **Observabilidad** es dejar registros estructurados que respondan esas preguntas sin exponer datos personales.

## Un registro JSON por consulta

Un registro **estructurado** es una línea de JSON con campos con nombre. Se lee a ojo, y una herramienta puede filtrar y sumar miles de líneas. Cada consulta respondida deja una:

```json
{"ts": "2026-12-09T17:51:27.621+00:00", "evento": "consulta_respondida", "nivel": "INFO", "trace_id": "prueba-0001", "ms": 22609, "tokens": 248, "costo_usd": 4.2e-05, "citas": 1, "prompt": "c69f81bea9"}
```

Lo que **no** está importa tanto como lo que está: ni la pregunta, ni la respuesta, ni la sesión. Si algún día hay que depurar con el texto, se hace en un entorno aparte y con consentimiento, no en el registro de producción. Lo que sí está: `ms` (latencia total), `tokens` y `costo_usd` (de la lección 4), cuántas `citas` salieron y la `huella` del prompt que las produjo, para saber con qué versión de las instrucciones se respondió.

## trace_id: el hilo que une las líneas

Un **trace_id** identifica una consulta de principio a fin: todas sus líneas lo llevan, y filtrar por él devuelve su **traza** completa. Vive en una `ContextVar`, que funciona como un post-it pegado a la petición en curso: cada petición tiene el suyo aunque haya cien a la vez, y cualquier función puede leerlo sin recibirlo por parámetro.

Un **middleware** (código que envuelve cada petición) lo fija al entrar. Si la petición trae la cabecera `X-Request-ID` con un formato razonable, la reutiliza, y así quien llama puede correlacionar su propio registro con el tuyo; si no, genera uno nuevo. Al salir, lo devuelve en la cabecera de la respuesta. Un valor de la cabecera es dato de entrada no confiable: se acepta solo si cumple un patrón (letras, números y guion, de 8 a 64), porque terminará escrito en tus registros.

## observabilidad.py

Crea `src/consulta_aromos/observabilidad.py`. El formateador agrega la hora, el evento, el nivel y el `trace_id` a los campos de cada registro:

```python
"""Registro JSON, trace_id por petición y costo por consulta."""
import contextvars
import json
import logging
import sys
from datetime import datetime, timezone

trace_id: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")

class FormatoJson(logging.Formatter):
    def format(self, registro: logging.LogRecord) -> str:
        linea = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "evento": registro.getMessage(),
            "nivel": registro.levelname,
            "trace_id": trace_id.get(),
            **getattr(registro, "campos", {}),
        }
        return json.dumps(linea, ensure_ascii=False)


def configurar_registro() -> logging.Logger:
    log = logging.getLogger("consulta_aromos")
    if not log.handlers:
        manejador = logging.StreamHandler(sys.stdout)
        manejador.setFormatter(FormatoJson())
        log.addHandler(manejador)
        log.setLevel(logging.INFO)
    return log
```

`configurar_registro()` se llama una vez; la pregunta «¿ya tiene manejador?» evita duplicar líneas si se llama dos veces.

## La huella del prompt

El prompt es código: un cambio de una palabra puede cambiar las respuestas. Para saber con qué versión se produjo cada una, agrega al final de `prompt.py`:

```python
def huella_prompt() -> str:
    """Identifica la versión del prompt: cambia si cambia una sola palabra de la instrucción."""
    return hashlib.sha256(INSTRUCCION.encode()).hexdigest()[:10]
```

Y `import hashlib` al comienzo del archivo. La huella queda en cada registro; la lección 18 explica cómo se usa para gobernar los cambios.

## api.py con trazas

Actualiza `api.py`. Cambian los imports (`re`, `time`, `uuid`, `Request` y las piezas nuevas), aparece el middleware y la pregunta registra su evento, éxito o fallo. Queda así completo:

```python
"""La API de Consulta Aromos: la cadena con memoria, como servicio HTTP."""
import re
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from consulta_aromos.cadena import ErrorPaso, construir_cadena
from consulta_aromos.config import cargar_config
from consulta_aromos.costo import Presupuesto, PresupuestoAgotado, costo_usd, medir_uso, tokens
from consulta_aromos.indice import abrir_almacen, crear_embeddings
from consulta_aromos.memoria import Memoria, crear_reformulador
from consulta_aromos.modelo import crear_modelo
from consulta_aromos.observabilidad import configurar_registro, trace_id
from consulta_aromos.prompt import huella_prompt
from consulta_aromos.recuperar import crear_recuperador

ID_ACEPTABLE = re.compile(r"[A-Za-z0-9-]{8,64}")
log = configurar_registro()


class Pregunta(BaseModel):
    texto: str = Field(min_length=3, max_length=500)
    sesion: str = Field(pattern=r"^[A-Za-z0-9_-]{8,64}$")


class RespuestaApi(BaseModel):
    texto: str
    citas: list[str]


def crear_app(memoria: Memoria | None = None, presupuesto: Presupuesto | None = None) -> FastAPI:
    app = FastAPI(title="Consulta Aromos")
    app.state.memoria = memoria
    presupuesto = presupuesto or Presupuesto(cargar_config().presupuesto_usd)

    @app.middleware("http")
    async def poner_trace_id(request: Request, call_next):
        propuesto = request.headers.get("X-Request-ID", "")
        trace_id.set(propuesto if ID_ACEPTABLE.fullmatch(propuesto) else uuid.uuid4().hex)
        respuesta = await call_next(request)
        respuesta.headers["X-Request-ID"] = trace_id.get()
        return respuesta

    def la_memoria() -> Memoria:
        if app.state.memoria is None:  # se arma al primer uso: importar el módulo no llama a nadie
            cfg = cargar_config()
            modelo = crear_modelo(cfg)
            recuperador = crear_recuperador(abrir_almacen(crear_embeddings(cfg), cfg.indice_dir))
            app.state.memoria = Memoria(
                construir_cadena(modelo, recuperador, crear_reformulador(modelo))
            )
        return app.state.memoria

    @app.get("/estado")
    def estado() -> dict:
        return {"estado": "ok"}

    @app.post("/preguntas", response_model=RespuestaApi)
    def preguntar(pregunta: Pregunta) -> dict:
        try:
            presupuesto.comprobar()
        except PresupuestoAgotado as error:
            raise HTTPException(status_code=503, detail="presupuesto agotado") from error
        inicio = time.perf_counter()
        try:
            with medir_uso() as uso:
                respuesta = la_memoria().preguntar(pregunta.texto, pregunta.sesion)
        except ErrorPaso as error:
            log.error("consulta_fallida", extra={"campos": {"paso": error.paso}})
            raise HTTPException(status_code=502, detail=str(error)) from error
        presupuesto.registrar(uso.usage_metadata)
        log.info("consulta_respondida", extra={"campos": {
            "ms": round((time.perf_counter() - inicio) * 1000),
            "tokens": tokens(uso.usage_metadata),
            "costo_usd": costo_usd(uso.usage_metadata),
            "citas": len(respuesta["citas"]),
            "prompt": huella_prompt(),
        }})
        return respuesta

    @app.delete("/sesiones/{sesion}", status_code=204)
    def olvidar(sesion: str) -> None:
        la_memoria().olvidar(sesion)

    return app


app = crear_app()
```

Dos detalles. El registro de un fallo (`consulta_fallida`) dice solo el **paso** que falló, no el texto de la pregunta. Y el costo y los tokens salen del mismo `uso` que alimenta el presupuesto: una sola medición, dos usos.

## Pruebas de observabilidad

Crea `tests/test_observabilidad.py`:

```python
import json

from fastapi.testclient import TestClient

from consulta_aromos.api import crear_app
from consulta_aromos.cadena import construir_cadena
from consulta_aromos.memoria import Memoria
from consulta_aromos.recuperar import crear_recuperador
from tests.conftest import ModeloEco


def cliente(almacen):
    cadena = construir_cadena(ModeloEco(), crear_recuperador(almacen, umbral=-1.0))
    return TestClient(crear_app(Memoria(cadena)))


def test_el_trace_id_pedido_vuelve_en_la_cabecera(almacen):
    r = cliente(almacen).get("/estado", headers={"X-Request-ID": "prueba-0001"})
    assert r.headers["x-request-id"] == "prueba-0001"


def test_un_trace_id_invalido_se_reemplaza(almacen):
    r = cliente(almacen).get("/estado", headers={"X-Request-ID": "x y"})
    assert len(r.headers["x-request-id"]) == 32


def test_el_registro_no_trae_el_texto_de_la_pregunta(almacen, caplog):
    with caplog.at_level("INFO", logger="consulta_aromos"):
        cliente(almacen).post("/preguntas", json={"texto": "¿cuánto es la multa?", "sesion": "ana-00001"})
    registro = next(r for r in caplog.records if r.getMessage() == "consulta_respondida")
    assert {"ms", "tokens", "costo_usd", "citas", "prompt"} <= set(registro.campos)
    assert "multa" not in json.dumps(registro.campos)
```

La última prueba comprueba la promesa central: ningún campo del registro contiene la pregunta.

## En el proyecto

Quedan actualizados `observabilidad.py`, `prompt.py` y `api.py`, y creada `tests/test_observabilidad.py`. Corre las pruebas (`uv run pytest -q`: `19 passed`). Luego arranca el servidor y haz una pregunta con un identificador propio (necesita clave e índice):

```bash
uv run uvicorn consulta_aromos.api:app --port 8000 > servicio.log 2>&1
```

La redirección `> servicio.log 2>&1` guarda en `servicio.log` todo lo que el servidor escribe (la salida normal y los errores), así que no verás las líneas en la terminal: ábrelas con `tail -f servicio.log` en otra.

```bash
curl -s -i -X POST localhost:8000/preguntas -H 'content-type: application/json' -H 'X-Request-ID: prueba-0001' \
  -d '{"texto": "¿Cuántos libros puedo llevar a la casa?", "sesion": "ana-0001-demo"}' | grep -i x-request-id
```

```text
x-request-id: prueba-0001
```

En la terminal del servidor aparece una línea `consulta_respondida` con `"trace_id": "prueba-0001"`, `ms`, `tokens` (cientos) y `costo_usd` (del orden de 0,0001) y sin el texto de la pregunta. Repite la llamada con `-H 'X-Request-ID: x y'` (un id inválido): la respuesta trae un identificador nuevo de 32 caracteres. Y para filtrar la traza de una consulta, vuelca los registros del servidor a un archivo (`servicio.log`) y busca su id con `grep '"trace_id": "prueba-0001"' servicio.log`. Si tienes `jq`, `grep ... | jq -c '{evento, ms, tokens}'` los resume; sin `jq`, el `grep` basta. Para contar cuántas consultas terminaron en abstención, `jq -s 'map(select(.citas == 0)) | length' servicio.log`, o sin `jq`: `grep -c '"citas": 0' servicio.log`.
