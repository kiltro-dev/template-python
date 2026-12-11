/* ---------- Índice activo: la última sección cuyo título ya pasó ---------- */
var enlacesIndice = document.querySelectorAll(".indice a");
var titulos = Array.prototype.slice.call(document.querySelectorAll(".cuerpo h2[id]"));
var pendiente = false;
function marcarSeccion() {
  pendiente = false;
  var limite = 120;
  var activo = titulos.length ? titulos[0].id : null;
  for (var i = 0; i < titulos.length; i++) {
    if (titulos[i].getBoundingClientRect().top <= limite) activo = titulos[i].id;
    else break;
  }
  enlacesIndice.forEach(function (a) {
    var es = a.getAttribute("href") === "#" + activo;
    a.classList.toggle("activa", es);
    if (es) a.setAttribute("aria-current", "location"); else a.removeAttribute("aria-current");
  });
}
if (titulos.length && enlacesIndice.length) {
  window.addEventListener("scroll", function () {
    if (!pendiente) { pendiente = true; requestAnimationFrame(marcarSeccion); }
  }, { passive: true });
  window.addEventListener("hashchange", marcarSeccion);
  marcarSeccion();
}
