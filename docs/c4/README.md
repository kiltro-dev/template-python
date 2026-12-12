# Diagramas C4 de Lucerna

Estos diagramas describen la arquitectura de Lucerna con el [modelo C4](https://c4model.com), que la representa a cuatro escalas. Se dibujan las tres primeras; el nivel 4 (código) queda fuera por ahora:

| Nivel | Archivo | Responde a |
|---|---|---|
| 1. Contexto del sistema | [nivel-1-contexto.svg](nivel-1-contexto.svg) | ¿Quién usa Lucerna y con qué sistemas externos habla? |
| 2. Contenedores | [nivel-2-contenedores.svg](nivel-2-contenedores.svg) | ¿Qué piezas se ejecutan por separado? |
| 3. Componentes | [nivel-3-componentes.svg](nivel-3-componentes.svg) | ¿Cómo está hecha la API por dentro? |

Los tres niveles juntos están en [../diagrama_arquitectura.svg](../diagrama_arquitectura.svg), con su exportación a imagen en [../diagrama_arquitectura.png](../diagrama_arquitectura.png).

## Una sola fuente de verdad

Los cuatro SVG (uno por nivel y el combinado) salen del mismo archivo, [generar_c4.py](generar_c4.py). **No se editan a mano**: se modifica el generador y se regeneran, desde la raíz del repositorio:

```bash
python docs/c4/generar_c4.py
```

Para comprobar, sin escribir nada, que los SVG y el PNG coinciden con el generador:

```bash
python docs/c4/generar_c4.py --comprobar
```

Una prueba (`tests/parciales/test_c4.py`) ejecuta esa comprobación y verifica además que los componentes del nivel 3 correspondan a archivos reales de `servicio/` y que las dependencias dibujadas existan en el código.

El generador avisa si un texto no cabe en su caja.

## La imagen PNG

`docs/diagrama_arquitectura.png` es una exportación del SVG combinado; la [ficha de diseño funcional](../ficha_diseno_funcional.md) la referencia por ese nombre. No se regenera automáticamente, porque requiere un navegador. Cuando cambie el generador:

1. Ejecuta `python docs/c4/generar_c4.py` para regenerar los SVG.
2. Exporta `docs/diagrama_arquitectura.svg` a PNG (por ejemplo, abriéndolo en un navegador y capturándolo).
3. Ejecuta `python docs/c4/generar_c4.py --registrar-png`, que anota en `png-exportado-de.sha256` el hash del SVG con el que se hizo.

`--comprobar` (y la prueba) falla si el SVG combinado cambió y el PNG no se volvió a registrar. No compara fechas, porque git no las conserva al clonar. Tampoco puede saber si realmente exportaste la imagen en el paso 2: el registro depende de tu palabra.
