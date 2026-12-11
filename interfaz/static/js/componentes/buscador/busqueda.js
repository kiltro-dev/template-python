import { lecciones } from "../../estado.js";
import { palabras } from "../../utils/texto.js";

export function buscar(consulta) {
  // Términos de 3+ letras; cada uno debe empezar una palabra ("de" no
  // cuenta, y "emb" encuentra "embeddings" pero no "membresía").
  var terminos = palabras(consulta).filter(function (t) { return t.length >= 3; });
  if (!terminos.length) return consulta.trim() ? [] : lecciones.slice();
  return lecciones
    .map(function (l) {
      var enTitulo = palabras(l.titulo), enResumen = palabras(l.resumen);
      var puntos = 0;
      terminos.forEach(function (t) {
        var empieza = function (p) { return p.indexOf(t) === 0; };
        if (enTitulo.some(empieza)) puntos += 3;
        if (enResumen.some(empieza)) puntos += 1;
      });
      return { leccion: l, puntos: puntos };
    })
    .filter(function (r) { return r.puntos > 0; })
    .sort(function (a, b) { return b.puntos - a.puntos || a.leccion.orden - b.leccion.orden; })
    .map(function (r) { return r.leccion; });
}
