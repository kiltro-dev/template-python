/* Lucerna: mejoras del lector en el navegador.
   Sin dependencias. La página funciona sin este archivo; esto agrega
   tema, progreso, índice activo, copiar código, buscador y chat. */
(function () {
  "use strict";

  var raiz = document.documentElement;
  var cuerpo = document.body;
  var contenido = document.getElementById("contenido");
  var leccionActual = contenido ? contenido.dataset.leccion : "";
  var curso = null;
  try {
    curso = JSON.parse(document.getElementById("datos-curso").textContent);
  } catch (e) {
    curso = null;
  }
  var lecciones = [];
  if (curso && curso.modulos) {
    curso.modulos.forEach(function (m) {
      m.lecciones.forEach(function (l) {
        lecciones.push({ id: l.id, titulo: l.titulo, resumen: l.resumen, modulo: m.titulo, orden: l.orden });
      });
    });
  }
  var porId = {};
  lecciones.forEach(function (l) { porId[l.id] = l; });
  var tactil = window.matchMedia("(pointer: coarse)").matches;

  function guardar(clave, valor, almacen) {
    try { (almacen || localStorage).setItem(clave, valor); } catch (e) { /* modo privado */ }
  }
  function leer(clave, almacen) {
    try { return (almacen || localStorage).getItem(clave); } catch (e) { return null; }
  }
  function crear(etiqueta, clase, texto) {
    var el = document.createElement(etiqueta);
    if (clase) el.className = clase;
    if (texto !== undefined) el.textContent = texto;
    return el;
  }

  /* ---------- Tema ---------- */
  var botonTema = document.querySelector(".tema");
  function oscuroAhora() {
    return raiz.dataset.tema
      ? raiz.dataset.tema === "oscuro"
      : window.matchMedia("(prefers-color-scheme: dark)").matches;
  }
  if (botonTema) {
    botonTema.setAttribute("aria-pressed", String(oscuroAhora()));
    botonTema.addEventListener("click", function () {
      var nuevo = oscuroAhora() ? "claro" : "oscuro";
      raiz.dataset.tema = nuevo;
      guardar("lucerna-tema", nuevo);
      botonTema.setAttribute("aria-pressed", String(nuevo === "oscuro"));
    });
  }

  /* ---------- Cajón de lecciones (tableta y móvil) ---------- */
  var botonMenu = document.querySelector(".menu");
  function cerrarCajon() {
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

  /* ---------- Progreso ---------- */
  var CLAVE_PROGRESO = "lucerna-progreso:" + (curso ? curso.id : "curso");
  var progreso = {};
  try { progreso = JSON.parse(leer(CLAVE_PROGRESO) || "{}"); } catch (e) { progreso = {}; }

  function pintarProgreso() {
    var hechas = 0;
    document.querySelectorAll(".modulo a[data-id]").forEach(function (a) {
      var estado = progreso[a.dataset.id];
      a.classList.toggle("visto", estado === "visto");
      a.classList.toggle("completada", estado === "completada");
      if (estado === "completada") hechas += 1;
    });
    var n = document.getElementById("progreso-n");
    var relleno = document.getElementById("progreso-relleno");
    if (n) n.textContent = String(hechas);
    if (relleno && lecciones.length) relleno.style.width = (100 * hechas / lecciones.length) + "%";
    var boton = document.getElementById("completar");
    if (boton && leccionActual && porId[leccionActual]) {
      var lista = progreso[leccionActual] === "completada";
      boton.hidden = false;
      boton.setAttribute("aria-pressed", String(lista));
      boton.textContent = lista ? "Completada ✓ (deshacer)" : "Marcar como completada";
    }
  }
  if (leccionActual && porId[leccionActual] && !progreso[leccionActual]) {
    progreso[leccionActual] = "visto";
    guardar(CLAVE_PROGRESO, JSON.stringify(progreso));
  }
  var botonCompletar = document.getElementById("completar");
  if (botonCompletar) {
    botonCompletar.addEventListener("click", function () {
      progreso[leccionActual] = progreso[leccionActual] === "completada" ? "visto" : "completada";
      guardar(CLAVE_PROGRESO, JSON.stringify(progreso));
      pintarProgreso();
    });
  }
  pintarProgreso();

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

  /* ---------- Copiar código ---------- */
  document.querySelectorAll(".cuerpo pre").forEach(function (pre) {
    if (!navigator.clipboard) return;
    var codigo = pre.querySelector("code") || pre;
    var boton = crear("button", "copiar", "Copiar");
    boton.type = "button";
    boton.addEventListener("click", function () {
      navigator.clipboard.writeText(codigo.innerText.trim()).then(function () {
        boton.textContent = "Copiado";
        setTimeout(function () { boton.textContent = "Copiar"; }, 1500);
      });
    });
    pre.appendChild(boton);
  });

  /* ---------- Buscador ---------- */
  var buscador = document.getElementById("buscador");
  var entrada = document.getElementById("buscador-entrada");
  var resultados = document.getElementById("buscador-resultados");
  var elegido = 0;
  var focoPrevio = null;

  function normalizar(texto) {
    return (texto || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  }
  function palabras(texto) {
    return normalizar(texto).split(/[^a-z0-9]+/).filter(Boolean);
  }
  function buscar(consulta) {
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
  function pintarResultados() {
    var consulta = entrada.value;
    var lista = buscar(consulta).slice(0, 8);
    var opciones = [];
    lista.forEach(function (l) {
      var a = crear("a");
      a.href = "/?leccion=" + encodeURIComponent(l.id);
      a.appendChild(document.createTextNode(String(l.orden).padStart(2, "0") + " · " + l.titulo));
      a.appendChild(crear("small", "", l.resumen));
      opciones.push(a);
    });
    if (consulta.trim().length >= 3) {
      var p = crear("a");
      p.href = "#chat";
      p.dataset.preguntar = consulta.trim();
      p.appendChild(document.createTextNode("Preguntar al tutor: «" + consulta.trim() + "»"));
      p.appendChild(crear("small", "", "Responde con el material del curso y cita la lección."));
      // Sin lecciones que calcen, lo primero es preguntar.
      if (lista.length) opciones.push(p); else opciones.unshift(p);
    }
    elegido = Math.max(0, Math.min(elegido, opciones.length - 1));
    resultados.textContent = "";
    opciones.forEach(function (a, i) {
      var li = crear("li");
      li.setAttribute("role", "option");
      if (i === elegido) { li.className = "elegido"; li.setAttribute("aria-selected", "true"); }
      li.appendChild(a);
      resultados.appendChild(li);
    });
    if (!opciones.length) resultados.appendChild(crear("li", "vacio", "Sin resultados. Escribe al menos 3 letras para preguntarle al tutor."));
    var marcado = resultados.querySelector("li.elegido");
    if (marcado) marcado.scrollIntoView({ block: "nearest" });
  }
  function abrirBuscador() {
    if (!buscador) return;
    focoPrevio = document.activeElement;
    buscador.hidden = false;
    entrada.value = "";
    elegido = 0;
    pintarResultados();
    entrada.focus();
  }
  function cerrarBuscador() {
    if (!buscador || buscador.hidden) return;
    buscador.hidden = true;
    if (focoPrevio && focoPrevio.focus) focoPrevio.focus();
  }
  function seguir(a) {
    if (!a) return;
    if (a.dataset.preguntar) {
      var texto = a.dataset.preguntar;
      cerrarBuscador();
      document.getElementById("chat").scrollIntoView({ behavior: "smooth", block: "start" });
      enviarPregunta(texto);
    } else {
      window.location.href = a.href;
    }
  }
  if (buscador) {
    document.querySelector(".buscar-abrir").addEventListener("click", abrirBuscador);
    buscador.addEventListener("click", function (ev) {
      if (ev.target === buscador) { cerrarBuscador(); return; }
      var a = ev.target.closest("a");
      if (a) { ev.preventDefault(); seguir(a); }
    });
    entrada.addEventListener("input", function () { elegido = 0; pintarResultados(); });
    buscador.addEventListener("keydown", function (ev) {
      var items = resultados.querySelectorAll("li a");
      if (ev.key === "ArrowDown") { elegido = Math.min(elegido + 1, items.length - 1); pintarResultados(); ev.preventDefault(); }
      else if (ev.key === "ArrowUp") { elegido = Math.max(elegido - 1, 0); pintarResultados(); ev.preventDefault(); }
      else if (ev.key === "Enter") { ev.preventDefault(); seguir(items[elegido]); }
      else if (ev.key === "Tab") {
        // El foco no sale del diálogo mientras está abierto.
        var enfocables = [entrada].concat(Array.prototype.slice.call(items));
        var i = enfocables.indexOf(document.activeElement);
        var siguiente = ev.shiftKey ? i - 1 : i + 1;
        if (siguiente < 0) siguiente = enfocables.length - 1;
        if (siguiente >= enfocables.length) siguiente = 0;
        enfocables[siguiente].focus();
        ev.preventDefault();
      }
    });
  }
  document.addEventListener("keydown", function (ev) {
    var escribiendo = /^(INPUT|TEXTAREA)$/.test(ev.target.tagName || "");
    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") { ev.preventDefault(); abrirBuscador(); }
    else if (ev.key === "/" && !escribiendo && buscador && buscador.hidden) { ev.preventDefault(); abrirBuscador(); }
    else if (ev.key === "Escape") { cerrarBuscador(); cerrarCajon(); }
  });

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
    var li = crear("li", "mensaje " + m.clase, m.texto);
    if (m.fuentes) pintarFuentes(li, m.fuentes);
    if (m.traza) li.appendChild(crear("span", "traza", m.traza));
    mensajes.appendChild(li);
    if (borrar) borrar.hidden = false;
    alFinal();
    return li;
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

  function mensajeDeError(estado, datos) {
    if (estado === 422) return "La pregunta debe tener entre 3 y 500 caracteres.";
    if (datos && datos.mensaje) return datos.mensaje;
    return "No se pudo obtener respuesta (" + estado + "). Intenta de nuevo.";
  }
  function enviarPregunta(texto) {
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
            traza: res.traza ? "traza " + res.traza.slice(0, 8) + " · " + ms + " ms" : ""
          });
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

  /* ---------- Tamaño del chat: normal, ancho, pantalla completa o minimizado ---------- */
  var CLAVE_MODO = "lucerna-chat-modo";
  var raiz = document.documentElement;
  var botonesModo = document.querySelectorAll("[data-modo-chat]");
  function modoActual() { return raiz.dataset.chat || "normal"; }
  function aplicarModo(modo) {
    if (modo !== "normal") raiz.dataset.chat = modo; else delete raiz.dataset.chat;
    guardar(CLAVE_MODO, modo);
    botonesModo.forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.modoChat === modo)); });
  }
  botonesModo.forEach(function (b) {
    b.addEventListener("click", function () {
      var pedido = b.dataset.modoChat;
      aplicarModo(modoActual() === pedido ? "normal" : pedido);  // pulsar de nuevo vuelve al tamaño normal
    });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && modoActual() === "completo") aplicarModo("normal");
  });
  aplicarModo(modoActual());  // alinea los botones con el modo recordado

  /* ---------- Botón flotante: solo mientras el chat no está a la vista ---------- */
  var irAlChat = document.querySelector(".ir-al-chat");
  var chat = document.getElementById("chat");
  if (irAlChat && chat && "IntersectionObserver" in window) {
    new IntersectionObserver(function (entradas) {
      irAlChat.classList.toggle("oculto", entradas[0].isIntersecting);
    }).observe(chat);
    irAlChat.addEventListener("click", function (e) {
      if (modoActual() === "oculto") { e.preventDefault(); aplicarModo("normal"); }  // restaura el chat minimizado
      setTimeout(function () { pregunta.focus({ preventScroll: true }); }, 300);
    });
  }
})();
