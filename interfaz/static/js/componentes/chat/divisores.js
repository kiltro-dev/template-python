import { raiz } from "../../estado.js";
import { guardar } from "../../utils/almacen.js";
import { crear } from "../../utils/dom.js";
import { modoActual } from "./modo.js";
import { anchoMenuEnRejilla, actualizarMenuPlegado, menuPlegado } from "./menu-plegable.js";

var divChat = null, divBarra = null;
export function seguirTransicion() {  // reposiciona los divisores mientras la rejilla se anima
  var t0 = performance.now();
  (function paso() {
    posicionarDivisores();
    if (performance.now() - t0 < 380) requestAnimationFrame(paso);
  })();
}
/* ---------- Divisores: arrastra para repartir el ancho entre menú, lección y chat ---------- */
var marco = document.querySelector(".marco");
var barraEl = document.querySelector(".barra");
var lateralEl = document.querySelector(".lateral");
function escritorio() { return window.matchMedia("(min-width: 821px)").matches; }
function barraFija() { return window.matchMedia("(min-width: 1181px)").matches && !menuPlegado() && modoActual() !== "max"; }
function crearDivisor(etiqueta) {
  var d = crear("div", "divisor");
  d.setAttribute("role", "separator");
  d.setAttribute("aria-orientation", "vertical");
  d.setAttribute("aria-label", etiqueta);
  d.tabIndex = 0;
  d.appendChild(crear("span", "divisor-asa"));
  document.body.appendChild(d);
  return d;
}
export function posicionarDivisores() {
  if (!divChat || !marco) return;
  actualizarMenuPlegado();
  var conChat = escritorio() && modoActual() !== "oculto" && lateralEl;
  divChat.style.display = conChat ? "block" : "none";
  if (conChat) divChat.style.left = lateralEl.getBoundingClientRect().left + "px";
  var conBarra = barraFija() && barraEl;
  divBarra.style.display = conBarra ? "block" : "none";
  if (conBarra) divBarra.style.left = barraEl.getBoundingClientRect().right + "px";
}
function dividir(divisor, cfg) {
  function fijar(px, persistir) {
    px = Math.max(cfg.min, Math.min(cfg.max(), Math.round(px)));
    raiz.style.setProperty(cfg.variable(), px + "px");
    divisor.setAttribute("aria-valuenow", String(px));
    posicionarDivisores();
    if (persistir) guardar(cfg.clave(), String(px));
  }
  divisor.addEventListener("pointerdown", function (e) {
    if (e.button !== 0) return;
    e.preventDefault();
    divisor.setPointerCapture(e.pointerId);
    divisor.classList.add("activo");
    raiz.classList.add("arrastrando");
  });
  divisor.addEventListener("pointermove", function (e) {
    if (divisor.classList.contains("activo")) fijar(cfg.desde(e.clientX), false);
  });
  function soltar() {
    if (!divisor.classList.contains("activo")) return;
    divisor.classList.remove("activo");
    raiz.classList.remove("arrastrando");
    guardar(cfg.clave(), String(Math.round(cfg.actual())));
  }
  divisor.addEventListener("pointerup", soltar);
  divisor.addEventListener("pointercancel", soltar);
  divisor.addEventListener("dblclick", function () {  // doble clic: vuelve al reparto por defecto
    raiz.style.removeProperty(cfg.variable());
    guardar(cfg.clave(), "");
    seguirTransicion();
  });
  divisor.addEventListener("keydown", function (e) {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    var paso = (e.key === "ArrowRight" ? 1 : -1) * 24 * cfg.sentido;
    fijar(cfg.actual() + paso, true);
  });
}
if (marco && lateralEl && barraEl) {
  divChat = crearDivisor("Ancho del chat: arrastra o usa las flechas; doble clic restablece");
  divBarra = crearDivisor("Ancho del menú de lecciones: arrastra o usa las flechas; doble clic restablece");
  dividir(divChat, {
    // Maximizado tiene su propio ancho: se puede achicar, nunca pasar de la mitad de la pantalla.
    variable: function () { return modoActual() === "max" ? "--ancho-chat-max" : "--ancho-chat"; },
    clave: function () { return modoActual() === "max" ? "lucerna-ancho-chat-max" : "lucerna-ancho-chat"; },
    min: 300, sentido: -1,
    max: function () { return Math.min(window.innerWidth / 2, marco.getBoundingClientRect().width - (barraFija() ? anchoMenuEnRejilla() : 0) - 420); },
    desde: function (x) { return marco.getBoundingClientRect().right - x; },
    actual: function () { return lateralEl.offsetWidth; }
  });
  dividir(divBarra, {
    variable: function () { return "--ancho-barra"; }, clave: function () { return "lucerna-ancho-barra"; }, min: 200, sentido: 1,
    max: function () { return Math.min(420, marco.getBoundingClientRect().width - lateralEl.offsetWidth - 420); },
    desde: function (x) { return x - marco.getBoundingClientRect().left; },
    actual: function () { return barraEl.offsetWidth; }
  });
  window.addEventListener("resize", posicionarDivisores);
  window.addEventListener("load", seguirTransicion);
  seguirTransicion();
}
