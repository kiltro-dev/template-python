/* Lucerna: mejoras del lector en el navegador.
   Sin dependencias ni paso de compilación: módulos ES que el navegador carga solo.
   La página funciona sin esto; aquí se agrega tema, progreso, índice activo,
   código con resaltado, buscador y chat.

   Estructura (cada carpeta agrupa una responsabilidad, como componentes):
     estado.js              datos de la página compartidos (curso, lección actual)
     utils/                 ayudantes sin DOM propio: almacén, crear elementos, texto
     componentes/           una pieza de la interfaz por archivo o carpeta
       tema.js, cajon.js, progreso.js, indice.js
       codigo/              resaltador de sintaxis y bloques con botón Copiar
       buscador/            ventana de búsqueda (ui) y puntuación (lógica)
       chat/                conversación, tamaño del chat y divisores arrastrables
   El orden de las importaciones es el orden en que arranca cada pieza. */

import "./js/componentes/tema.js";
import "./js/componentes/cajon.js";
import "./js/componentes/progreso.js";
import "./js/componentes/indice.js";
import "./js/componentes/codigo/bloques.js";
import "./js/componentes/chat/chat.js";
import "./js/componentes/buscador/buscador.js";
import "./js/componentes/chat/modos.js";
import "./js/componentes/chat/flotante.js";
