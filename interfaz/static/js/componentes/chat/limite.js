/* La demo pública: cuántas preguntas quedan y, al llegar al tope, la tarjeta
   que invita a dejar el contacto. */
import { guardar, leer } from "../../utils/almacen.js";
import { crear } from "../../utils/dom.js";

var CLAVE_RESTANTES = "lucerna-restantes";
var CLAVE_CONTACTO = "lucerna-contacto";
var AVISO = "Usaremos estos datos solo para responderte sobre Lucerna";
var GRACIAS = "¡Gracias! Tus datos llegaron; te escribo pronto.";

export function mostrarRestantes(n) {
  var el = document.getElementById("restantes");
  if (!el) return;
  if (typeof n !== "number") {
    var guardado = leer(CLAVE_RESTANTES, sessionStorage); // al cambiar de lección
    if (guardado === null) return;
    n = Number(guardado);
  }
  guardar(CLAVE_RESTANTES, String(n), sessionStorage);
  el.textContent = n === 0 ? "sin preguntas de prueba"
    : n === 1 ? "te queda 1 pregunta de prueba"
    : "te quedan " + n + " preguntas de prueba";
  el.hidden = false;
}

function campo(formulario, nombre, etiqueta, tipo, maximo, obligatorio) {
  var caja = crear("label", "contacto-campo");
  caja.appendChild(crear("span", "", obligatorio ? etiqueta : etiqueta + " (opcional)"));
  var entrada = crear(tipo === "textarea" ? "textarea" : "input");
  if (tipo !== "textarea") entrada.type = tipo;
  else entrada.rows = 2;
  entrada.name = nombre;
  entrada.maxLength = maximo;
  entrada.required = obligatorio;
  entrada.autocomplete = { nombre: "name", email: "email", organizacion: "organization" }[nombre] || "off";
  caja.appendChild(entrada);
  formulario.appendChild(caja);
}

function problema(estado, datos) {
  if (estado === 422) {
    var nombres = ((datos && datos.campos) || []).map(function (c) { return c.campo; });
    return "Revisa estos datos: " + (nombres.join(", ").replace("acepta", "aceptación del aviso") || "formulario") + ".";
  }
  if (estado === 429 && datos && datos.mensaje) return datos.mensaje;
  return "No se pudieron enviar tus datos. Intenta de nuevo en un momento.";
}

function formularioContacto() {
  var formulario = crear("form", "contacto");
  campo(formulario, "nombre", "Nombre", "text", 80, true);
  campo(formulario, "email", "Email", "email", 254, true);
  campo(formulario, "organizacion", "Organización", "text", 120, false);
  campo(formulario, "mensaje", "Mensaje", "textarea", 1000, false);
  // Campo trampa: una persona no lo ve ni llega a él; un robot lo llena.
  var trampa = crear("input", "contacto-trampa");
  trampa.type = "text";
  trampa.name = "referencia";
  trampa.tabIndex = -1;
  trampa.autocomplete = "off";
  trampa.setAttribute("aria-hidden", "true");
  formulario.appendChild(trampa);
  var aviso = crear("label", "contacto-aviso");
  var acepta = crear("input");
  acepta.type = "checkbox";
  acepta.name = "acepta";
  acepta.required = true;
  aviso.appendChild(acepta);
  aviso.appendChild(crear("span", "", AVISO + "."));
  formulario.appendChild(aviso);
  var boton = crear("button", "boton", "Dejar mi contacto");
  boton.type = "submit";
  formulario.appendChild(boton);
  var estado = crear("p", "contacto-estado");
  estado.setAttribute("role", "status");
  formulario.appendChild(estado);

  formulario.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var datos = Object.fromEntries(new FormData(formulario));
    datos.acepta = acepta.checked;
    boton.disabled = true;
    estado.textContent = "Enviando…";
    estado.classList.remove("error");
    function fallo(texto) {
      boton.disabled = false;
      estado.textContent = texto;
      estado.classList.add("error");
    }
    fetch("/interesados", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos)
    })
      .then(function (r) {
        return r.json().catch(function () { return null; }).then(function (cuerpo) {
          if (r.status !== 200) return fallo(problema(r.status, cuerpo));
          guardar(CLAVE_CONTACTO, "1", sessionStorage);
          formulario.replaceWith(crear("p", "contacto-gracias", GRACIAS));
        });
      })
      .catch(function () { fallo("Sin conexión. Revisa tu red e intenta de nuevo."); });
  });
  return formulario;
}

export function tarjetaLimite(limite) {
  var li = crear("li", "mensaje tutor limite");
  li.appendChild(crear("p", "limite-titulo", limite.motivo === "global"
    ? "Por hoy la demo se quedó sin preguntas: hubo harta curiosidad 🙂."
    : "Ya hiciste tus " + limite.maximo + " preguntas de prueba 🙂 y el tutor se fue a tomar once."));
  li.appendChild(crear("p", "", "Lucerna es un producto: si te interesa para tu curso, academia o empresa, déjame tu contacto y te escribo."));
  li.appendChild(leer(CLAVE_CONTACTO, sessionStorage)
    ? crear("p", "contacto-gracias", GRACIAS)
    : formularioContacto());
  return li;
}
