import { lecciones } from "../../estado.js";
import { crear } from "../../utils/dom.js";
import { cerrarCajon } from "../cajon.js";
import { enviarPregunta } from "../chat/chat.js";
import { buscar } from "./busqueda.js";

/* ---------- Buscador ---------- */
var buscador = document.getElementById("buscador");
var entrada = document.getElementById("buscador-entrada");
var resultados = document.getElementById("buscador-resultados");
var elegido = 0;
var focoPrevio = null;
function pintarResultados() {
  var consulta = entrada.value;
  var lista = buscar(consulta).slice(0, 8);
  var opciones = [];
  lista.forEach(function (l) {
    var a = crear("a");
    a.href = "/?leccion=" + encodeURIComponent(l.id);
    a.appendChild(document.createTextNode(String(l.orden).padStart(2, "0") + " · " + l.titulo));
    a.appendChild(crear("small", "", l.resumen));
    opciones.push(a);
  });
  if (consulta.trim().length >= 3) {
    var p = crear("a");
    p.href = "#chat";
    p.dataset.preguntar = consulta.trim();
    p.appendChild(document.createTextNode("Preguntar al tutor: «" + consulta.trim() + "»"));
    p.appendChild(crear("small", "", "Responde con el material del curso y cita la lección."));
    // Sin lecciones que calcen, lo primero es preguntar.
    if (lista.length) opciones.push(p); else opciones.unshift(p);
  }
  elegido = Math.max(0, Math.min(elegido, opciones.length - 1));
  resultados.textContent = "";
  opciones.forEach(function (a, i) {
    var li = crear("li");
    li.setAttribute("role", "option");
    if (i === elegido) { li.className = "elegido"; li.setAttribute("aria-selected", "true"); }
    li.appendChild(a);
    resultados.appendChild(li);
  });
  if (!opciones.length) resultados.appendChild(crear("li", "vacio", "Sin resultados. Escribe al menos 3 letras para preguntarle al tutor."));
  var marcado = resultados.querySelector("li.elegido");
  if (marcado) marcado.scrollIntoView({ block: "nearest" });
}
function abrirBuscador() {
  if (!buscador) return;
  focoPrevio = document.activeElement;
  buscador.hidden = false;
  entrada.value = "";
  elegido = 0;
  pintarResultados();
  entrada.focus();
}
function cerrarBuscador() {
  if (!buscador || buscador.hidden) return;
  buscador.hidden = true;
  if (focoPrevio && focoPrevio.focus) focoPrevio.focus();
}
function seguir(a) {
  if (!a) return;
  if (a.dataset.preguntar) {
    var texto = a.dataset.preguntar;
    cerrarBuscador();
    document.getElementById("chat").scrollIntoView({ behavior: "smooth", block: "start" });
    enviarPregunta(texto);
  } else {
    window.location.href = a.href;
  }
}
if (buscador) {
  document.querySelector(".buscar-abrir").addEventListener("click", abrirBuscador);
  buscador.addEventListener("click", function (ev) {
    if (ev.target === buscador) { cerrarBuscador(); return; }
    var a = ev.target.closest("a");
    if (a) { ev.preventDefault(); seguir(a); }
  });
  entrada.addEventListener("input", function () { elegido = 0; pintarResultados(); });
  buscador.addEventListener("keydown", function (ev) {
    var items = resultados.querySelectorAll("li a");
    if (ev.key === "ArrowDown") { elegido = Math.min(elegido + 1, items.length - 1); pintarResultados(); ev.preventDefault(); }
    else if (ev.key === "ArrowUp") { elegido = Math.max(elegido - 1, 0); pintarResultados(); ev.preventDefault(); }
    else if (ev.key === "Enter") { ev.preventDefault(); seguir(items[elegido]); }
    else if (ev.key === "Tab") {
      // El foco no sale del diálogo mientras está abierto.
      var enfocables = [entrada].concat(Array.prototype.slice.call(items));
      var i = enfocables.indexOf(document.activeElement);
      var siguiente = ev.shiftKey ? i - 1 : i + 1;
      if (siguiente < 0) siguiente = enfocables.length - 1;
      if (siguiente >= enfocables.length) siguiente = 0;
      enfocables[siguiente].focus();
      ev.preventDefault();
    }
  });
}
document.addEventListener("keydown", function (ev) {
  var escribiendo = /^(INPUT|TEXTAREA)$/.test(ev.target.tagName || "");
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") { ev.preventDefault(); abrirBuscador(); }
  else if (ev.key === "/" && !escribiendo && buscador && buscador.hidden) { ev.preventDefault(); abrirBuscador(); }
  else if (ev.key === "Escape") { cerrarBuscador(); cerrarCajon(); }
});
