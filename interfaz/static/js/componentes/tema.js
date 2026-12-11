import { raiz } from "../estado.js";
import { guardar } from "../utils/almacen.js";

/* ---------- Tema ---------- */
var botonTema = document.querySelector(".tema");
function oscuroAhora() {
  return raiz.dataset.tema
    ? raiz.dataset.tema === "oscuro"
    : window.matchMedia("(prefers-color-scheme: dark)").matches;
}
if (botonTema) {
  botonTema.setAttribute("aria-pressed", String(oscuroAhora()));
  botonTema.addEventListener("click", function () {
    var nuevo = oscuroAhora() ? "claro" : "oscuro";
    raiz.dataset.tema = nuevo;
    guardar("lucerna-tema", nuevo);
    botonTema.setAttribute("aria-pressed", String(nuevo === "oscuro"));
  });
}
