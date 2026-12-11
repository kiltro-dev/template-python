import { raiz } from "../../estado.js";

/* Tamaño actual del chat: "normal", "max" u "oculto" (atributo data-chat en <html>). */
export function modoActual() { return raiz.dataset.chat || "normal"; }
