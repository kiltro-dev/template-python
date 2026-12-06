# Diagnósticos de integración

Una nota por cada fallo de integración: qué se vio, dónde se rompió y qué
evita que se repita.

## Fallo 1: 500 al consultar el material

Provocado a propósito el 2026-12-06 (Bloque 39), renombrando en `recuperar`
la clave `"texto"` por `"contenido"`, para practicar el descenso por niveles.

- Sintoma: la interfaz (`/preguntar`) y la API (`POST /consultas`) responden
  500 `error_interno`; ambos `/salud` responden `ok`, así que no es arranque
  ni red.
- Donde se rompio: `recuperar` entregó `contenido` en lugar de `texto`. El
  registro mostró `KeyError: 'texto'` en `construir_prompt`, que solo fue el
  primero en notarlo; `diagnostico.py` mostró `ok recuperar -> claves
  ['contenido', 'fuente']` y `FALLA construir_prompt`; de las pruebas
  parciales fallaron solo las de `recuperar` (3) y las de cadena (3).
- Causa: renombre de un campo sin actualizar el contrato.
- Arreglo: `recuperar` vuelve a devolver `texto` (se arregla quien se desvió
  del contrato).
- Que lo evita: `exigir()` en las fronteras de `servicio/cadena.py` y
  `tests/parciales/test_contratos.py`. Con la guardia activa, el mismo
  defecto deja en el registro una sola línea: `recuperar no cumple su
  contrato: 0.texto: Field required; 0.contenido: Extra inputs are not
  permitted`.
