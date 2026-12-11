import { curso, lecciones, porId, leccionActual } from "../estado.js";
import { guardar, leer } from "../utils/almacen.js";

/* ---------- Progreso ---------- */
var CLAVE_PROGRESO = "lucerna-progreso:" + (curso ? curso.id : "curso");
var progreso = {};
try { progreso = JSON.parse(leer(CLAVE_PROGRESO) || "{}"); } catch (e) { progreso = {}; }

function pintarProgreso() {
  var hechas = 0;
  document.querySelectorAll(".modulo a[data-id]").forEach(function (a) {
    var estado = progreso[a.dataset.id];
    a.classList.toggle("visto", estado === "visto");
    a.classList.toggle("completada", estado === "completada");
    if (estado === "completada") hechas += 1;
  });
  var n = document.getElementById("progreso-n");
  var relleno = document.getElementById("progreso-relleno");
  if (n) n.textContent = String(hechas);
  if (relleno && lecciones.length) relleno.style.width = (100 * hechas / lecciones.length) + "%";
  var boton = document.getElementById("completar");
  if (boton && leccionActual && porId[leccionActual]) {
    var lista = progreso[leccionActual] === "completada";
    boton.hidden = false;
    boton.setAttribute("aria-pressed", String(lista));
    boton.textContent = lista ? "Completada ✓ (deshacer)" : "Marcar como completada";
  }
}
if (leccionActual && porId[leccionActual] && !progreso[leccionActual]) {
  progreso[leccionActual] = "visto";
  guardar(CLAVE_PROGRESO, JSON.stringify(progreso));
}
var botonCompletar = document.getElementById("completar");
if (botonCompletar) {
  botonCompletar.addEventListener("click", function () {
    progreso[leccionActual] = progreso[leccionActual] === "completada" ? "visto" : "completada";
    guardar(CLAVE_PROGRESO, JSON.stringify(progreso));
    pintarProgreso();
  });
}
pintarProgreso();
