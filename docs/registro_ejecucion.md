# Registro de ejecución

<!-- AUTO:INICIO -->
## Ejecución

| Campo | Valor |
|---|---|
| Fecha (UTC) | 2026-12-07 17:50:43 |
| Commit del código | 06ebb1c (sin cambios) |
| Python | 3.12.3 |
| Imágenes | alinea/api:0.2 (healthy), alinea/interfaz:0.1 (healthy) |

## Componentes

| Componente | Modo | Detalle |
|---|---|---|
| Interfaz web | real | contenedor alinea/interfaz |
| API | real | contenedor alinea/api |
| Recuperación | simulado | manual en memoria (cadena.py) |
| Lecciones | simulado | LECCIONES en logica.py |
| Modelo | respaldo | ModeloRespaldo, porque el modelo real no esta listo |

## Resultados

- Escenarios: 14 de 14 cumplidos (por la interfaz).
- Pruebas automáticas: 109 pasan, 0 fallan.
- Ajustes: 4 iteraciones, 3 conservadas (ver docs/bitacora_ajustes.md).

| Escenario | Categoría | Resultado |
|---|---|---|
| E-01 | frecuente | pasa |
| E-02 | frecuente | pasa |
| E-03 | variante | pasa |
| E-04 | variante | pasa |
| E-05 | variante | pasa |
| E-06 | variante | pasa |
| E-07 | compuesta | pasa |
| E-08 | fuera de alcance | pasa |
| E-09 | fuera de alcance | pasa |
| E-10 | sin mezcla | pasa |
| E-11 | error esperado | pasa |
| E-12 | error esperado | pasa |
| E-13 | control | pasa |
| E-14 | control | pasa |
<!-- AUTO:FIN -->

## Qué se observó

Los 14 escenarios pasaron por la interfaz y también por la API directa, y dos corridas seguidas dieron lo mismo. /salud dice "modelo_activo": "respaldo" junto a "modelo": "configurado": el segundo campo solo indica que la composición recibe GEMINI_API_KEY, no que el modelo real responda. Sin PERMITIR_RESPALDO=1 la misma composición falla a la vista: la API queda unhealthy, las consultas reciben 503 modelo_no_disponible y solo pasan 2 de 14 (los de entrada inválida). La recuperación sigue dependiendo de palabras clave exactas: "¿De qué tamaño corto los segmentos?" y "...los pedazos?" responden "No encuentro esa información en el material.".

## Qué no se probó

El modelo real. Esta ejecución corrió con el componente de respaldo del modelo (ModeloRespaldo), porque el cliente del modelo real aún no está integrado (CLIENTE_INTEGRADO es False): las 14 respuestas no demuestran cómo se comporta un modelo real, y las 3 pruebas de contrato del modelo real se omitieron. La recuperación es una búsqueda manual por palabras, sin embeddings. De las 109 pruebas que pasan, 4 (Gate 2) sí llaman a Gemini con la clave real, así que sin red o sin cuota la cifra baja aunque el código no cambie. Tampoco se probó con más de un usuario a la vez.

## Siguiente paso

Integrar el cliente del modelo real en ModeloReal (el proveedor se define en H2), poner CLIENTE_INTEGRADO en True y volver a ejecutar sin PERMITIR_RESPALDO hasta que las tres pruebas de contrato del modelo real pasen sin omitirse, que es la condición de retiro del respaldo en docs/respaldos.md.
