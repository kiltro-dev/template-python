---
id: proyecto
titulo: "El proyecto desde cero: repositorio, carpetas y configuración"
orden: 2
modulo: fundamentos
resumen: "Consulta Aromos se crea con uv init --app --package, que arma el repositorio git, el pyproject.toml y el src layout. Las dependencias de LangChain, LangGraph y Chroma se agregan con uv add, el reglamento vive en corpus/, el índice generado queda fuera de git y la clave va en .env, que git ignora."
palabras: [pyproject, carpetas, dependencias, entorno virtual, repositorio, dotenv, gitignore]
---

Hoy creas el repositorio de Consulta Aromos desde una carpeta vacía y dejas lista la estructura que usarán todas las lecciones. También decides dónde vive la configuración y cómo mantener la clave de la API fuera de git: corregirlo después cuesta mucho más que hacerlo bien desde el primer commit.

## Crear el repositorio con uv

uv administra proyectos de Python: crea el **entorno virtual** (la carpeta `.venv`, con el intérprete y las bibliotecas de este proyecto, separadas de las de otros), instala dependencias y ejecuta comandos.

```bash
mkdir consulta-aromos
cd consulta-aromos
uv init --app --package --python 3.12
```

`uv init` deja un repositorio git con su `.gitignore`, el `pyproject.toml` (la ficha del proyecto), `.python-version` y `src/consulta_aromos/__init__.py`. `--package` pone el código en `src/` y lo instala en el entorno del proyecto; no necesitas activar nada, porque `uv run` usa siempre ese entorno.

## Dependencias con uv add

```bash
uv add langchain langchain-google-genai langchain-chroma langchain-text-splitters langgraph
uv add pydantic python-dotenv pyyaml fastapi uvicorn
uv add --dev pytest httpx
```

- `langchain` trae las cadenas y los agentes, y `langchain-google-genai` conecta LangChain con Gemini (modelo de chat y embeddings).
- `langchain-chroma` y `langchain-text-splitters` dan el índice vectorial y los cortadores de texto.
- `langgraph` guarda el estado de las conversaciones y permite pausar a un agente para pedir aprobación.
- `pydantic` valida datos, `pyyaml` lee el encabezado de los documentos, `python-dotenv` carga el `.env`, y `fastapi` con `uvicorn` forman el servicio.
- `pytest` y `httpx` (para probar la API) van al grupo de desarrollo.

`uv add` anota cada paquete en `pyproject.toml` y fija las versiones exactas en `uv.lock`. Las versiones mínimas dependen del día; estas son de diciembre de 2026:

```toml
dependencies = [
    "fastapi>=0.166.0",
    "langchain>=1.5.3",
    "langchain-chroma>=1.2.0",
    "langchain-google-genai>=4.6.0",
    "langchain-text-splitters>=1.2.0",
    "langgraph>=1.3.0",
    "pydantic>=2.14.4",
    "python-dotenv>=1.2.4",
    "pyyaml>=6.0.4",
    "uvicorn>=0.56.0",
]
```

Ambos archivos van al repositorio: con `uv sync`, otra persona o el contenedor recrean el mismo entorno.

## Las carpetas y su porqué

```text
consulta-aromos/
├── pyproject.toml, uv.lock, .env.example, README.md
├── corpus/reglamento/     # fuente de verdad: un .md por capítulo
├── src/consulta_aromos/   # config, modelo, costo, corpus, fragmentar, indice,
│                          # recuperar, prompt, cadena, memoria, agente,
│                          # api, observabilidad, seguridad, chequeo
├── indice/                # generado a partir del corpus; fuera de git
├── evals/preguntas.jsonl  # preguntas de prueba con su fuente esperada
├── tests/                 # pruebas con pytest, sin red
└── Dockerfile, compose.yaml
```

El **src layout** deja el código fuera de la raíz: Python solo lo encuentra por el paquete instalado, que es como lo encontrará el contenedor. El **corpus** es la fuente de verdad (se edita ahí y lo demás se regenera); el **índice** es un derivado, no se versiona.

## Qué entra a git y qué no

Agrega al final del `.gitignore` que creó uv:

```text
# Secretos: nunca al repositorio
.env

# Generado a partir del corpus
indice/

.pytest_cache/
```

Entra todo lo que sirve para reconstruir el proyecto (código, corpus, `pyproject.toml`, `uv.lock`, `.env.example`, pruebas); queda fuera lo generado y lo secreto. Pregúntale a git: `git check-ignore -v .env` debe mostrar la línea del `.gitignore` responsable; una salida vacía significa que `.env` entraría al commit. Si una clave llegó alguna vez a un commit, créala de nuevo: borrarla después no la quita del historial.

## Secretos en .env, nombres en .env.example

Tu clave de Gemini es un **secreto**: quien la copie gasta tu cuota y la cuenta llega a ti. Vive fuera del código y de git, en una **variable de entorno** (un valor que el sistema operativo entrega al programa). En desarrollo se escribe en `.env`; el molde que sí se versiona es `.env.example`, con los mismos nombres y sin valores:

```text
GEMINI_API_KEY=
MODELO_GENERACION=
MODELO_EMBEDDINGS=
TIMEOUT_SEGUNDOS=
REINTENTOS=
PRESUPUESTO_USD=
```

Crea tu clave en Google AI Studio y cópiala a `.env` como `GEMINI_API_KEY=...`. Lo que dejes vacío toma el valor por defecto de `config.py`.

## config.py: un solo lugar para la configuración

```python
"""Configuración de Consulta Aromos, leída del entorno."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    api_key: str | None = field(repr=False)  # nunca aparece al imprimir
    modelo_generacion: str
    modelo_embeddings: str
    timeout_segundos: float
    reintentos: int
    presupuesto_usd: float | None
    corpus_dir: Path
    indice_dir: Path


def cargar_config() -> Config:
    load_dotenv()  # lee .env si existe; no pisa variables ya definidas
    presupuesto = os.getenv("PRESUPUESTO_USD")
    return Config(
        api_key=os.getenv("GEMINI_API_KEY") or None,
        modelo_generacion=os.getenv("MODELO_GENERACION") or "gemini-3.5-flash-lite",
        modelo_embeddings=os.getenv("MODELO_EMBEDDINGS") or "gemini-embedding-2",
        timeout_segundos=float(os.getenv("TIMEOUT_SEGUNDOS") or "20"),
        reintentos=int(os.getenv("REINTENTOS") or "3"),
        presupuesto_usd=float(presupuesto) if presupuesto else None,
        corpus_dir=Path(os.getenv("CORPUS_DIR") or "corpus/reglamento"),
        indice_dir=Path(os.getenv("INDICE_DIR") or "indice"),
    )
```

Ningún otro módulo lee el entorno: todos reciben un `Config`, inmutable por `frozen=True`. El `or` cubre también la variable que existe pero quedó vacía en `.env`. La clave es opcional a propósito: las pruebas no la necesitan, y el código que sí la use fallará con un error claro.

## En el proyecto

Quedan creados `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore`, `.env.example`, tu `.env` local, `src/consulta_aromos/config.py` y las carpetas `corpus/reglamento/`, `tests/` y `evals/` (git no guarda carpetas vacías; se llenan en las próximas lecciones). Comprueba la configuración sin mostrar la clave:

```bash
uv run python -c "from consulta_aromos.config import cargar_config; c = cargar_config(); print(c.modelo_generacion, c.api_key is not None)"
```

Salida esperada con tu `.env` completo:

```text
gemini-3.5-flash-lite True
```

Si sale `False`, mira qué nombres leyó dotenv (solo nombres, nunca valores): `uv run python -c "from dotenv import dotenv_values; print(list(dotenv_values()))"`. Una lista vacía significa que no encontró el archivo; revisa que la clave se llame `GEMINI_API_KEY`.

Cuando todo eso funcione, haz tu **primer commit**: `git status --short` para ver qué entra (nunca debe aparecer `.env`) y luego:

```bash
git add . && git commit -m "Esqueleto de Consulta Aromos: uv, config y carpetas"
```

El hábito: commitea cuando algo verificable quede funcionando, no al final del curso. Habrá otros dos puntos naturales: al terminar el servicio en su contenedor (lección 14) y al terminar el proyecto (lección 18). No hace falta un commit por lección.

