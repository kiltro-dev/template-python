# Bitácora de ajustes

| Iteración | Qué falló | Palanca | Cambio | Antes | Después | Decisión |
|---|---|---|---|---|---|---|
| 1 | E-05: la pregunta con "fragmentos" en vez de "chunk" no encuentra nada | configuración (palabras clave) | agregar "fragment" a las palabras del fragmento de chunking | 10 de 12 | 11 de 12 | conservar |
| 2 | E-07: la respuesta a una pregunta compuesta tenía una sola parte | prompt (instrucción) | pedir "todo el contexto" en INSTRUCCION | 11 de 12 | 12 de 12 | conservar |
| 3 | "¿Qué es una base de datos vectorial?" respondía "no encuentro" | configuración (palabras clave) | agregar "vector" a las palabras del fragmento de embeddings | 12 de 12 | 11 de 12 | descartar |
| 4 | E-14 (control): "trozos" no encuentra nada | configuración (palabras clave) | agregar "trozo" a las palabras del fragmento de chunking | 13 de 14 | 14 de 14 | conservar |
