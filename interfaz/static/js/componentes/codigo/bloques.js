import { crear } from "../../utils/dom.js";
import { REGLAS, ALIAS, ROTULO, resaltar } from "./resaltador.js";

/* ---------- Bloques de código: barra con lenguaje y botón Copiar (fuera del desplazamiento) ---------- */
document.querySelectorAll(".cuerpo pre").forEach(function (pre) {
  var codigo = pre.querySelector("code") || pre;
  var lenguaje = ((codigo.className.match(/language-([\w-]+)/) || [])[1] || "").toLowerCase();
  lenguaje = ALIAS[lenguaje] || lenguaje;
  var original = codigo.textContent;
  if (REGLAS[lenguaje]) { try { resaltar(codigo, lenguaje); } catch (e) { codigo.textContent = original; } }

  var bloque = crear("div", "bloque-codigo");
  var barra = crear("div", "codigo-barra");
  barra.appendChild(crear("span", "", ROTULO[lenguaje] || lenguaje || "Código"));
  pre.parentNode.insertBefore(bloque, pre);
  bloque.appendChild(barra);
  bloque.appendChild(pre);
  var boton = crear("button", "copiar", "Copiar");
  boton.type = "button";
  function copiado() {
    boton.textContent = "Copiado";
    setTimeout(function () { boton.textContent = "Copiar"; }, 1500);
  }
  function copiarConRespaldo(texto) {  // sin portapapeles moderno (p. ej. http fuera de localhost)
    var t = document.createElement("textarea");
    t.value = texto; t.setAttribute("readonly", ""); t.style.cssText = "position:fixed;opacity:0;top:0;left:0";
    document.body.appendChild(t); t.select();
    var bien = false;
    try { bien = document.execCommand("copy"); } catch (e) { bien = false; }
    document.body.removeChild(t);
    if (bien) copiado();
  }
  boton.addEventListener("click", function () {
    var texto = original.trim();
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(texto).then(copiado, function () { copiarConRespaldo(texto); });
    } else {
      copiarConRespaldo(texto);
    }
  });
  barra.appendChild(boton);
});
