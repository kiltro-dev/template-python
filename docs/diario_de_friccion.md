# Diario de fricción del caso modelo

Proyecto seguido: una copia de Lucerna con un README de seis líneas, en un
clon aparte, con un entorno virtual nuevo y sin Docker.
Cada fila es un momento en que me detuve o tuve que adivinar.

| Nº | Qué pasó | Qué faltaba | Sección |
|----|----------|-------------|---------|
| 1 | La raíz tiene 61 entradas, mezcladas con decenas de verificar_*.py, y ninguna guía de cuál importa. | Qué hay en cada carpeta. | Estructura |
| 2 | El README solo decía "docker compose up". No supe qué necesitaba tener antes, ni qué versión de Python, ni qué puertos libres. | Lo que hay que tener antes de empezar. | Requisitos |
| 3 | Con el entorno nuevo y "pip install -r requirements.txt", pytest dijo "No module named pytest". Ese archivo solo trae 5 paquetes de la API. | Los pasos de instalación. | Instalación |
| 4 | Instalé pytest a mano y falló con "No module named langgraph". Hay dos archivos de requisitos y nada dice cuál sirve para qué. | Qué archivo instalar y para qué. | Instalación |
| 5 | Sin Docker no supe cómo arrancar la API. Lo encontré leyendo la última línea del Dockerfile. | El comando para arrancar sin contenedor. | Cómo arrancar |
| 6 | Arranqué la interfaz con uvicorn y respondió "api_no_disponible": apunta a http://api:8000, un nombre que solo existe dentro de Docker. Lo resolví leyendo interfaz/main.py (variable API_URL). | Cómo levantar la interfaz sin contenedor. | Cómo arrancar |
| 7 | "/salud" respondió "modelo": "sin clave" junto a "estado": "ok" y no supe si era un error. | Qué debe verse cuando todo va bien. | Cómo comprobar |
| 8 | El archivo ".env.example" quedó oculto y ninguna variable estaba explicada. Además, el código lee otras seis (TOP_K, UMBRAL, CORPUS_DIR...) que ese archivo no trae. | Cada variable, si es secreto y su valor por omisión. | Configuración |
| 9 | No supe qué enviar a "/consultas": usé "question" y dio 422; sin la cabecera Content-Type, el error hablaba de un objeto inválido y no del problema real. Las preguntas aceptan de 3 a 500 caracteres y "ok" también dio 422. | Las operaciones, el cuerpo de cada una y sus límites. | Descripción |
| 10 | Una respuesta citó "chunking.md" y probé "/lecciones/chunking.md": 422. El identificador va sin extensión (chunking). Nada lo decía. | El formato del identificador de lección. | Descripción |
| 11 | Con MODELO=real y sin clave, la API respondió 503 "modelo_no_disponible". Las respuestas por omisión salían de resúmenes del curso y "/salud" decía "simulado". Nada explicaba por qué. | Por qué el modelo es simulado por omisión y cuándo cambiarlo. | Decisiones |
| 12 | "¿Cómo desfragmento el disco?" respondió sobre el tamaño de los chunks. No supe si era un error. | Lo que se sabe que no hace bien. | Limitaciones |
| 13 | Con el puerto 8000 ocupado, uvicorn dijo "address already in use". | Qué hacer cuando el puerto está ocupado. | Problemas frecuentes |
