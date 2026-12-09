---
id: contenedores
titulo: "Contenedores: Docker y compose para Consulta Aromos"
orden: 14
modulo: servicio
resumen: "Una imagen de Docker empaqueta el servicio con sus dependencias exactas (uv sync --locked) y un contenedor lo ejecuta sin privilegios. El orden del Dockerfile decide el caché, la clave llega por env_file y nunca entra a la imagen, el índice de Chroma vive en un volumen y un chequeo de salud dice si el servicio atiende."
palabras: [docker, contenedor, compose, dockerfile, volumen]
---

«En mi máquina funciona» deja de ser un problema cuando la máquina viaja con el programa. Una **imagen** de Docker es el resultado de `docker build`: guarda todo lo que `uvicorn consulta_aromos.api:app` necesita para arrancar sin instalar nada. Un **contenedor** es esa imagen en marcha: Consulta Aromos corriendo en su propio espacio, con un disco de usar y tirar. El **Dockerfile** lista los pasos para fabricar la imagen, y **Docker Compose** (`compose.yaml`) declara qué contenedores y volúmenes forman el sistema y cómo se conectan.

## El Dockerfile en dos tiempos

```dockerfile
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY README.md ./
COPY src ./src
COPY corpus ./corpus
RUN uv sync --locked --no-dev

RUN adduser --system --group aromos && mkdir /app/indice && chown aromos /app/indice
USER aromos
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=4s --start-period=20s --retries=3 \
  CMD ["python", "-m", "consulta_aromos.chequeo"]
CMD ["uvicorn", "consulta_aromos.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

Docker guarda el resultado de cada paso y, al reconstruir, reaprovecha los que no cambiaron; por eso el **orden decide cuánto esperas**. Primero entran solo `pyproject.toml` y `uv.lock` y se instalan las dependencias (LangChain, Chroma y compañía pesan cientos de megas); después entra el código. Si editas `cadena.py`, las dependencias no se reinstalan. `--locked` hace que el build falle si `uv.lock` no coincide con `pyproject.toml`, en vez de instalar versiones distintas a las que probaste. Compruébalo: construye, edita `cadena.py`, vuelve a construir; el paso `uv sync --no-install-project` sale `CACHED` y el trabajo nuevo empieza en `COPY src`. El segundo `uv sync` instala el paquete del proyecto ya con su código.

## Un usuario sin privilegios

Sin `USER`, uvicorn corre como root dentro del contenedor: quien lograra ejecutar código a través de la API podría reescribir `/app`. Con `adduser --system --group aromos`, el servicio corre como un usuario de sistema sin contraseña ni acceso a una consola, y no puede escribir en `/app`. La única carpeta donde sí puede escribir es `/app/indice`, que el `chown` le entrega: Chroma escribe en su carpeta incluso al leer (usa SQLite), así que montarla de solo lectura haría fallar la búsqueda.

## El índice vive en un volumen

El índice no entra a la imagen: se genera con la clave (cuesta llamadas pagas) y cambia cuando cambia el reglamento. Un **volumen** de Docker es una carpeta que sobrevive a los contenedores. El índice se guarda en uno, y se llena con el mismo comando de la lección 7, ejecutado **dentro** del contenedor, de modo que usa la misma versión de todo:

```yaml
name: consulta-aromos
services:
  servicio:
    build: .
    env_file: .env
    ports:
      - "8001:8000"
    volumes:
      - indice:/app/indice
    restart: unless-stopped
volumes:
  indice:
```

`env_file: .env` entrega las variables al contenedor **al arrancarlo**: la clave nunca se escribe en la imagen. El puerto `8001:8000` publica el 8000 del contenedor en el 8001 de tu máquina (el 8000 suele estar ocupado por el uvicorn de desarrollo). `docker compose down` apaga y borra el contenedor, pero conserva el volumen y su índice; `docker compose down -v` borra también el volumen.

## .dockerignore y la clave fuera del build

Docker recibe la carpeta del proyecto como **contexto** del build; `.dockerignore` decide qué se queda afuera:

```text
.env
.git
.venv
**/__pycache__
.pytest_cache
indice
tests
evals
```

Queda afuera lo secreto (`.env`), lo que se regenera y lo que no se ejecuta en producción. Trata la imagen como algo que podrías publicar: todo lo que entra al build lo verá quien la descargue. El corpus sí entra: el reglamento no es secreto, y el contenedor lo necesita para reconstruir el índice.

## Un chequeo de salud que se puede probar

El `HEALTHCHECK` le pregunta al contenedor cada tanto si sigue atendiendo. Consulta Aromos usa un módulo propio, `src/consulta_aromos/chequeo.py`, que sale con 0 si `/estado` contesta y con 1 si no:

```python
"""Comprobación de salud para Docker: sale con 0 si la API responde."""
import sys
import urllib.request

try:
    urllib.request.urlopen("http://127.0.0.1:8000/estado", timeout=3)
except OSError:
    sys.exit(1)
```

`/estado` no llama a Gemini, así que el chequeo no gasta cuota. Tras tres respuestas fallidas seguidas, Docker marca el contenedor `unhealthy`.

## En el proyecto

Esta lección crea `Dockerfile`, `.dockerignore`, `compose.yaml` y `src/consulta_aromos/chequeo.py`. Con el servicio apagado, `uv run python -m consulta_aromos.chequeo; echo $?` imprime `1`.

Luego, desde un clon limpio, para comprobar que todo lo necesario está en git. Un clon solo trae lo que está en git, y hasta ahora no has guardado nada: primero haz un commit de todo el proyecto (el `.gitignore` de la lección 2 deja fuera `.env` e `indice/`, y eso es lo que queremos) y clónalo desde la raíz del proyecto, donde `.` es el repositorio de origen:

```bash
git status --short                        # revisa qué entra: sin scripts de prueba sueltos
git add . && git commit -m "Consulta Aromos hasta la lección 14"
git clone . /tmp/aromos-limpio && cd /tmp/aromos-limpio
cp .env.example .env                      # escribe aquí tu GEMINI_API_KEY
docker compose build
docker compose run --rm servicio python -m consulta_aromos.indice
docker compose up --wait -d
curl -s localhost:8001/estado
docker compose exec servicio id -un
docker compose ps servicio --format '{{.Health}}'
curl -s -X POST localhost:8001/preguntas -H 'content-type: application/json' \
  -d '{"texto": "¿Cuánto es la multa por atraso?", "sesion": "ana-0001-demo"}'
docker compose down
```

Salida esperada, en orden (la redacción de la respuesta varía):

```text
Índice: 13 trozos (13 nuevos, 0 borrados)
{"estado":"ok"}
aromos
healthy
{"texto":"Cada libro devuelto fuera de plazo paga una multa de $300 por día hábil de atraso.","citas":["multas#atraso"]}
```

`aromos` confirma que el servicio no corre como root, y `healthy` que el chequeo funciona. Si `docker compose up` falla porque el puerto 8001 está ocupado, cambia el primer número en `compose.yaml`. Al terminar, `docker compose down -v` borra el volumen del índice de este clon.

### Tu README: lo que acabas de hacer a mano

Los comandos del clon limpio son, casi palabra por palabra, lo que debe decir el `README.md` del proyecto: quien lo abra por primera vez (tú en seis meses, o quien lo pruebe) no debería necesitar nada más. Un esqueleto de unas quince líneas:

```markdown
# Consulta Aromos

Asistente que responde preguntas sobre el reglamento de la Biblioteca Los Aromos (ficticia) y cita la sección de donde sale cada respuesta.

## Requisitos
Python 3.12, uv, Docker y una clave de la API de Gemini.

## Puesta en marcha
1. `cp .env.example .env` y escribe tu clave en `.env`.
2. `docker compose build`
3. `docker compose run --rm servicio python -m consulta_aromos.indice` (arma el índice)
4. `docker compose up --wait -d`
5. `curl -s localhost:8001/estado`

## Dónde está cada cosa
`corpus/reglamento/` (fuente de verdad), `src/consulta_aromos/` (código), `tests/` (`uv run pytest -q`), `evals/` (evaluación).
```

Completa el `README.md` que creó `uv init` con ese esqueleto; las lecciones 16 y 18 le agregan los límites de la evaluación y los de seguridad.

