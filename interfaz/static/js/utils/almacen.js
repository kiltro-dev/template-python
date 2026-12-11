/* Lectura y escritura en localStorage/sessionStorage sin romper en modo privado. */

export function guardar(clave, valor, almacen) {
  try { (almacen || localStorage).setItem(clave, valor); } catch (e) { /* modo privado */ }
}

export function leer(clave, almacen) {
  try { return (almacen || localStorage).getItem(clave); } catch (e) { return null; }
}
