---
id: evaluacion
titulo: "Evaluación: medir si recupera, se abstiene y no inventa"
orden: 16
modulo: calidad
resumen: "Las pruebas confirman que el código funciona, no que Consulta Aromos encuentre la fuente correcta. Un conjunto de preguntas con su fuente esperada mide hit@k, recall, precisión y MRR; las preguntas sin respuesta calibran el umbral (0,70) y miden el acierto al abstenerse; una comprobación de cifras detecta datos inventados. Ninguna métrica sola basta."
palabras: [evaluacion, evaluar, precision, recall, exhaustividad, metrica, golden, calibrar, fidelidad]
---

Las pruebas dicen que el código hace lo que dice, no que **encuentra el artículo correcto**. Eso se evalúa con preguntas de fuente conocida, métricas y lectura humana. Así cada cambio (otro `k`, otro umbral, otro tamaño de trozo) se compara con números y no con la impresión de las últimas dos preguntas que probaste.

## El conjunto de preguntas

Un **conjunto de evaluación** (*golden set*) reúne preguntas escritas por ti, cada una con los fragmentos que la responden. Vive en `evals/preguntas.jsonl`, una línea JSON por pregunta:

```json
{"pregunta": "¿Cuántos libros puedo llevar a la casa?", "esperadas": ["prestamos#prestamo-a-domicilio"]}
{"pregunta": "Entregué un libro con atraso y no pagué, ¿me prestan otro?", "esperadas": ["multas#atraso", "multas#multas-impagas"]}
{"pregunta": "¿Aceptan mascotas en la biblioteca?", "esperadas": []}
```

`esperadas` vacío significa que **el reglamento no responde** esa pregunta y el sistema debería abstenerse. Escribe las fuentes esperadas con el reglamento abierto y el recuperador apagado: si primero miras lo que trae, terminarás aceptándolo. Mezcla frases directas, sinónimos («a la casa» por «a domicilio») y preguntas con varias fuentes, y junta las sin respuesta que alguien sí preguntaría («¿Tienen cafetería?»). Un conjunto de partida de 24 preguntas (19 con fuente y 5 sin ella); con las tuyas se aprende más:

```json
{"pregunta": "¿Cuántos libros puedo llevar a la casa?", "esperadas": ["prestamos#prestamo-a-domicilio"]}
{"pregunta": "¿Por cuántos días me prestan un libro?", "esperadas": ["prestamos#prestamo-a-domicilio"]}
{"pregunta": "¿Puedo renovar un libro?", "esperadas": ["prestamos#renovacion"]}
{"pregunta": "¿Me llevo un diccionario a mi casa?", "esperadas": ["prestamos#consulta-en-sala"]}
{"pregunta": "¿Cuánto es la multa por atraso?", "esperadas": ["multas#atraso"]}
{"pregunta": "Entregué un libro con atraso y no pagué, ¿me prestan otro?", "esperadas": ["multas#atraso", "multas#multas-impagas"]}
{"pregunta": "¿Qué pasa si pierdo un libro?", "esperadas": ["multas#libro-perdido-o-danado"]}
{"pregunta": "¿Cómo saco el carné?", "esperadas": ["carne#como-obtenerlo"]}
{"pregunta": "¿Cuánto dura el carné?", "esperadas": ["carne#vigencia"]}
{"pregunta": "¿Qué necesito para que me den el carné?", "esperadas": ["carne#como-obtenerlo"]}
{"pregunta": "¿Quiénes pueden usar las salas?", "esperadas": ["salas#quienes-pueden-usarlas"]}
{"pregunta": "¿Cómo reservo una sala de estudio?", "esperadas": ["salas#como-reservar"]}
{"pregunta": "¿Cuántas personas caben en una sala?", "esperadas": ["salas#quienes-pueden-usarlas"]}
{"pregunta": "¿A qué hora abren el sábado?", "esperadas": ["horario#horario-de-atencion"]}
{"pregunta": "¿Abren los domingos?", "esperadas": ["horario#horario-de-atencion"]}
{"pregunta": "¿Hasta qué hora atienden de lunes a viernes?", "esperadas": ["horario#horario-de-atencion"]}
{"pregunta": "¿Cuánto dura el turno de computador?", "esperadas": ["computadores#turnos-de-computador"]}
{"pregunta": "¿Hay wifi gratis?", "esperadas": ["computadores#wifi"]}
{"pregunta": "¿Puedo usar un computador toda la tarde?", "esperadas": ["computadores#turnos-de-computador"]}
{"pregunta": "¿Aceptan mascotas en la biblioteca?", "esperadas": []}
{"pregunta": "¿La biblioteca vende libros usados?", "esperadas": []}
{"pregunta": "¿Tienen cafetería?", "esperadas": []}
{"pregunta": "¿Hay estacionamiento para bicicletas?", "esperadas": []}
{"pregunta": "¿Se puede fotocopiar?", "esperadas": []}
```

## Cuatro métricas de recuperación

El recuperador entrega, por pregunta, una lista ordenada de fuentes; se miran las primeras `k`:

- **hit@k**: 1 si alguna fuente esperada está entre las `k`; si no, 0. Dice si el modelo tuvo con qué contestar.
- **recall@k** (exhaustividad): fracción de las fuentes esperadas que aparecen. Importa si la respuesta necesita dos artículos.
- **precisión@k**: fracción de lo recuperado que era esperado. Baja significa ruido y tokens de más.
- **MRR** (rango recíproco medio): por pregunta, 1 dividido por la posición del primer acierto (1, 1/2, 1/3; 0 si no hubo). Premia que lo correcto quede arriba.

Se calculan por pregunta y se promedian; las de `esperadas` vacío quedan fuera y se miden aparte (abajo).

Cinco preguntas, `k = 3`, aciertos en negrita:

| Pregunta (esperadas) | Top 3 recuperado | hit | recall | precisión | RR |
|---|---|---|---|---|---|
| ¿Cuántos me llevo? (prestamo-a-domicilio) | **prestamo-a-domicilio**, renovacion, consulta-en-sala | 1 | 1 | 1/3 | 1 |
| ¿Y si devuelvo tarde? (atraso) | renovacion, **atraso**, horario | 1 | 1 | 1/3 | 1/2 |
| Debo una multa, ¿me prestan? (multas-impagas, prestamo-a-domicilio) | **prestamo-a-domicilio**, atraso, horario | 1 | 1/2 | 1/3 | 1 |
| ¿Computador toda la tarde? (turnos-de-computador) | wifi, horario, **turnos-de-computador** | 1 | 1 | 1/3 | 1/3 |
| ¿Me llevo un diccionario? (consulta-en-sala) | prestamo-a-domicilio, renovacion, atraso | 0 | 0 | 0 | 0 |

Promedios: hit@3 = 4/5 = 0,8; recall@3 = (1 + 1 + 0,5 + 1 + 0) / 5 = 0,7; precisión@3 ≈ 0,267; MRR = 17/30 ≈ 0,567. La pregunta del diccionario dejó al modelo sin material. Un MRR bajo el hit avisa que el acierto no siempre sale primero; un recall bajo el hit, que en la multa impaga faltó una regla.

## Calibrar el umbral

En la lección 8 el umbral `0.70` quedó como una constante que se calibra con datos. Ahora hay datos. `evals/calibrar.py` guarda el mejor puntaje de cada pregunta y mira si los dos grupos se separan:

```python
"""Mide el mejor puntaje de cada pregunta para elegir el umbral del recuperador."""
import json

from consulta_aromos.config import cargar_config
from consulta_aromos.indice import abrir_almacen, crear_embeddings

cfg = cargar_config()
almacen = abrir_almacen(crear_embeddings(cfg), cfg.indice_dir)
con, sin = [], []
with open("evals/preguntas.jsonl", encoding="utf-8") as archivo:
    for caso in map(json.loads, filter(str.strip, archivo)):
        _, mejor = almacen.similarity_search_with_relevance_scores(caso["pregunta"], k=1)[0]
        (con if caso["esperadas"] else sin).append(mejor)
print(f"con respuesta: {min(con):.3f} a {max(con):.3f}")
print(f"sin respuesta: {min(sin):.3f} a {max(sin):.3f}")
print(f"punto medio: {(min(con) + max(sin)) / 2:.3f}")
```

Corre `uv run python evals/calibrar.py`. Con el reglamento de ejemplo y el conjunto de arriba, las preguntas con respuesta puntúan entre 0,72 y 0,86 y las sin respuesta entre 0,63 y 0,69: hay un hueco y su punto medio ronda 0,70. Los puntajes de un servicio de embeddings varían unas milésimas entre corridas, así que tus cifras exactas pueden diferir; lo que importa es que el hueco exista. Si los grupos se traslapan, el umbral reparte el error (más alto, abstenciones de más; más bajo, trozos inútiles), y habría que mejorar la recuperación antes que mover el número.

## Las métricas en código

`evals/evaluar.py` calcula las cuatro métricas por pregunta, las promedia, y mide además el **acierto al abstenerse** (fracción de las preguntas sin respuesta en las que no llegó ningún trozo) junto a su espejo, las **abstenciones indebidas** (preguntas con respuesta donde tampoco llegó nada). Quien siempre se abstiene saca 100 % en la primera, por eso se miden juntas:

```python
"""Evalúa la recuperación con evals/preguntas.jsonl: hit, recall, precisión, MRR y abstención."""
import json

from consulta_aromos.config import cargar_config
from consulta_aromos.indice import abrir_almacen, crear_embeddings
from consulta_aromos.recuperar import K, crear_recuperador


def evaluar_pregunta(recuperados: list[str], esperadas: set[str], k: int) -> dict:
    top = recuperados[:k]
    aciertos = [pos for pos, fuente in enumerate(top, start=1) if fuente in esperadas]
    return {
        "hit": 1.0 if aciertos else 0.0,
        "recall": len(aciertos) / len(esperadas),
        "precision": len(aciertos) / len(top) if top else 0.0,
        "rr": 1 / aciertos[0] if aciertos else 0.0,
    }


def promediar(filas: list[dict]) -> dict:
    return {m: round(sum(f[m] for f in filas) / len(filas), 3) for m in filas[0]}


def main() -> None:
    cfg = cargar_config()
    recuperador = crear_recuperador(abrir_almacen(crear_embeddings(cfg), cfg.indice_dir))
    filas, acertadas, indebidas, con_fuente, sin_fuente = [], 0, 0, 0, 0
    with open("evals/preguntas.jsonl", encoding="utf-8") as archivo:
        for caso in map(json.loads, filter(str.strip, archivo)):
            fuentes = [d.metadata["fuente"] for d in recuperador.invoke(caso["pregunta"])]
            if caso["esperadas"]:
                con_fuente += 1
                indebidas += not fuentes
                filas.append(evaluar_pregunta(fuentes, set(caso["esperadas"]), K))
            else:
                sin_fuente += 1
                acertadas += not fuentes
    print(promediar(filas))
    print(f"abstenciones acertadas: {acertadas}/{sin_fuente}; indebidas: {indebidas}/{con_fuente}")


if __name__ == "__main__":
    main()
```

Aquí «se abstuvo» significa que el recuperador no trajo trozos. Que la respuesta final sea exactamente `SIN_RESPUESTA` con citas vacías se comprueba aparte, preguntándole al servicio una de las preguntas sin respuesta.

## Alucinaciones: la fidelidad de la respuesta

Un RAG puede recuperar perfecto y aun así **alucinar**: la respuesta dice «$3.000 por día» y el reglamento dice $300. La **fidelidad** pregunta si todo lo afirmado está en los fragmentos citados, y falla incluso con hit = 1. La juzga mejor una persona con tres preguntas que no cambian entre revisiones: ¿cada dato aparece en el fragmento citado?, ¿la cita apunta al fragmento correcto?, ¿se afirma algo que el reglamento no dice?

Una comprobación automática barata atrapa el caso más peligroso, las cifras inventadas: cada número de la respuesta debe estar en los fragmentos citados. Está en `evals/fidelidad.py`:

```python
"""Comprobación barata de fidelidad: cada cifra de la respuesta debe estar en los fragmentos citados."""
import re

from langchain_core.documents import Document


def cifras(texto: str) -> set[str]:
    return {c.replace(".", "") for c in re.findall(r"\d[\d.]*\d|\d", texto)}


def cifras_sin_respaldo(texto: str, citados: list[Document]) -> set[str]:
    respaldo = cifras(" ".join(d.page_content for d in citados))
    return cifras(texto) - respaldo
```

```python
d = [Document(page_content="Multas › Atraso\n\nCada libro devuelto fuera de plazo paga una multa de $300 por día hábil de atraso.")]
print(cifras_sin_respaldo("La multa es de $300 por día.", d))
print(cifras_sin_respaldo("La multa es de $3.000 por día.", d))
```

```text
set()
{'3000'}
```

No es un juez de la verdad (una frase falsa sin números pasa), pero es un detector con costo cero. Aplícalo a las respuestas de tus preguntas con fuente para buscar el cambio de cifra en el que nadie reparó.

## Lo que los promedios no cuentan

- Subir `k` a 10 lleva el recall casi a 1, pero llena el prompt de trozos ajenos: mirando solo el recall, parecería un avance.
- Un hit de 0,8 puede venir de cuatro preguntas perfectas y una que nunca recibe su artículo.
- Con cinco preguntas, cada una mueve el promedio 0,2: sirven para comparar cambios, no para dar el sistema por bueno.

Por eso, además de los números, lee: ordena por RR y revisa completa la peor pregunta de cada capítulo. Anota en `evals/notas.md` qué falló y dónde: en la recuperación (no llegó el trozo) o en la redacción (llegó, pero la respuesta lo deformó). Cierra el `README.md` con lo que estas métricas no miden: con un reglamento de 13 trozos y 24 preguntas, los resultados orientan, no garantizan.

## En el proyecto

Esta lección crea `evals/preguntas.jsonl` (el conjunto de partida o uno tuyo), `evals/calibrar.py`, `evals/evaluar.py`, `evals/fidelidad.py` y `evals/notas.md` (qué falló y dónde), y agrega al `README.md` los límites. Comprueba:

```bash
uv run python evals/calibrar.py
uv run python evals/evaluar.py
```

```text
con respuesta: 0.715 a 0.864
sin respuesta: 0.634 a 0.685
punto medio: 0.700
{'hit': 1.0, 'recall': 1.0, 'precision': 0.684, 'rr': 1.0}
abstenciones acertadas: 5/5; indebidas: 0/19
```

Los números pueden moverse unas milésimas entre corridas (la precisión, por ejemplo, entre 0,68 y 0,71 si un trozo roza el umbral). Con tu conjunto cambian los valores, no las invariantes: todo entre 0 y 1, y `recall` y `rr` nunca sobre `hit`. Para ver el efecto del umbral, cámbialo a `0.60` en `recuperar.py` y vuelve a correr `evaluar.py`: la precisión baja a cerca de 0,39 y las abstenciones acertadas a 0/5. Devuélvelo a `0.70`. Guarda cada salida con su fecha en `evals/notas.md`.
