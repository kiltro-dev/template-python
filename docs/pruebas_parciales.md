# Plan de pruebas parciales

Cada pieza del servicio con lógica propia, probada sola: sin red, sin clave
y sin Docker. La columna "Detectado" copia lo que mostró
`verificar_defectos.py` el 2026-12-06, no lo esperado.

| Componente | Entrada | Salida | Doble | Archivo | Defecto introducido | Detectado |
|---|---|---|---|---|---|---|
| recuperar | pregunta (texto) | lista de {fuente, texto} | ninguno: datos simulados del material | tests/parciales/test_recuperar.py | clave "texto" renombrada a "contenido" | sí |
| construir_prompt | pregunta y fragmentos | texto del prompt | fragmentos escritos a mano | tests/parciales/test_prompt.py | el prompt pierde el contexto | sí |
| generar (modelo) | texto del prompt | texto de la respuesta | modelo simulado con prompts escritos a mano | tests/parciales/test_modelo.py | devuelve un diccionario en lugar de un texto | sí |
| empaquetar | texto y fragmentos | pareja (texto, fuentes sin repetir) | fragmentos escritos a mano | tests/parciales/test_empaquetar.py | repite las fuentes | sí |
| configuración | variables de entorno | entorno, clave, estado del modelo | monkeypatch con valores falsos | tests/parciales/test_config.py | pedir la clave sin ella ya no falla | sí |
| lecciones (obtener_leccion) | identificador de lección | {titulo, md} o None | ninguno: datos simulados | tests/parciales/test_lecciones.py | corrige mayúsculas: "Chunking" devuelve la lección | sí |

Además de los seis archivos del plan, `tests/parciales/` tiene
`test_cadena.py` (pruebas de par y de cadena, con un modelo espía) y
`test_contratos.py` (las guardias de `servicio/contratos.py`).

## Cómo repetir cada defecto

Desde la raíz del repositorio. Cada comando trabaja sobre una copia
temporal, así que el código no se modifica:

```
python verificar_defectos.py servicio/cadena.py '"texto": e[' '"contenido": e[' tests/parciales/test_recuperar.py
python verificar_defectos.py servicio/cadena.py '{contexto}' '' tests/parciales/test_prompt.py
python verificar_defectos.py servicio/cadena.py 'return lineas[0] if lineas else SIN_INFORMACION' 'return {"respuesta": lineas[0]} if lineas else SIN_INFORMACION' tests/parciales/test_modelo.py
python verificar_defectos.py servicio/cadena.py 'if fragmento["fuente"] not in fuentes:' 'if True:' tests/parciales/test_empaquetar.py
python verificar_defectos.py servicio/config.py 'if not clave:' 'if False:' tests/parciales/test_config.py
python verificar_defectos.py servicio/logica.py 'LECCIONES.get(leccion_id)' 'LECCIONES.get(leccion_id.lower())' tests/parciales/test_lecciones.py
```

| Componente | Pruebas que fallaron con el defecto |
|---|---|
| recuperar | 3: chunking, embeddings y el contrato |
| construir_prompt | 2: pregunta y contexto, varios fragmentos por línea |
| generar | 2: responde con el contexto, y el contrato |
| empaquetar | 1: no repite fuentes |
| configuración | 2: pedir la clave sin ella, y el contrato |
| lecciones | 1: no corrige identificadores mal escritos |
