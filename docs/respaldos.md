# Componentes de respaldo

| Pieza incompleta | Respaldo | Mismo contrato | Cómo se activa | Cómo se ve | Condición de retiro |
|---|---|---|---|---|---|
| Modelo real (Gemini) | ModeloRespaldo en servicio/respaldo.py | generar(prompt) devuelve un texto; sin contexto responde SIN_INFORMACION | MODELO=real y PERMITIR_RESPALDO=1 | /salud muestra modelo_activo: respaldo | CLIENTE_INTEGRADO = True y los tres tests de contrato del modelo real pasan sin omitirse |

Reglas de este proyecto:

- El respaldo nunca se activa solo: sin PERMITIR_RESPALDO=1, un modelo real
  no disponible produce un error 503 a la vista.
- Toda ejecución que use el respaldo lo declara en su registro.
- El respaldo se retira cuando se cumple la condición de la tabla.

## Estado al 2026-12-08

El cliente real está integrado (`servicio/rag/cadenas.py`, `CLIENTE_INTEGRADO = True`) y las
tres pruebas de contrato del modelo real pasan sin omitirse cuando hay `GEMINI_API_KEY`: la
condición de retiro se cumple. El respaldo se conserva hasta cerrar el Gate 3, porque las
pruebas del Bloque 41 y el registro de ejecución vigente lo usan. Sin clave, esas tres
pruebas se omiten con su motivo.
