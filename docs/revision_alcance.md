# Revisión del alcance

Revisor: revisión independiente sin contexto previo del proyecto
Fecha: 2026-12-02

- Hallazgo 1 (criterio 5): Todo el riesgo no funcional se comprueba en H5; nada de H1–H4 mide latencia real ni inyección.
  Decisión: aplazado. Se reevalúa si H1/H2 muestran latencias fuera de lo medido en el M2; RNF-01/02/04 descansan en componentes ya medidos (latencia 4.8–27 s, filtro B31, logging B31), no en H5.
- Hallazgo 2 (criterio 5): H3 dice "un contenedor" pero la arquitectura fija compose de dos servicios; H4 después de H3 impide verificar CA-08 ahí; la ingesta no tiene hito.
  Decisión: aceptado. Cambio: H3 ahora es la página (RF-05), H4 la composición de dos servicios (RNF-03/CA-08), y H2 incluye ejecutar src/indexar_corpus.py.
- Hallazgo 3 (criterio 4): CA-07 omite "documentos" del RNF-02, RF-05 pierde "móvil" en CA-04/CA-05, y CA-09 no tiene oráculo.
  Decisión: aceptado. Cambio: CA-07 exige pregunta ni documento, CA-05 exige legibilidad a 360 px sin desplazamiento horizontal, CA-09 fija ejemplo con respuesta esperada.

Acierto: triaje de alcance (cada RF en un cajón, sistemas reales fuera con motivo) y aritmética verificada sin huérfanos.
