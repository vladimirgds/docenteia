// T15 — IMPORTACIÓN DE ALUMNOS DESDE EXCEL (.xlsx) — IC §D, Hito 2.
//
//   node --experimental-strip-types --no-warnings qa/t15-importar-xlsx.mjs
//
// Sin base de datos ni servidor. Construye libros de Excel en memoria con
// exceljs (datos SINTÉTICOS) y comprueba que `leerXlsxAlumnos` produce lo
// mismo que el CSV, con los números de fila de Excel, y que rechaza lo que no
// es un .xlsx. La ruta con base de datos (tope, transacción) se prueba en
// qa/t11-capacidad.mjs, sección «XLSX».

import ExcelJS from "exceljs";

import { importarGestorSchema, leerCsvAlumnos, MAX_FILAS_IMPORTACION } from "../lib/gestor/esquemas.ts";
import { ArchivoExcelNoValido, leerXlsxAlumnos } from "../lib/gestor/xlsx.ts";

let ok = 0;
const fallos = [];
function check(nombre, condicion, detalle = "") {
  if (condicion) {
    ok++;
    console.log(`  ✓ ${nombre}`);
  } else {
    fallos.push(nombre);
    console.log(`  ✗ ${nombre}${detalle ? ` — ${detalle}` : ""}`);
  }
}

/** filas: arrays de valores (exceljs: texto, número, {text, hyperlink}, {formula, result}, {richText}); `null` = fila vacía. */
async function libro(filas, { otraHoja = null } = {}) {
  const wb = new ExcelJS.Workbook();
  const hoja = wb.addWorksheet("Alumnos");
  filas.forEach((f, i) => {
    if (f) hoja.getRow(i + 1).values = f;
  });
  if (otraHoja) wb.addWorksheet("Otra").addRows(otraHoja);
  return Buffer.from(await wb.xlsx.writeBuffer()).toString("base64");
}

async function falla(base64) {
  try {
    await leerXlsxAlumnos(base64);
    return null;
  } catch (e) {
    return e instanceof ArchivoExcelNoValido ? e.message : `otro error: ${e?.constructor?.name}`;
  }
}

console.log("\n · A. Lectura: mismas reglas que el CSV");
{
  const r = await leerXlsxAlumnos(
    await libro([
      ["Correo electrónico", "Nombre completo", "Aula", "Contraseña"],
      ["ana@colegio.pe", "Ana Pérez", "3B", null],
      null, // fila vacía en medio
      [{ text: "luis@colegio.pe", hyperlink: "mailto:luis@colegio.pe" }, "Luis Rojas", null, 12345678],
      ["MARTA@COLEGIO.PE", { formula: '"Marta"&" Díaz"', result: "Marta Díaz" }, "CODIGO-9", "Clave-2026"],
      ["correo-malo", "Sin Correo", null, null],
      ["ana@colegio.pe", "Ana Repetida", null, null],
      ["rosa@colegio.pe", { richText: [{ text: "Rosa " }, { text: "Quispe", font: { bold: true } }] }, null, "corta"],
    ]),
  );
  check("3 filas válidas", r.filas.length === 3, JSON.stringify(r.filas));
  check("cabecera reordenada y en español", r.filas[0]?.nombre === "Ana Pérez" && r.filas[0]?.email === "ana@colegio.pe" && r.filas[0]?.aula === "3B" && r.filas[0]?.password === null);
  check("número de fila de Excel (con fila vacía en medio)", JSON.stringify(r.filas.map((f) => f.linea)) === "[2,4,5]", JSON.stringify(r.filas.map((f) => f.linea)));
  check("correo con hipervínculo → su texto", r.filas[1]?.email === "luis@colegio.pe");
  check("contraseña numérica → texto", r.filas[1]?.password === "12345678");
  check("fórmula → su resultado; correo en minúsculas", r.filas[2]?.nombre === "Marta Díaz" && r.filas[2]?.email === "marta@colegio.pe");
  const porLinea = Object.fromEntries(r.errores.map((e) => [e.linea, e.error]));
  check("correo no válido → error en su fila (6)", /Correo no válido/.test(porLinea[6] ?? ""), JSON.stringify(r.errores));
  check("correo repetido → error en su fila (7)", /se repite/.test(porLinea[7] ?? ""));
  check("contraseña corta → error en su fila (8); texto enriquecido leído", /al menos 8/.test(porLinea[8] ?? ""));
}
{
  const r = await leerXlsxAlumnos(await libro([["Ana Pérez", "ana@x.pe"], ["Luis Rojas", "luis@x.pe", "Clave-2026", "3B"]]));
  check("sin cabecera → orden nombre, correo, contraseña, aula", r.filas.length === 2 && r.filas[1].password === "Clave-2026" && r.filas[1].aula === "3B" && r.filas[0].linea === 1);
}
{
  const r = await leerXlsxAlumnos(await libro([["nombre", "correo"], ["Ana", "ana@x.pe"]], { otraHoja: [["Intruso", "intruso@x.pe"]] }));
  check("sólo la primera hoja", r.filas.length === 1 && r.filas[0].email === "ana@x.pe");
}
{
  const filas = [["nombre", "correo", "contraseña", "aula"], ["Ana Pérez", "ana@x.pe", null, "3B"], ["Luis Rojas", "LUIS@X.PE", "Clave-2026", null], ["Mal", "malo", null, null]];
  const x = await leerXlsxAlumnos(await libro(filas));
  const c = leerCsvAlumnos(filas.map((f) => f.map((v) => v ?? "").join(";")).join("\n"));
  check("mismo resultado que el CSV equivalente", JSON.stringify(x) === JSON.stringify(c), `${JSON.stringify(x)} vs ${JSON.stringify(c)}`);
}
{
  const r = await leerXlsxAlumnos(await libro([["nombre", "correo"]]));
  check("sólo cabecera → sin filas ni errores (la ruta responde «sin filas»)", r.filas.length === 0 && r.errores.length === 0);
}

console.log("\n · B. Archivos que no son un .xlsx válido");
check("CSV renombrado → «no es un Excel»", /no es un Excel/.test((await falla(Buffer.from("nombre;correo\nAna;ana@x.pe").toString("base64"))) ?? ""));
check(
  "Excel antiguo (.xls) → pide guardarlo como .xlsx",
  /antiguo \(\.xls\)/.test((await falla(Buffer.from([0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1, 0, 0, 0]).toString("base64"))) ?? ""),
);
check("ZIP truncado → «No se pudo leer»", /No se pudo leer/.test((await falla(Buffer.from([0x50, 0x4b, 0x03, 0x04, 1, 2, 3, 4, 5]).toString("base64"))) ?? ""));
const grande = Buffer.alloc(1024 * 1024 + 1);
grande.set([0x50, 0x4b, 0x03, 0x04]);
check("más de 1 MB → rechazado antes de abrirlo", /demasiado grande/.test((await falla(grande.toString("base64"))) ?? ""));
{
  const muchas = [["nombre", "correo"], ...Array.from({ length: MAX_FILAS_IMPORTACION * 2 + 60 }, (_, i) => [`Alumno ${i}`, `a${i}@x.pe`])];
  check("hoja con demasiadas filas → rechazada", /demasiadas filas/.test((await falla(await libro(muchas))) ?? ""));
}

console.log("\n · C. Esquema de la petición");
const b64 = await libro([["nombre", "correo"], ["Ana", "ana@x.pe"]]);
check("sólo csv → válido", importarGestorSchema.safeParse({ csv: "a,b" }).success);
check("sólo xlsx → válido", importarGestorSchema.safeParse({ xlsx: b64 }).success);
check("csv y xlsx a la vez → rechazado", !importarGestorSchema.safeParse({ csv: "a,b", xlsx: b64 }).success);
check("ninguno → rechazado", !importarGestorSchema.safeParse({ aulaId: "x" }).success);
check("xlsx con caracteres fuera de base64 → rechazado", !importarGestorSchema.safeParse({ xlsx: "no es base64!" }).success);
check("xlsx mayor que 1 MB codificado → rechazado", !importarGestorSchema.safeParse({ xlsx: "A".repeat(1_400_000) }).success);

console.log(`\nT15 · importar XLSX: ${ok} correctas, ${fallos.length} fallidas`);
process.exit(fallos.length ? 1 : 0);
