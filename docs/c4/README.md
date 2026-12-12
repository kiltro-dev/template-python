# Diagramas C4 de Lucerna

Los diagramas describen la arquitectura con el [modelo C4](https://c4model.com), a tres escalas:

| Nivel | Archivo | Responde a |
|---|---|---|
| 1. Contexto del sistema | [nivel-1-contexto.svg](nivel-1-contexto.svg) | ¿Quién usa Lucerna y con qué sistemas externos habla? |
| 2. Contenedores | [nivel-2-contenedores.svg](nivel-2-contenedores.svg) | ¿Qué piezas se ejecutan por separado? |
| 3. Componentes | [nivel-3-componentes.svg](nivel-3-componentes.svg) | ¿Cómo está hecha la API por dentro? |

Los tres niveles juntos están en [../diagrama_arquitectura.svg](../diagrama_arquitectura.svg), con su exportación a imagen en [../diagrama_arquitectura.png](../diagrama_arquitectura.png).

## Una sola fuente de verdad

Los cuatro SVG salen del mismo archivo, [generar_c4.py](generar_c4.py). **No se editan a mano**: se cambia el generador y se vuelve a generar, desde la raíz del repositorio:

```bash
python docs/c4/generar_c4.py
```

Para saber si los SVG coinciden con el generador, sin escribir nada:

```bash
python docs/c4/generar_c4.py --comprobar
```

Una prueba (`tests/parciales/test_c4.py`) ejecuta esa comprobación, y también verifica que los componentes del nivel 3 correspondan a archivos reales de `servicio/` y que las dependencias dibujadas existan en el código.

El generador avisa si un texto no cabe en su caja.

## La imagen PNG

`docs/diagrama_arquitectura.png` es una exportación del SVG combinado: la ficha de diseño la referencia por ese nombre. No se regenera sola: si cambias el generador, exporta de nuevo el SVG a PNG (por ejemplo, abriéndolo en un navegador).
