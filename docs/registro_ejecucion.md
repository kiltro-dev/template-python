# Registro de ejecución

<!-- AUTO:INICIO -->
## Ejecución

| Campo | Valor |
|---|---|
| Fecha (UTC) | 2026-12-07 16:50:55 |
| Commit del código | 6b8e633 (sin cambios) |
| Python | 3.12.3 |
| Imágenes | alinea/api:0.1 (healthy), alinea/interfaz:0.1 (healthy) |

## Componentes

| Componente | Modo | Detalle |
|---|---|---|
| Interfaz web | real | contenedor alinea/interfaz |
| API | real | contenedor alinea/api |
| Recuperación | simulado | manual en memoria (cadena.py) |
| Modelo | simulado | ModeloSimulado, sin red ni clave |
| Lecciones | simulado | LECCIONES en logica.py |

## Resultados

- Escenarios: 14 de 14 cumplidos (por la interfaz).
- Pruebas automáticas: 93 pasan, 0 fallan.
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

Los 14 escenarios pasaron por la interfaz, pero la recuperación depende de palabras clave exactas: "¿De qué tamaño corto los segmentos?" y "¿De qué tamaño corto los pedazos?" responden "No encuentro esa información en el material." aunque el dato está en chunking.md. Además, /salud de la API dice "modelo": "configurado" solo porque la composición recibe GEMINI_API_KEY; no dice qué modelo respondió, y todas las respuestas salieron de ModeloSimulado.

## Qué no se probó

El modelo real: ninguna respuesta de la API salió de Gemini, y la recuperación es una búsqueda manual por palabras en memoria, sin embeddings. De las 93 pruebas, 4 (Gate 2) sí llaman a Gemini con la clave real, así que sin red o sin cuota la cifra baja aunque el código no cambie. Tampoco se probó con más de un usuario a la vez.

## Siguiente paso

Hacer que /salud informe qué modelo responde de verdad (modelo_activo) para que el registro lo tome de la API y no de una declaración escrita a mano.
