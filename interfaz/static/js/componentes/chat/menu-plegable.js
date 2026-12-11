import { raiz } from "../../estado.js";
import { modoActual } from "./modo.js";

/* El menú de lecciones se pliega solo (queda el botón de hamburguesa) cuando el chat
   ocupa casi todo lo que puede expandirse con el menú visible. Tiene histéresis:
   se pliega al 90 % y vuelve al bajar del 80 %, para que no parpadee en el límite. */

var marco = document.querySelector(".marco");
var lateralEl = document.querySelector(".lateral");

export function anchoMenuEnRejilla() {
  var elegido = parseFloat(raiz.style.getPropertyValue("--ancho-barra"));
  var ancho = elegido || Math.min(310, Math.max(250, window.innerWidth * 0.17));
  return Math.min(ancho, window.innerWidth * 0.3);
}

export function menuPlegado() { return raiz.dataset.menu === "plegado"; }

export function actualizarMenuPlegado() {
  if (!marco || !lateralEl) return;
  var puede = window.matchMedia("(min-width: 1181px)").matches && modoActual() === "normal";
  if (!puede) { delete raiz.dataset.menu; return; }
  // Máximo del chat: la mitad de la pantalla, y 420 px como mínimo para la lección.
  var libre = Math.min(window.innerWidth / 2, marco.getBoundingClientRect().width - anchoMenuEnRejilla() - 420);
  var chat = lateralEl.offsetWidth;
  if (!menuPlegado() && chat >= libre * 0.9) raiz.dataset.menu = "plegado";
  else if (menuPlegado() && chat <= libre * 0.8) delete raiz.dataset.menu;
}
