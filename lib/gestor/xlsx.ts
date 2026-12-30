import ExcelJS from "exceljs";

import { leerTablaAlumnos, MAX_BYTES_XLSX, MAX_FILAS_IMPORTACION, type ErrorImportacion, type FilaImportacion, type FilaTabla } from "./esquemas.ts";

/**
 * Importación de alumnos desde Excel (.xlsx) — IC §D, Hito 2: «Carga masiva de
 * estudiantes vía Excel/CSV».
 *
 * El libro se convierte en la MISMA tabla de celdas que produce el CSV y pasa
 * por `leerTablaAlumnos`: mismas columnas (cabecera opcional), mismas reglas
 * por fila. Todo lo demás (aulas, tope `max_alumnos`, transacción) lo hace la
 * ruta igual que con un CSV.
 *
 * Sólo la PRIMERA hoja. El número de cada fila es el de Excel, para que el
 * gestor encuentre la fila con error. Se lee el texto que muestra cada celda
 * (`cell.text`): correos con hipervínculo, números y resultados de fórmulas
 * llegan como se ven.
 */

export class ArchivoExcelNoValido extends Error {}

/** Margen sobre el máximo de alumnos para cabecera, filas vacías o con error. */
const MAX_FILAS_HOJA = MAX_FILAS_IMPORTACION * 2 + 50;
const MAX_COLUMNAS = 20;

const ZIP = [0x50, 0x4b, 0x03, 0x04]; // .xlsx es un ZIP
const OLE = [0xd0, 0xcf, 0x11, 0xe0]; // .xls antiguo (Excel 97–2003)

const empiezaCon = (b: Buffer, firma: number[]) => firma.every((x, i) => b[i] === x);

export async function leerXlsxAlumnos(base64: string): Promise<{ filas: FilaImportacion[]; errores: ErrorImportacion[] }> {
  const bytes = Buffer.from(base64, "base64");
  if (bytes.length === 0) throw new ArchivoExcelNoValido("El archivo está vacío.");
  if (bytes.length > MAX_BYTES_XLSX) throw new ArchivoExcelNoValido("El archivo es demasiado grande (máximo 1 MB).");
  if (empiezaCon(bytes, OLE)) {
    throw new ArchivoExcelNoValido("Es un Excel antiguo (.xls). Ábrelo y guárdalo como «Libro de Excel (.xlsx)» o como CSV.");
  }
  if (!empiezaCon(bytes, ZIP)) throw new ArchivoExcelNoValido("El archivo no es un Excel (.xlsx).");

  const libro = new ExcelJS.Workbook();
  try {
    // exceljs tipa el parámetro con su propio Buffer: se pasa el ArrayBuffer exacto.
    await libro.xlsx.load(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer);
  } catch {
    throw new ArchivoExcelNoValido("No se pudo leer el archivo Excel. Comprueba que sea un .xlsx válido.");
  }
  const hoja = libro.worksheets[0];
  if (!hoja) throw new ArchivoExcelNoValido("El libro de Excel no tiene hojas.");
  if (hoja.actualRowCount > MAX_FILAS_HOJA) {
    throw new ArchivoExcelNoValido(`La hoja tiene demasiadas filas; como máximo ${MAX_FILAS_IMPORTACION} alumnos por archivo.`);
  }

  const tabla: FilaTabla[] = [];
  hoja.eachRow({ includeEmpty: false }, (fila, numero) => {
    const celdas: string[] = [];
    const ultima = Math.min(fila.cellCount, MAX_COLUMNAS);
    for (let c = 1; c <= ultima; c++) celdas.push(textoCelda(fila.getCell(c)));
    tabla.push({ linea: numero, celdas });
  });
  return leerTablaAlumnos(tabla);
}

function textoCelda(celda: ExcelJS.Cell): string {
  try {
    return (celda.text ?? "").trim(); // igual que el CSV: sólo se recortan los extremos
  } catch {
    return "";
  }
}
