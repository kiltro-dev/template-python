import { curso, porId, leccionActual, tactil } from "../../estado.js";
import { guardar, leer } from "../../utils/almacen.js";
import { crear } from "../../utils/dom.js";
import { mostrarRestantes, tarjetaLimite } from "./limite.js";

/* ---------- Chat ---------- */
var formulario = document.getElementById("formulario");
var pregunta = document.getElementById("pregunta");
var mensajes = document.getElementById("mensajes");
var contador = document.getElementById("contador");
var CLAVE_CHAT = "lucerna-chat:" + (curso ? curso.id : "curso");
var historial = [];
// La memoria de la conversación vive en el servicio (Bloque 22): la página
// solo manda el identificador de su sesión, uno por pestaña.
var CLAVE_SESION = "lucerna-sesion:" + (curso ? curso.id : "curso");
function nuevaSesion() {
  var id = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(36).slice(2);
  guardar(CLAVE_SESION, id, sessionStorage);
  return id;
}
var sesion = leer(CLAVE_SESION, sessionStorage) || nuevaSesion();
var ocupado = false;
var borrar = document.getElementById("borrar-chat");
if (borrar) {
  borrar.addEventListener("click", function () {
    if (ocupado) return; // la respuesta en camino se agregaría a un chat vacío
    // El servicio olvida la sesión; la siguiente conversación empieza con otra.
    fetch("/olvidar/" + encodeURIComponent(sesion), { method: "DELETE" }).catch(function () {});
    sesion = nuevaSesion();
    historial = [];
    guardar(CLAVE_CHAT, "[]", sessionStorage);
    mensajes.textContent = "";
    borrar.hidden = true;
    pregunta.focus();
  });
}

function alFinal() {
  mensajes.scrollTop = mensajes.scrollHeight;
}
function idDeFuente(fuente) {
  return String(fuente).replace(/\.md$/, "");
}
function pintarFuentes(li, fuentes) {
  var caja = crear("div", "fuentes");
  if (!fuentes.length) {
    caja.appendChild(crear("span", "sin-fuente", "Sin fuente: el material no cubre esta pregunta."));
  } else {
    caja.appendChild(crear("span", "fuentes-titulo", "Fuentes"));
    fuentes.forEach(function (fuente) {
      var id = idDeFuente(fuente);
      var a = crear("a", "cita");
      a.href = "/?leccion=" + encodeURIComponent(id);
      var datos = porId[id];
      a.textContent = datos ? String(datos.orden).padStart(2, "0") + " · " + datos.titulo : fuente;
      a.title = fuente + (id === leccionActual ? " (esta lección)" : "");
      caja.appendChild(a);
    });
  }
  li.appendChild(caja);
}
function pintar(m) {
  if (m.limite) return mostrar(tarjetaLimite(m.limite));
  var li = crear("li", "mensaje " + m.clase, m.texto);
  if (m.aviso) li.insertBefore(crear("span", "aviso-respaldo", m.aviso), li.firstChild);
  if (m.fuentes) pintarFuentes(li, m.fuentes);
  if (m.traza) li.appendChild(crear("span", "traza", m.traza));
  return mostrar(li);
}
function mostrar(li) {
  mensajes.appendChild(li);
  if (borrar) borrar.hidden = false;
  // La tarjeta del tope es alta: se muestra desde su comienzo.
  if (li.classList.contains("limite")) {
    mensajes.scrollTop += li.getBoundingClientRect().top - mensajes.getBoundingClientRect().top - 8;
  } else alFinal();
  return li;
}
// Una sola tarjeta del tope en la conversación: la nueva reemplaza a la anterior.
function agregarLimite(limite) {
  historial = historial.filter(function (m) { return !m.limite; });
  var anterior = mensajes.querySelector(".limite");
  if (anterior) anterior.remove();
  agregar({ clase: "tutor", limite: limite });
  if (limite.motivo === "visitante") mostrarRestantes(0);
}
function agregar(m) {
  historial.push(m);
  historial = historial.slice(-30);
  guardar(CLAVE_CHAT, JSON.stringify(historial), sessionStorage);
  return pintar(m);
}
// La conversación sigue al cambiar de lección (por pestaña, no se guarda en el servidor).
try { historial = JSON.parse(leer(CLAVE_CHAT, sessionStorage) || "[]"); } catch (e) { historial = []; }
historial.forEach(pintar);
mostrarRestantes();

function mensajeDeError(estado, datos) {
  if (estado === 422) return "La pregunta debe tener entre 3 y 500 caracteres.";
  if (datos && datos.mensaje) return datos.mensaje;
  return "No se pudo obtener respuesta (" + estado + "). Intenta de nuevo.";
}
export function enviarPregunta(texto) {
  texto = (texto || "").trim();
  if (ocupado || !texto) return false;
  ocupado = true;
  var boton = formulario.querySelector("button");
  boton.disabled = true;
  formulario.setAttribute("aria-busy", "true");
  agregar({ clase: "usuario", texto: texto });
  var espera = pintar({ clase: "tutor pensando", texto: "Buscando en el material…" });
  var inicio = performance.now();
  function devolverTexto() {
    // Tras un error, la pregunta vuelve al campo para reintentar.
    if (!pregunta.value.trim()) { pregunta.value = texto; actualizarContador(); }
  }
  fetch("/preguntar", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ texto: texto, sesion: sesion })
  })
    .then(function (r) {
      var traza = r.headers.get("X-Request-ID");
      return r.json().catch(function () { return null; }).then(function (datos) {
        return { estado: r.status, datos: datos, traza: traza };
      });
    })
    .then(function (res) {
      espera.remove();
      if (res.estado === 200 && res.datos) {
        var ms = Math.round(performance.now() - inicio);
        agregar({
          clase: "tutor",
          // Con sugerencia se muestra ella; la abstención sigue en el JSON.
          texto: res.datos.sugerencia || res.datos.respuesta,
          fuentes: res.datos.sugerencia ? null : res.datos.fuentes || [],
          aviso: res.datos.aviso || "",
          traza: res.traza ? "traza " + res.traza.slice(0, 8) + " · " + ms + " ms" : ""
        });
        mostrarRestantes(res.datos.restantes);
      } else if (res.estado === 429 && res.datos && res.datos.limite) {
        agregarLimite({ motivo: res.datos.motivo, maximo: res.datos.maximo });
      } else {
        agregar({
          clase: "tutor error",
          texto: mensajeDeError(res.estado, res.datos),
          traza: res.traza ? "traza " + res.traza.slice(0, 8) : ""
        });
        devolverTexto();
      }
    })
    .catch(function () {
      espera.remove();
      agregar({ clase: "tutor error", texto: "Sin conexión con la interfaz. Revisa tu red e intenta de nuevo." });
      devolverTexto();
    })
    .finally(function () {
      ocupado = false;
      boton.disabled = false;
      formulario.removeAttribute("aria-busy");
    });
  return true;
}
function actualizarContador() {
  contador.textContent = pregunta.value.length + "/500";
}
if (formulario) {
  formulario.addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (ocupado) return; // la pregunta queda en el campo hasta que termine la anterior
    var texto = pregunta.value;
    // La API pide 3 caracteres como mínimo (contrato de la lección). Una respuesta corta de verdad
    // ("ok", "si", "no") se envía con un punto y dice lo mismo; lo que no es texto ("?", "..") no.
    if (texto.trim().length < 3 && /[a-zA-ZÀ-ÿ0-9]/.test(texto.trim())) texto = texto.trim() + ".";
    if (texto.trim().length < 3) {
      agregar({ clase: "tutor error", texto: "Escribe al menos 3 caracteres." });
      return;
    }
    if (enviarPregunta(texto)) {
      pregunta.value = "";
      actualizarContador();
    }
  });
  pregunta.addEventListener("keydown", function (ev) {
    // En pantallas táctiles Enter es salto de línea: se envía con el botón.
    if (ev.key === "Enter" && !ev.shiftKey && !tactil) {
      ev.preventDefault();
      formulario.requestSubmit();
    }
  });
  pregunta.addEventListener("input", actualizarContador);
}
