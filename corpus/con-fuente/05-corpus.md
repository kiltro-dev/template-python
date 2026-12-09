---
id: corpus
titulo: "El corpus: la fuente de verdad en Markdown"
orden: 5
modulo: datos
resumen: "El corpus es la fuente de verdad del asistente: un archivo Markdown por capítulo del reglamento, con un encabezado YAML que un modelo Pydantic valida al cargar. Si algo falla, el error nombra el archivo y el campo. El id de cada capítulo no cambia y sirve de URL y de cita."
palabras: [corpus, frontmatter, fuente de verdad, markdown]
---

Hoy pasas a archivos de texto las normas de Los Aromos y escribes el módulo que las carga. Todo lo que Consulta Aromos responda saldrá de ahí: un dato mal escrito en el corpus termina en una respuesta equivocada, con cita y todo. Por eso cada archivo se valida antes de usarlo.

## Un archivo Markdown por capítulo

El **corpus** es el conjunto de documentos del que el asistente saca sus respuestas. Funciona como **fuente de verdad**: el único lugar donde cada regla está escrita. Si la multa cambia, editas un archivo y regeneras el índice desde ahí.

Cada capítulo es un archivo **Markdown**, texto plano con marcas simples que git compara línea a línea. Arriba lleva un **frontmatter**, un bloque YAML entre dos líneas `---` con datos sobre el archivo, como la etiqueta de un frasco. Así empieza `corpus/reglamento/prestamos.md`:

```yaml
---
id: prestamos
titulo: "Préstamos"
orden: 2
vigente_desde: 2026-03-01
---
```

Debajo va el cuerpo: un subtítulo de nivel 2 por regla (`## Renovación`) seguido de su texto. Una sección, un tema: eso facilita partir el texto más adelante. El reglamento de ejemplo tiene seis capítulos y trece secciones: `carne` (Cómo obtenerlo, Vigencia), `prestamos` (Préstamo a domicilio, Renovación, Consulta en sala), `multas` (Atraso, Multas impagas, Libro perdido o dañado), `salas` (Quiénes pueden usarlas, Cómo reservar), `horario` (Horario de atención) y `computadores` (Turnos de computador, Wifi).

## El modelo Pydantic del encabezado

**Pydantic** es una biblioteca que valida datos contra una clase de Python con tipos: si un valor no calza, lanza `ValidationError` y dice qué campo falló. En `src/consulta_aromos/corpus.py` defines la forma exacta del frontmatter:

```python
from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class Encabezado(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    titulo: str = Field(min_length=3)
    orden: int = Field(ge=1)
    vigente_desde: date


class Capitulo(BaseModel):
    encabezado: Encabezado
    cuerpo: str = Field(min_length=1)
```

Si alguien agrega `autor:` al encabezado creyendo que aparecerá en la web, `extra="forbid"` detiene la carga y nombra ese campo; sin esa línea, Pydantic lo descartaría y nadie sabría que el dato se perdió. El patrón del `id` solo admite minúsculas sin tilde, dígitos y guiones, porque ese valor viajará en URL y en citas.

## Cargar el corpus y fallar con el nombre del archivo

Un error de validación sirve de poco si no sabes en cuál de los seis archivos está. La función de carga separa el frontmatter del cuerpo y antepone el nombre del archivo a cualquier error. Lee el YAML con PyYAML, que instalas con `uv add pyyaml`:

```python
from pathlib import Path

import yaml
from pydantic import ValidationError


def cargar_capitulo(ruta: Path) -> Capitulo:
    contenido = ruta.read_text("utf-8")
    if not contenido.startswith("---\n"):
        raise ValueError(f"{ruta.name}: falta el encabezado YAML")
    _, cabecera, cuerpo = contenido.split("---", 2)
    try:
        cap = Capitulo(encabezado=yaml.safe_load(cabecera), cuerpo=cuerpo.strip())
    except (yaml.YAMLError, ValidationError) as error:
        raise ValueError(f"{ruta.name}: {error}") from error
    if cap.encabezado.id != ruta.stem:
        raise ValueError(f"{ruta.name}: el id '{cap.encabezado.id}' debería ser '{ruta.stem}'")
    return cap


def cargar_corpus(carpeta: Path) -> list[Capitulo]:
    capitulos = [cargar_capitulo(r) for r in sorted(carpeta.glob("*.md"))]
    return sorted(capitulos, key=lambda c: c.encabezado.orden)
```

`split("---", 2)` corta solo en los dos primeros separadores, así que un `---` dentro del cuerpo no molesta. La última comprobación obliga a que el id sea el nombre del archivo sin `.md`, lo que de paso impide dos capítulos con el mismo id. Y usa siempre `yaml.safe_load`: solo construye datos simples (textos, números, listas, fechas), nunca objetos arbitrarios de Python.

## Trampas de YAML en el frontmatter

YAML adivina el tipo de los valores sin comillas, y a veces adivina mal. Casos comprobados con PyYAML, el lector del proyecto:

| Escribes | YAML entrega | Consecuencia |
|---|---|---|
| `id: 01` | el entero `1` | Pydantic lo rechaza: `id` es texto |
| `orden: 010` | `8` (lo lee en octal) | pasa la validación con un valor equivocado |
| `nota: no` | `False` | en cambio, `nota: si` queda como texto |
| `abre: 9:00` | `540` (base 60) | una hora convertida en minutos |
| `vigente_desde: 2026-03-01` | un objeto `date` | bien si el campo es `date`; falla si es `str` |

Tres reglas evitan casi todo: textos entre comillas dobles, números sin ceros a la izquierda y un tipo preciso por campo, para que Pydantic note lo que YAML convirtió. El caso `010` recuerda que validar no basta: mira también los valores.

## Ids estables para URL y citas

El `id` de un capítulo es su nombre permanente: si el título cambia de «Préstamos» a «Préstamo a domicilio y renovación», el id sigue siendo `prestamos`. Ese valor aparece en tres lugares:

- el nombre del archivo, `prestamos.md`;
- la ruta de la API que muestra el capítulo, `/capitulos/prestamos`;
- las citas, como `[prestamos#renovacion]`, donde lo que sigue a `#` sale del subtítulo de la sección.

No uses el título como identificador: tiene tildes y espacios, y se edita. Tampoco el `orden`: reordenar cambiaría todas las citas. Renombrar un id rompe enlaces antiguos y preguntas de evaluación; si lo haces, actualiza `evals/preguntas.jsonl` en el mismo cambio.

## Datos simulados, sin datos personales

El reglamento de Los Aromos es ficticio, y así deben ser los ejemplos que agregues: nada de nombres de personas reales, RUT, correos ni teléfonos. Estos archivos van a git, su texto pasa por la API de embeddings y el modelo puede repetir cualquier frase en una respuesta. Borrar después un dato personal del historial y del índice cuesta mucho más que no escribirlo nunca.

Si un caso necesita a una persona («una lectora con dos libros atrasados»), descríbela sin identificarla. Antes de cada commit, este `grep` detecta lo más evidente, correos y RUT:

```bash
grep -rnE "@|[0-9]{1,2}\.?[0-9]{3}\.?[0-9]{3}-[0-9kK]" corpus/reglamento/
```

Si no imprime nada, no hubo coincidencias; no reemplaza una revisión humana.

## En el proyecto

Creas `corpus/reglamento/` y `src/consulta_aromos/corpus.py`. El reglamento de Los Aromos es ficticio y viene completo aquí: copia los seis archivos tal cual, con sus tildes y signos, porque las lecciones siguientes miden cifras sobre este texto exacto (longitudes de trozos, puntajes de búsqueda, respuestas con su cita).

`corpus/reglamento/carne.md`:

```markdown
---
id: carne
titulo: "Carné"
orden: 1
vigente_desde: 2026-03-01
---

## Cómo obtenerlo

Se pide en el mesón con la cédula de identidad y una cuenta de luz o de agua. Es gratis y se entrega el mismo día.

## Vigencia

El carné vale dos años. Para renovar, basta mostrarlo en el mesón, antes de que venza.
```

`corpus/reglamento/prestamos.md`:

```markdown
---
id: prestamos
titulo: "Préstamos"
orden: 2
vigente_desde: 2026-03-01
---

## Préstamo a domicilio

Cada socio puede llevarse hasta 3 libros por 14 días, sin costo alguno por retirarlos.

## Renovación

Cada préstamo se renueva una sola vez, por 7 días más, siempre que nadie haya reservado el libro.

## Consulta en sala

Las obras de consulta, como diccionarios y enciclopedias, solo se leen en la sala y no salen del edificio en ningún caso.
```

`corpus/reglamento/multas.md`:

```markdown
---
id: multas
titulo: "Multas"
orden: 3
vigente_desde: 2026-03-01
---

## Atraso

Cada libro devuelto fuera de plazo paga una multa de $300 por día hábil de atraso.

## Multas impagas

No se presta material a quien tenga multas impagas hasta pagarlas.

## Libro perdido o dañado

Si pierdes o dañas un libro, debes reponerlo con el mismo título o pagar su valor de reposición.
```

`corpus/reglamento/salas.md`:

```markdown
---
id: salas
titulo: "Salas"
orden: 4
vigente_desde: 2026-03-01
---

## Quiénes pueden usarlas

Los socios con carné vigente, en grupos de hasta seis personas.

## Cómo reservar

Se reserva en el mesón o por teléfono, con un día de aviso, en bloques de 2 horas.
```

`corpus/reglamento/horario.md`:

```markdown
---
id: horario
titulo: "Horario"
orden: 5
vigente_desde: 2026-03-01
---

## Horario de atención

Abre de lunes a viernes de 9:00 a 19:00 y los sábados de 10:00 a 14:00. Cierra los domingos y los feriados.
```

`corpus/reglamento/computadores.md`:

```markdown
---
id: computadores
titulo: "Computadores"
orden: 6
vigente_desde: 2026-03-01
---

## Turnos de computador

Los computadores se usan en turnos de una hora, que se piden en el mesón.

## Wifi

Wifi gratuito con el carné. Pide la clave en el mesón del piso.
```

En `src/consulta_aromos/corpus.py` va el código de esta lección. Al final agrega un bloque para probarlo a mano:

```python
if __name__ == "__main__":
    caps = cargar_corpus(Path("corpus/reglamento"))
    print(f"{len(caps)} capítulos válidos:", ", ".join(c.encabezado.id for c in caps))
```

Desde la raíz del proyecto, `uv run python -m consulta_aromos.corpus` debe imprimir:

```text
6 capítulos válidos: carne, prestamos, multas, salas, horario, computadores
```

Luego rompe uno a propósito: cambia `orden: 2` por `orden: dos` en `prestamos.md`. La carga debe terminar con `ValueError: prestamos.md: 1 validation error for Capitulo` y la línea `encabezado.orden`. Deshaz el cambio y vuelve a correrlo.
