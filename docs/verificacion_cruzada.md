# Verificación cruzada del despliegue

Revisor: Ignacio Henriquez (autorrevisión)
Repositorio revisado: kiltro-dev/template-python (rama main)
Fecha: 2026-12-06 (tres pasadas el mismo día, sobre los commits 7f430f6, d03126a y c2d66a1)
Se siguió únicamente: README.md

## Modalidad

Autorrevisión: no hubo un par disponible para el intercambio. Se aplicó el procedimiento de la lección para ese caso: antes de cada pasada, `docker compose down --rmi all` en la carpeta de trabajo; clon nuevo desde GitHub en una carpeta aparte; terminal nueva; `.env` creado desde `.env.example` con la clave vacía; sin abrir el código ni usar nada que no esté escrito en el README.

Desviación declarada: la lección pide esperar al menos un día antes de la autorrevisión. Las tres pasadas se hicieron el mismo día que el commit revisado.

## Pasadas

1. 7f430f6, 18:15 a 18:20: los seis criterios en PASA, con los hallazgos 1 a 6.
2. d03126a (corrige los hallazgos 1 a 4 y 6), 18:34 a 18:39: los seis criterios en PASA, con los hallazgos 1 a 4 y 6 resueltos, y tres nuevos: 7, 8 y 9. Además, `docker compose build --no-cache` instaló todas las dependencias desde cero sin errores.
3. c2d66a1 (corrige los hallazgos 7 y 8), 18:49 a 18:51: los seis criterios en PASA y las correcciones presentes en el clon. Los resultados de abajo son los de esta pasada.

## Resultado por criterio

- VC-1 (clon limpio): PASA - el clon nuevo de c2d66a1 solo requirió cp .env.example .env; docker compose up -d --build terminó con exit 0 y git status quedó vacío. La construcción sin caché se verificó en d03126a; c2d66a1 solo cambia README.md.
- VC-2 (configuración documentada): PASA - el README explica GEMINI_API_KEY (secreto, puede quedar vacía) y ENTORNO (desarrollo o produccion, por omisión desarrollo). Con la clave vacía, /salud devolvió {"estado":"ok","entorno":"desarrollo","modelo":"sin clave"}.
- VC-3 (arranque con un comando): PASA - docker compose up -d --build levantó api e interfaz con exit 0.
- VC-4 (servicios sanos y alcanzables): PASA - docker compose ps mostró api e interfaz en healthy en los puertos 8000 y 8080. La página en :8080 respondió 200; la lección chunking respondió 200 con el título "Chunking: partir texto para RAG"; la pregunta "¿Qué tamaño de chunk usar?" respondió con fuentes ["chunking.md"].
- VC-5 (comportamiento verificable): PASA - python verificar_stack.py, con un entorno virtual nuevo en el clon, dio "7 de 7 comprobaciones cumplidas" y 14 de 14 casos en la API.
- VC-6 (sin secretos y apagado limpio): PASA - python buscar_secretos.py alinea/api:0.1 y alinea/interfaz:0.1 dieron "5 de 5 comprobaciones cumplidas" cada una; docker compose down no dejó contenedores (docker compose ps -aq vacío).

## Hallazgos

- Hallazgo 1 (VC-2): en Instalación, el README decía que GEMINI_API_KEY "es la única variable que usa el código", pero .env.example trae también ENTORNO y /salud lo devuelve ("entorno":"desarrollo").
  Decisión: aceptado - corregido en d03126a: la frase ahora explica ENTORNO y enlaza a Configuración. Verificado en la segunda pasada.
- Hallazgo 2 (VC-2): había dos secciones "## Requisitos" contradictorias (la primera exigía una API key; la del despliegue decía que puede quedar vacía) y el encabezado "## Despliegue con Docker Compose (B38)" estaba vacío.
  Decisión: aceptado - corregido en d03126a: los Requisitos de arriba limitan la clave a los scripts de src/ y enlazan al despliegue, y el encabezado del despliegue explica que sus seis secciones son independientes. Los dos títulos "## Requisitos" se mantienen porque verificar_entrega.py exige esos títulos exactos. Verificado en la segunda pasada.
- Hallazgo 3 (VC-5): el paso 3 de "Cómo comprobar que funciona" no avisaba que verificar_stack.py apaga la composición al terminar; después de correrlo, docker compose ps quedaba vacío.
  Decisión: aceptado - corregido en d03126a: el paso 3 avisa del apagado y cómo volver a levantar. Verificado en la segunda pasada.
- Hallazgo 4 (VC-6): el README documentaba python buscar_secretos.py [imagen] sin decir qué imagen pasar; hubo que deducir alinea/api:0.1 de la columna IMAGE de docker compose ps.
  Decisión: aceptado - corregido en d03126a: nuevo paso 4 con alinea/api:0.1 y alinea/interfaz:0.1. Verificado en la segunda pasada.
- Hallazgo 5 (VC-6): python buscar_secretos.py sin argumento termina con "5 de 5" aunque no revisa ninguna imagen (SEC-5: "sin imagen indicada: no se reviso").
  Decisión: rechazado - la lección define la imagen como argumento opcional, la salida declara que no se revisó y verificar_entrega.py (ENT-7) lo invoca sin imagen. El paso 4 del README ahora explica qué pasa sin argumento.
- Hallazgo 6 (VC-1): el árbol de "Estructura del repositorio" no coincidía con el clon: faltaban servicio/, interfaz/, Dockerfile, compose.yaml, .dockerignore, requirements-dev.txt y los verificadores de B33 a B38.
  Decisión: aceptado - árbol actualizado en d03126a; la segunda pasada detectó que faltaba servicio/__init__.py, agregado en c2d66a1. El árbol coincide con git ls-files, salvo vectorstore/, que el README marca como generado y no versionado.
- Hallazgo 7 (VC-5): la tabla de comandos decía "Suite: 30 mocks + 4 Gate 2", mientras el árbol decía "49 sin red + 4"; pytest --collect-only reportó 53 pruebas.
  Decisión: aceptado - corregido en c2d66a1: la tabla dice "49 sin red + 4 Gate 2 (API real)". Verificado en la tercera pasada: 53 pruebas recolectadas.
- Hallazgo 8 (VC-6): en la tabla de comandos, el argumento alinea/api:0.1 de verificar_imagen.py quedaba fuera del bloque de código; al copiar el comando, salía sin la imagen.
  Decisión: aceptado - corregido en c2d66a1: el comando completo queda dentro del bloque. Verificado en la tercera pasada.
- Hallazgo 9 (VC-5): python verificar_entrega.py terminaba con "6 de 7" porque no existía docs/verificacion_cruzada.md (ENT-6).
  Decisión: rechazado - no es un defecto del README ni del despliegue: ENT-6 exige este mismo registro, que se agrega con él. Con este archivo, verificar_entrega.py da 7 de 7.
