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

## Respaldo en ejecución (2026-12-26)

Con `PERMITIR_RESPALDO=1`, si todas las claves (`GEMINI_API_KEY` y `GEMINI_API_KEYS`) agotan su
cuota o dejan de ser válidas, la consulta no termina en 503: se responde copiando el pasaje
recuperado, con `modelo: "respaldo"` y un `aviso` que la página muestra. La traza anota
`motivo_respaldo` y la posición de cada clave que entra en enfriamiento, nunca su valor. Los
plazos de enfriamiento y su motivo están en `servicio/claves.py`.

Cualquier falla pasa a la siguiente clave, no solo las de cuota o de clave. Si el proveedor falla
(sobrecarga 5xx, red, tiempo agotado) con todas las claves, se repite con cada modelo de
`MODELOS_RESPALDO`. No se empieza otro intento pasados 11 s, para contestar antes de que la página
corte. Si aun así nadie responde, entra el mismo respaldo, con un aviso propio. Sin
`PERMITIR_RESPALDO`, eso termina en 503. Las fallas del proveedor no enfrían la clave. La traza
anota la posición de cada clave que falló y el tipo de error, y `modelo_respaldo` si contestó un
modelo de respaldo.
