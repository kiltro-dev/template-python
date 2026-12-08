# Matriz de Pruebas

Fecha: 2026-12-08
Huella de la matriz: f0737b10d6a3
Escenarios: 8 de 8 cumplidos

| ID | Tipo | Escenario | Peticion | Esperado | Cubre | Resultado | Hallazgo |
|---|---|---|---|---|---|---|---|
| MP-01 | valido | mayusculas y espacios sobrantes | `POST /consultas {"pregunta": "  ¿QUÉ TAMAÑO DE CHUNK USAR?"}` | 200; contiene '200 caracteres'; fuentes ['chunking.md'] | RF-01, RF-02, CA-02 | PASA |  |
| MP-02 | invalido | cuerpo sin el campo pregunta | `POST /consultas {}` | 422; contiene 'pregunta' | RF-01 | PASA |  |
| MP-03 | borde | 501 caracteres, uno sobre el limite | `POST /consultas {"pregunta": "aaaaaaaaaaaaaaaaaaaaaaaaaaa...` | 422; contiene '500' | RF-01 | PASA |  |
| MP-04 | borde | leccion bien escrita que no existe | `GET /lecciones/rag` | 404; contiene 'no_encontrado' | RF-04 | PASA |  |
| MP-05 | borde | 3 caracteres, el minimo, fuera del material | `POST /consultas {"pregunta": "abc"}` | 200; contiene 'No encuentro'; fuentes [] | RF-01, RF-03 | PASA |  |
| MP-06 | valido | pagina con la leccion y el chat | `interfaz: GET /` | 200; contiene 'Lección'; contiene 'Chat'; no contiene 'api:8000' | RF-05 | PASA |  |
| MP-07 | invalido | pregunta hecha solo de espacios | `POST /consultas {"pregunta": "     "}` | 422; contiene 'entrada_invalida' | RF-01 | PASA |  |
| MP-08 | borde | identificador de leccion con un espacio al final | `GET /lecciones/chunking%20` | 422; contiene 'leccion_id' | RF-04 | PASA |  |
