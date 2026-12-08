# Matriz de Pruebas

Fecha: 2026-12-08
Huella de la matriz: 5f886451b380
Escenarios: 8 de 9 cumplidos

| ID | Tipo | Escenario | Peticion | Esperado | Cubre | Resultado | Hallazgo |
|---|---|---|---|---|---|---|---|
| MP-01 | valido | tamano de chunk | `POST /consultas {"pregunta": "¿Qué tamaño de chunk usar?"}` | 200; contiene '200 caracteres'; fuentes ['chunking.md'] | RF-01, RF-02, CA-01, CA-02 | PASA |  |
| MP-02 | valido | leccion que existe | `GET /lecciones/chunking` | 200; contiene 'titulo'; contiene 'contenido_md' | RF-04, CA-10 | PASA |  |
| MP-03 | valido | pregunta legitima que el material no cubre | `POST /consultas {"pregunta": "¿Cuándo es el examen final?"}` | 200; contiene 'No encuentro'; fuentes [] | RF-03, CA-03 | PASA |  |
| MP-04 | invalido | pregunta vacia | `POST /consultas {"pregunta": ""}` | 422; contiene 'entrada_invalida' | RF-01 | PASA |  |
| MP-05 | invalido | identificador de leccion mal formado | `GET /lecciones/chunking.md` | 422; contiene 'leccion_id' | RF-04 | PASA |  |
| MP-06 | borde | pregunta de exactamente 500 caracteres | `POST /consultas {"pregunta": "aaaaaaaaaaaaaaaaaaaaaaaaaaa...` | 200; contiene 'No encuentro' | RF-01 | PASA |  |
| MP-07 | borde | chunk con las tildes escritas como signo suelto | `POST /consultas {"pregunta": "¿Qué tamaño de chunk usar?"}` | 200; contiene '200 caracteres'; fuentes ['chunking.md'] | RF-02, CA-02 | PASA |  |
| MP-08 | borde | la palabra fragmento con otro sentido | `POST /consultas {"pregunta": "¿Cómo desfragmento el disco?"}` | 200; contiene 'No encuentro'; fuentes [] | RF-03, CA-03 | FALLA | limitacion: declarada: la recuperacion por palabras no distingue el sentido de fragmento |
| MP-09 | borde | identificador de leccion en mayusculas | `GET /lecciones/CHUNKING` | 422; contiene 'leccion_id' | RF-04 | PASA |  |
