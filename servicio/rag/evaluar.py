"""Evalúa la recuperación con las preguntas de prueba del curso.

Cada línea de `<corpus>/evaluacion.jsonl` es una pregunta con las
lecciones que deberían recuperarse (`esperadas`); si la lista está
vacía, la pregunta está fuera del curso y lo correcto es abstenerse.
Se mide a nivel de lección, comparando ids, sin llamar al modelo que
redacta: es determinista en modo palabras y barato en modo vectorial.

  hit@k        alguna lección esperada está entre las k primeras
  recall@k     qué parte de las esperadas aparece entre las k primeras
  precisión@k  qué parte de lo recuperado era esperado
  MRR          1/posición de la primera esperada (0 si no aparece)
  abstención   fuera del curso: no recuperar nada es acierto

Uso:
  python -m servicio.rag.evaluar                    # modo de RECUPERACION
  python -m servicio.rag.evaluar --modo vectorial   # necesita índice y clave
  python -m servicio.rag.evaluar --modo vectorial --calibrar
"""

import argparse
import json
import os
import sys

from pydantic import BaseModel, ConfigDict, Field

from servicio import config, corpus

K = 4


class Pregunta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[A-Z]+-\d{2,3}$")
    pregunta: str = Field(min_length=3, max_length=500)
    esperadas: list[str]
    # Pregunta de seguimiento: el mensaje anterior del estudiante, para medir
    # la búsqueda con la misma regla que usa la conversación.
    previa: str | None = Field(default=None, max_length=500)


def cargar_preguntas(curso, directorio=None):
    ruta = (directorio or config.corpus_dir()) / "evaluacion.jsonl"
    ids = {l.id for l in curso.lecciones}
    preguntas = []
    for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        if not linea.strip():
            continue
        p = Pregunta.model_validate(json.loads(linea))
        desconocidas = set(p.esperadas) - ids
        if desconocidas:
            raise ValueError(f"evaluacion.jsonl:{n}: lecciones inexistentes {sorted(desconocidas)}")
        preguntas.append(p)
    return preguntas


def lecciones_recuperadas(fragmentos):
    """Ids de lección en el orden en que aparecen, sin repetir."""
    vistos = []
    for f in fragmentos:
        leccion = f["fuente"].removesuffix(".md")
        if leccion not in vistos:
            vistos.append(leccion)
    return vistos


def medir(esperadas, recuperadas, k=K):
    """Métricas de una pregunta. Fuera del curso solo cuenta la abstención."""
    top = recuperadas[:k]
    if not esperadas:
        return {"abstencion": float(not top)}
    relevantes = [r for r in top if r in esperadas]
    rango = next((i for i, r in enumerate(top, 1) if r in esperadas), None)
    return {
        "hit": float(bool(relevantes)),
        "recall": len(set(relevantes)) / len(esperadas),
        "precision": len(relevantes) / len(top) if top else 0.0,
        "mrr": 1 / rango if rango else 0.0,
        "vacia": float(not top),
    }


METRICAS = ("hit", "recall", "precision", "mrr", "vacia", "abstencion")


def promediar(filas):
    claves = [c for c in METRICAS if any(c in f for f in filas)]
    return {
        c: sum(f[c] for f in filas if c in f) / max(1, sum(1 for f in filas if c in f))
        for c in claves
    }


def consulta_de(p):
    """Lo que se busca para esta pregunta, con su mensaje previo si lo tiene."""
    if not p.previa:
        return p.pregunta
    from langchain_core.messages import HumanMessage

    from servicio import conversacion

    return conversacion.consulta_de_busqueda(p.pregunta, [HumanMessage(p.previa)])


def evaluar(preguntas, recuperar, k=K):
    detalle = []
    for p in preguntas:
        recuperadas = lecciones_recuperadas(recuperar(consulta_de(p)))
        detalle.append({"id": p.id, "esperadas": p.esperadas,
                        "recuperadas": recuperadas, **medir(p.esperadas, recuperadas, k)})
    dentro = [d for d in detalle if d["esperadas"]]
    fuera = [d for d in detalle if not d["esperadas"]]
    resumen = {
        "preguntas": len(detalle),
        "dentro": len(dentro),
        "fuera": len(fuera),
        **{f"{c}@{k}" if c in ("hit", "recall", "precision") else c: v
           for c, v in promediar(dentro).items()},
        **promediar(fuera),
    }
    return resumen, detalle


def calibrar(preguntas, curso):
    """Similitud del mejor trozo para cada pregunta: ayuda a fijar UMBRAL."""
    from servicio.rag import embeddings, indice, recuperar

    almacen = indice.cargar(curso)
    filas = []
    for p in preguntas:
        vector = embeddings.gemini().embed_query(consulta_de(p))
        mejor = recuperar.buscar(almacen, vector, 1)[0][1]
        filas.append((mejor, bool(p.esperadas), p.id))
    filas.sort(reverse=True)
    print("similitud  dentro  id")
    for s, dentro, pid in filas:
        print(f"  {s:.3f}    {'sí' if dentro else 'no':>3}    {pid}")
    candidatos = sorted({round(s, 3) for s, _, _ in filas})
    def aciertos(u):
        return sum((s >= u) == dentro for s, dentro, _ in filas)
    mejor = max(candidatos, key=lambda u: (aciertos(u), -u))
    print(f"\nUmbral que mejor separa: {mejor:.3f} ({aciertos(mejor)} de {len(filas)} bien clasificadas)")
    dentro_min = min((s for s, d, _ in filas if d), default=None)
    fuera_max = max((s for s, d, _ in filas if not d), default=None)
    if dentro_min is not None and fuera_max is not None and dentro_min > fuera_max:
        medio = (dentro_min + fuera_max) / 2
        print(f"Hueco: fuera del curso hasta {fuera_max:.3f}, del curso desde {dentro_min:.3f}; "
              f"punto medio {medio:.3f} (el valor por omisión de UMBRAL se fija ahí)")


def imprimir(modo, resumen, detalle, k=K):
    print(f"Modo {modo}: {resumen['preguntas']} preguntas "
          f"({resumen['dentro']} del curso, {resumen['fuera']} fuera)")
    for clave in (f"hit@{k}", f"recall@{k}", f"precision@{k}", "mrr", "vacia", "abstencion"):
        if clave in resumen:
            print(f"  {clave:<13} {resumen[clave]:.2f}")
    fallos = [d for d in detalle
              if (d["esperadas"] and not d.get("hit")) or (not d["esperadas"] and not d["abstencion"])]
    for d in fallos:
        print(f"  FALLA {d['id']}: esperadas {d['esperadas']}, recuperadas {d['recuperadas'][:k]}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Evalúa la recuperación.")
    parser.add_argument("--modo", choices=config.MODOS_RECUPERACION)
    parser.add_argument("--calibrar", action="store_true")
    parser.add_argument("--json", action="store_true", help="salida en JSON")
    args = parser.parse_args(argv)
    if args.modo:
        os.environ["RECUPERACION"] = args.modo
    modo = config.recuperacion()
    curso = corpus.curso_activo()
    preguntas = cargar_preguntas(curso)
    if args.calibrar:
        calibrar(preguntas, curso)
        return 0
    from servicio.cadena import recuperar

    resumen, detalle = evaluar(preguntas, recuperar)
    if args.json:
        print(json.dumps({"modo": modo, "resumen": resumen, "detalle": detalle},
                         ensure_ascii=False, indent=2))
    else:
        imprimir(modo, resumen, detalle)
    return 0


if __name__ == "__main__":
    sys.exit(main())
