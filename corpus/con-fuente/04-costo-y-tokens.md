---
id: costo-y-tokens
titulo: "Tokens, costo y presupuesto: medir cada llamada"
orden: 4
modulo: modelo
resumen: "Los modelos cobran por tokens de entrada y de salida. El uso de cada llamada viene en usage_metadata; con una tabla de precios se calcula el costo, y un presupuesto corta el gasto antes de que sea un problema. Medirlo desde el principio evita sorpresas en la cuenta y permite comparar cambios."
palabras: [token, costo, precio, presupuesto, usage_metadata]
---

Un modelo no cobra por pregunta sino por **tokens**: trozos de texto de unos pocos caracteres (en español, una palabra suele ser uno o dos). Se paga aparte lo que envías (tokens de **entrada**: instrucciones, fragmentos, historial, pregunta) y lo que responde (tokens de **salida**), y la salida cuesta más. En un RAG la entrada domina, porque cada consulta lleva fragmentos del reglamento. Medir el costo desde el principio permite saber cuánto cuesta una respuesta, comparar el efecto de un cambio y poner un tope.

## Elegir un modelo: cuatro criterios

Medir el costo también sirve para **comparar modelos** antes de cambiar de uno a otro. Cuatro criterios, una pregunta cada uno: **calidad** (¿responde bien con tus preguntas reales? se mide con la evaluación de la lección 16, no con el nombre del modelo), **latencia** (¿cuánto espera la persona?), **precio** (¿cuánto cuesta una consulta típica, con la tabla de abajo?) y **ventana de contexto** (¿caben los fragmentos y el historial?). Un modelo más caro rara vez compensa en un RAG que ya entrega buenos fragmentos; prueba primero el más barato que apruebe tu evaluación.

## El uso de cada llamada

Cada `AIMessage` trae `usage_metadata`, como viste en la lección 3. Una consulta suele hacer varias llamadas (reformular la pregunta, generar la respuesta), y no siempre tienes a mano cada mensaje. LangChain ofrece `get_usage_metadata_callback`, un contexto que suma el uso de **todas** las llamadas hechas dentro de él, agrupado por modelo:

```python
with medir_uso() as uso:
    modelo.invoke("Responde solo con la palabra: hola")
    modelo.invoke("Responde solo con la palabra: chao")
print(uso.usage_metadata)
# {'gemini-3.5-flash-lite': {'input_tokens': 18, 'output_tokens': 2, 'total_tokens': 20, ...}}
```

## costo.py

Crea `src/consulta_aromos/costo.py`:

```python
"""Tokens, costo y presupuesto de las llamadas al modelo."""
from langchain_core.callbacks import get_usage_metadata_callback

# USD por millón de tokens (entrada, salida). Revisado el 2026-12-09; confírmalo en la página de precios.
PRECIOS_USD_POR_MILLON = {"gemini-3.5-flash-lite": (0.10, 0.40)}
PRECIOS_REVISADOS = "2026-12-09"


class PresupuestoAgotado(Exception):
    """Se alcanzó el gasto máximo permitido; no se llama más al modelo."""


def costo_usd(uso_por_modelo: dict) -> float:
    total = 0.0
    for modelo, uso in uso_por_modelo.items():
        entrada, salida = PRECIOS_USD_POR_MILLON.get(modelo, (0.0, 0.0))
        total += (uso["input_tokens"] * entrada + uso["output_tokens"] * salida) / 1_000_000
    return round(total, 6)


def tokens(uso_por_modelo: dict) -> int:
    return sum(uso["total_tokens"] for uso in uso_por_modelo.values())


def medir_uso():
    """`with medir_uso() as uso:` junta los tokens de todas las llamadas al modelo hechas dentro."""
    return get_usage_metadata_callback()


class Presupuesto:
    def __init__(self, limite_usd: float | None = None) -> None:
        self.limite_usd = limite_usd
        self.gastado_usd = 0.0

    def comprobar(self) -> None:
        if self.limite_usd is not None and self.gastado_usd >= self.limite_usd:
            raise PresupuestoAgotado(f"gastado ${self.gastado_usd:.6f} de ${self.limite_usd:.6f}")

    def registrar(self, uso_por_modelo: dict) -> None:
        self.gastado_usd += costo_usd(uso_por_modelo)
```

La tabla de precios va **a nivel de módulo**, fuera de cualquier clase. Los precios cambian: los números de arriba son de la fecha anotada, y la página de precios de Gemini (aistudio.google.com/docs/pricing) manda. Por eso la fecha viaja con la tabla: un precio sin fecha es un número que nadie se atreve a corregir. Un modelo que no está en la tabla cuesta cero, y eso es una trampa: si cambias de modelo, agrega su precio.

La cuenta de una llamada con 1200 tokens de entrada y 300 de salida: `(1200 × 0,10 + 300 × 0,40) / 1 000 000 = 0,00024` dólares. Una cienmilésima parte de un dólar parece nada, pero 10 000 consultas al día serían 2,4 dólares diarios, y un bucle con un error puede hacer miles de llamadas en minutos.

## El presupuesto

`Presupuesto` acumula el gasto y, al alcanzar el límite, `comprobar()` lanza `PresupuestoAgotado`. El servicio lo consultará **antes** de cada pregunta (lección 13) y registrará el gasto **después**. El límite sale de `PRESUPUESTO_USD` en el `.env`; vacío significa sin tope. Es un freno de seguridad, no una factura exacta: el gasto real lo da tu cuenta de Google.

## En el proyecto

Queda creado `src/consulta_aromos/costo.py`. Comprueba el cálculo sin red:

```bash
uv run python -c "
from consulta_aromos.costo import costo_usd
print(costo_usd({'gemini-3.5-flash-lite': {'input_tokens': 1200, 'output_tokens': 300}}))"
```

```text
0.00024
```

Y mide una llamada real (necesita tu clave): imprime cuántos tokens y cuánto costó. Los números varían, pero deben ser mayores que cero.

```bash
uv run python -c "
from consulta_aromos.config import cargar_config
from consulta_aromos.costo import costo_usd, medir_uso, tokens
from consulta_aromos.modelo import crear_modelo
modelo = crear_modelo(cargar_config())
with medir_uso() as uso:
    modelo.invoke('Responde solo con la palabra: hola')
print(tokens(uso.usage_metadata) > 0, costo_usd(uso.usage_metadata) > 0)"
```

```text
True True
```
