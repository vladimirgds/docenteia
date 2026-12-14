# T15 — Importar alumnos desde Excel (.xlsx)

Requisito: IC §D, Hito 2: «Carga masiva de estudiantes vía Excel/CSV
(asignando Grado y Aula, validando no exceder `max_alumnos` y generando
credenciales automáticas)». Antes sólo se aceptaba CSV (T11).

## Qué cambia

- **Panel del gestor** (`components/gestor/panel-gestor.tsx`): la tarjeta se
  llama «Importar alumnos (Excel o CSV)» y el selector acepta `.xlsx` y `.csv`.
  Un `.xlsx` se envía en base64 (máx. 1 MB). Un `.xls` antiguo recibe un aviso
  para guardarlo como `.xlsx` o CSV.
- **Ruta** `POST /api/gestor/importar`: acepta `{ csv }` **o** `{ xlsx }`, nunca
  los dos. Todo lo demás es igual que con el CSV: aulas, tope `max_alumnos`
  con el colegio bloqueado, una sola transacción, contraseñas generadas que se
  devuelven una vez y auditoría.
- **Lectura** (`lib/gestor/xlsx.ts`): sólo la primera hoja. Cada celda se lee
  como texto visible, así que los correos con hipervínculo, los números y los
  resultados de fórmulas llegan como se ven. Las filas se convierten en la
  misma tabla que produce el CSV y pasan por `leerTablaAlumnos`
  (`lib/gestor/esquemas.ts`): misma cabecera opcional, mismas columnas y mismas
  reglas por fila. Los errores citan el **número de fila de Excel**.
- **Grado:** el del aula, igual que con el CSV. El perfil del alumno nuevo
  toma la etapa y el grado del aula donde se matricula.

## Límites y rechazos

| Caso | Respuesta |
|---|---|
| Más de 1 MB | 400, «demasiado grande» (también en el esquema) |
| No es ZIP/XLSX (p. ej. un CSV renombrado) | 400, «no es un Excel (.xlsx)» |
| `.xls` antiguo (OLE) | 400, pide guardarlo como `.xlsx` o CSV |
| ZIP dañado | 400, «No se pudo leer el archivo Excel» |
| Más de 450 filas en la hoja | 400, antes de leer las filas |
| Más de 200 alumnos válidos | 400 (regla existente) |
| CSV y Excel a la vez, o ninguno | 400 |

## Pruebas

- `npm run qa:t15-importar-xlsx` (24 comprobaciones, sin base): lectura,
  paridad con el CSV, números de fila, hipervínculos, fórmulas, rechazos y
  esquema.
- `qa/t11-capacidad.mjs`, sección «E2. Importación XLSX», sobre los manejadores
  reales con PGlite y PostgreSQL desechable: lote que cabe, grado del aula,
  lote que no cabe (409 sin escrituras), `.xls` (400) y CSV+Excel (400).
- `npm run qa:t15-importar-xlsx-navegador` (10 comprobaciones, Chrome real con
  base desechable): el gestor elige el `.xlsx`, lo importa, y la base queda con
  los alumnos en el aula y el grado correctos.
