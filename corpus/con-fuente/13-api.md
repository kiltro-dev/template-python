---
id: api
titulo: "API con FastAPI: el asistente como servicio"
orden: 13
modulo: servicio
resumen: "FastAPI expone la cadena con memoria como servicio HTTP: POST /preguntas recibe el texto y una sesión validados con Pydantic, DELETE /sesiones/{sesion} borra el historial y GET /estado dice que el servicio vive sin llamar a ningún proveedor. Un fallo en un paso de la cadena se traduce a 502 y el presupuesto agotado a 503, sin filtrar detalles internos."
palabras: [fastapi, endpoint, pydantic, "422", "502", "503"]
---

Hasta ahora el asistente se usa desde scripts. Para que una página web o una aplicación lo use, hace falta un **servicio**: un programa que escucha peticiones HTTP y responde. FastAPI lo hace con poco código y valida cada entrada con los mismos modelos Pydantic que ya conoces.

## Los endpoints

Un **endpoint** es una dirección más un verbo HTTP. Los de Consulta Aromos:

| Endpoint | Para qué | Respuesta |
|---|---|---|
| `GET /estado` | ¿Vive el servicio? No llama a ningún proveedor | `200` `{"estado": "ok"}` |
| `POST /preguntas` | Hacer una pregunta dentro de una sesión | `200` `{"texto", "citas"}` |
| `DELETE /sesiones/{sesion}` | Olvidar el historial de una sesión | `204` sin cuerpo |

Los nombres son sustantivos y el verbo dice la acción: `POST` crea una consulta, `DELETE` borra una sesión. Elige los tuyos con un criterio y mantenlos.

## Validar la entrada: qué devuelve el servicio si la pregunta viene vacía

Todo lo que llega por la red es **no confiable**: puede venir vacío, gigante o con otra forma. Pydantic lo comprueba antes de que el código lo toque. Si la pregunta viene vacía (o de menos de 3 caracteres) o la entrada no cumple lo declarado, el servicio devuelve `422` con el detalle, sin llegar a la cadena (y sin gastar un token):

```python
class Pregunta(BaseModel):
    texto: str = Field(min_length=3, max_length=500)
    sesion: str = Field(pattern=r"^[A-Za-z0-9_-]{8,64}$")


class RespuestaApi(BaseModel):
    texto: str
    citas: list[str]
```

Los límites protegen: un texto de 500 caracteres cabe de sobra en una pregunta real, y acotarlo acota el costo y el riesgo de que alguien pegue un documento entero. El patrón de la sesión es el mismo que valida `Memoria` (lección 11): se verifica en la frontera y otra vez adentro. `response_model=RespuestaApi` hace que la respuesta tenga exactamente esos campos y los documente.

## Códigos de respuesta con significado

El código HTTP le dice al cliente qué pasó sin que tenga que leer el cuerpo:

- `200` todo bien; `204` hecho, sin nada que devolver.
- `422` la entrada no es válida: el cliente debe corregirla.
- `502` un servicio del que dependemos (el modelo, los embeddings) falló: no es culpa del cliente ni un error nuestro; puede reintentar.
- `503` no estamos atendiendo ahora: aquí, porque se alcanzó el presupuesto.

El mensaje de un `502` dice **qué paso** falló («falló el paso «generar»»), que es lo que sirve para operar, pero no copia el texto de la pregunta ni los detalles del proveedor. Eso es lo que `ErrorPaso` (lección 10) ya garantiza.

## Armar la app

Crea `src/consulta_aromos/api.py`:

```python
"""La API de Consulta Aromos: la cadena con memoria, como servicio HTTP."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from consulta_aromos.cadena import ErrorPaso, construir_cadena
from consulta_aromos.config import cargar_config
from consulta_aromos.costo import Presupuesto, PresupuestoAgotado, medir_uso
from consulta_aromos.indice import abrir_almacen, crear_embeddings
from consulta_aromos.memoria import Memoria, crear_reformulador
from consulta_aromos.modelo import crear_modelo
from consulta_aromos.recuperar import crear_recuperador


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
        try:
            with medir_uso() as uso:
                respuesta = la_memoria().preguntar(pregunta.texto, pregunta.sesion)
        except ErrorPaso as error:
            raise HTTPException(status_code=502, detail=str(error)) from error
        presupuesto.registrar(uso.usage_metadata)
        return respuesta

    @app.delete("/sesiones/{sesion}", status_code=204)
    def olvidar(sesion: str) -> None:
        la_memoria().olvidar(sesion)

    return app


app = crear_app()
```

Tres decisiones. **Una fábrica** (`crear_app`) en vez de una app global: las pruebas arman la app con una memoria falsa y sin red (lección 15). **Construcción perezosa**: la cadena se arma en la primera pregunta, así que importar el módulo, arrancar el servicio o consultar `/estado` no necesita la clave ni toca el índice. Y **el presupuesto se comprueba antes y se registra después** de cada pregunta, con el contador de la lección 4.

Las funciones son `def` y no `async def` a propósito: la cadena es código bloqueante (espera la red), y FastAPI ejecuta las `def` en un hilo aparte para no congelar el servicio.

## En el proyecto

Queda creado `src/consulta_aromos/api.py`. Arranca el servidor en una terminal:

```bash
uv run uvicorn consulta_aromos.api:app --port 8000
```

Y desde otra, prueba cada endpoint (los dos `curl` de preguntas necesitan clave e índice):

```bash
curl -s localhost:8000/estado
curl -s -X POST localhost:8000/preguntas -H 'content-type: application/json' \
  -d '{"texto": "¿Cuántos libros puedo llevar a la casa?", "sesion": "ana-0001-demo"}'
curl -s -X POST localhost:8000/preguntas -H 'content-type: application/json' \
  -d '{"texto": "¿Y por cuántos días?", "sesion": "ana-0001-demo"}'
curl -s -o /dev/null -w '%{http_code}\n' -X POST localhost:8000/preguntas -H 'content-type: application/json' \
  -d '{"texto": "ok", "sesion": "x"}'
curl -s -o /dev/null -w '%{http_code}\n' -X DELETE localhost:8000/sesiones/ana-0001-demo
```

```text
{"estado":"ok"}
{"texto":"Cada socio puede llevarse hasta 3 libros por 14 días, sin costo.","citas":["prestamos#prestamo-a-domicilio"]}
{"texto":"Puedes llevar los libros por 14 días.","citas":["prestamos#prestamo-a-domicilio"]}
422
204
```

La redacción de las respuestas varía. Fíjate en la segunda: se entendió «¿y por cuántos días?» porque la sesión `ana-0001-demo` recuerda la primera pregunta. FastAPI además documenta tu API sola: abre `http://localhost:8000/docs` en el navegador y verás los tres endpoints con sus campos. Detén el servidor con Ctrl+C.
