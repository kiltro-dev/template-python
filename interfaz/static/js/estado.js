/* Datos de la página que comparten los componentes: el curso (JSON embebido),
   la lección actual y algunos atributos del dispositivo. */

export var raiz = document.documentElement;
export var cuerpo = document.body;
var contenido = document.getElementById("contenido");
export var leccionActual = contenido ? contenido.dataset.leccion : "";
export var curso = null;
try {
  curso = JSON.parse(document.getElementById("datos-curso").textContent);
} catch (e) {
  curso = null;
}
export var lecciones = [];
if (curso && curso.modulos) {
  curso.modulos.forEach(function (m) {
    m.lecciones.forEach(function (l) {
      lecciones.push({ id: l.id, titulo: l.titulo, resumen: l.resumen, modulo: m.titulo, orden: l.orden });
    });
  });
}
export var porId = {};
lecciones.forEach(function (l) { porId[l.id] = l; });
export var tactil = window.matchMedia("(pointer: coarse)").matches;
