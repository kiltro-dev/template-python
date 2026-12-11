import { raiz } from "../../estado.js";
import { guardar } from "../../utils/almacen.js";
import { modoActual } from "./modo.js";
import { seguirTransicion } from "./divisores.js";

/* ---------- Tamaño del chat: normal, maximizado u oculto ---------- */
var CLAVE_MODO = "lucerna-chat-modo";
var botonesModo = document.querySelectorAll("[data-modo-chat]");
export function aplicarModo(modo, restablecer) {
  if (modo !== "normal") raiz.dataset.chat = modo; else delete raiz.dataset.chat;
  guardar(CLAVE_MODO, modo);
  if (restablecer) {  // elegir un tamaño con los botones descarta el ancho arrastrado
    raiz.style.removeProperty("--ancho-chat");
    raiz.style.removeProperty("--ancho-chat-max");
    guardar("lucerna-ancho-chat", "");
    guardar("lucerna-ancho-chat-max", "");
  }
  botonesModo.forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.modoChat === modo)); });
  seguirTransicion();
}
botonesModo.forEach(function (b) {
  b.addEventListener("click", function () {
    var pedido = b.dataset.modoChat;
    aplicarModo(modoActual() === pedido ? "normal" : pedido, true);  // pulsar de nuevo vuelve al tamaño normal
  });
});
aplicarModo(modoActual());  // alinea los botones con el modo recordado

