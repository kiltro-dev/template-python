import { cuerpo } from "../estado.js";

/* ---------- Cajón de lecciones (tableta y móvil) ---------- */
var botonMenu = document.querySelector(".menu");
export function cerrarCajon() {
  if (!cuerpo.classList.contains("barra-abierta")) return;
  cuerpo.classList.remove("barra-abierta");
  if (botonMenu) {
    botonMenu.setAttribute("aria-expanded", "false");
    botonMenu.focus();
  }
}
if (botonMenu) {
  botonMenu.addEventListener("click", function () {
    var abierta = cuerpo.classList.toggle("barra-abierta");
    botonMenu.setAttribute("aria-expanded", String(abierta));
    if (abierta) {
      var actual = document.querySelector('#barra a[aria-current="page"]') || document.querySelector("#barra a");
      if (actual) actual.focus();
    }
  });
  document.addEventListener("click", function (ev) {
    if (ev.target.closest("#barra") || ev.target.closest(".menu")) return;
    cerrarCajon();
  });
}
