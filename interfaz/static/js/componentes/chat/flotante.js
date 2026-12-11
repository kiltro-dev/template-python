import { modoActual } from "./modo.js";
import { aplicarModo } from "./modos.js";

/* ---------- Botón flotante: solo mientras el chat no está a la vista ---------- */
var irAlChat = document.querySelector(".ir-al-chat");
var chat = document.getElementById("chat");
var pregunta = document.getElementById("pregunta");
if (irAlChat && chat && "IntersectionObserver" in window) {
  new IntersectionObserver(function (entradas) {
    irAlChat.classList.toggle("oculto", entradas[0].isIntersecting);
  }).observe(chat);
  irAlChat.addEventListener("click", function (e) {
    if (modoActual() === "oculto") { e.preventDefault(); aplicarModo("normal"); }  // restaura el chat minimizado
    setTimeout(function () { pregunta.focus({ preventScroll: true }); }, 300);
  });
}
