// T15 — IMPORTAR ALUMNOS DESDE EXCEL EN EL NAVEGADOR (panel del gestor).
//
//   DATABASE_URL=<base DESECHABLE del servidor> BASE_URL=http://localhost:3000 \
//     node --experimental-strip-types --no-warnings qa/t15-importar-xlsx-navegador.mjs
//
// Chrome real (playwright-core): el gestor elige un .xlsx con el selector de
// archivos, el panel lo envía en base64 y el servidor lo importa. Se comprueba
// la pantalla y la base. Crea un gestor, un aula y alumnos con un sufijo propio
// y los borra al terminar. Datos SINTÉTICOS.

import { existsSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import path from "node:path";

import { PrismaClient } from "@prisma/client";
import ExcelJS from "exceljs";

import { BASE_URL as BASE, exigirServidor } from "./base-url.mjs";
import { iniciarSesion } from "./sesion.mjs";

const require = createRequire(import.meta.url);
const CHROME =
  process.env.CHROME ||
  [
    path.join(process.env.LOCALAPPDATA ?? "", "ms-playwright/chromium-1255/chrome-win64/chrome.exe"),
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
  ].find((ruta) => existsSync(ruta));

let ok = 0;
const fallos = [];
function check(nombre, condicion, detalle = "") {
  if (condicion) {
    ok++;
    console.log(`  ✓ ${nombre}`);
  } else {
    fallos.push(`${nombre}${detalle ? ` — ${detalle}` : ""}`);
    console.log(`  ✗ ${nombre}${detalle ? ` — ${detalle}` : ""}`);
  }
}

const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
if (!CHROME) {
  console.error("\n  ✗ No se ha encontrado Chrome ni Edge: esto NO se ha probado en un navegador.\n");
  process.exit(1);
}
await exigirServidor();

const prisma = new PrismaClient();
const sufijo = Date.now().toString(36);
const correo = (k) => `qa.t15.${k}.${sufijo}@colegio.pe`;
const creados = { usuarios: [], aulas: [] };
const temporal = mkdtempSync(path.join(tmpdir(), "t15-xlsx-"));
const navegador = await chromium.launch({ executablePath: CHROME, headless: true });

/** `isVisible()` no espera: esto sí (hasta `ms`). */
const visible = (loc, ms = 10_000) => loc.waitFor({ state: "visible", timeout: ms }).then(() => true).catch(() => false);

const json = async (sesion, ruta, metodo = "GET", cuerpo) => {
  const r = await fetch(`${BASE}${ruta}`, {
    method: metodo,
    headers: { cookie: sesion, ...(cuerpo ? { "Content-Type": "application/json" } : {}) },
    body: cuerpo ? JSON.stringify(cuerpo) : undefined,
  });
  return { status: r.status, cuerpo: await r.json().catch(() => ({})) };
};

try {
  const admin = await iniciarSesion(BASE, process.env.SEED_ADMIN_EMAIL || "admin@mentoriamath.local", process.env.SEED_ADMIN_PASSWORD || "Admin-2026");
  const director = await prisma.usuario.findUnique({ where: { email: process.env.SEED_DIRECTOR_EMAIL || "director@mentoriamath.local" }, select: { institucionId: true } });
  check("sesión del administrador y colegio de la semilla", Boolean(admin && director?.institucionId));

  // Gestor del colegio de la semilla y un aula de 2.º de Secundaria.
  let x = await json(admin, "/api/admin/usuarios", "POST", { nombre: "QA T15 Gestor", email: correo("gestor"), password: "Gestor-T15-2026", rol: "GESTOR" });
  const gestorId = x.cuerpo.usuario?.id;
  if (gestorId) creados.usuarios.push(gestorId);
  await json(admin, `/api/admin/usuarios/${gestorId}`, "PATCH", { institucionId: director.institucionId });
  const gestor = await iniciarSesion(BASE, correo("gestor"), "Gestor-T15-2026");
  x = await json(gestor, "/api/gestor/aulas", "POST", { nombre: `QA T15 Aula ${sufijo}`, etapa: "SECUNDARIA", grado: 2, seccion: "X" });
  const aula = x.cuerpo.aula;
  if (aula?.id) creados.aulas.push(aula.id);
  check("gestor y aula de prueba creados", Boolean(gestor && aula?.id), `HTTP ${x.status}`);

  // El libro: cabecera, 2 alumnos válidos (uno con hipervínculo) y una fila con error.
  const wb = new ExcelJS.Workbook();
  wb.addWorksheet("Alumnos").addRows([
    ["Nombre", "Correo", "Contraseña"],
    ["Excel Navegador Uno", correo("uno"), ""],
    ["Excel Navegador Dos", { text: correo("dos"), hyperlink: `mailto:${correo("dos")}` }, "Clave-T15-2026"],
    ["Fila Mala", "no-es-correo", ""],
  ]);
  const rutaXlsx = path.join(temporal, "alumnos.xlsx");
  writeFileSync(rutaXlsx, Buffer.from(await wb.xlsx.writeBuffer()));
  const rutaXls = path.join(temporal, "antiguo.xls");
  writeFileSync(rutaXls, Buffer.from([0xd0, 0xcf, 0x11, 0xe0, 1, 2, 3]));

  const contexto = await navegador.newContext({ viewport: { width: 1280, height: 900 } });
  await contexto.addCookies(
    gestor.split(";").map((par) => {
      const [nombre, ...resto] = par.trim().split("=");
      return { name: nombre, value: resto.join("="), url: BASE };
    }),
  );
  const pagina = await contexto.newPage();
  const erroresConsola = [];
  pagina.on("pageerror", (e) => erroresConsola.push(String(e)));
  await pagina.goto(`${BASE}/gestor`, { waitUntil: "networkidle" });
  await pagina.getByRole("tab", { name: /Alumnos/ }).click();
  const titulo = pagina.getByText("Importar alumnos (Excel o CSV)");
  check("la tarjeta se llama «Importar alumnos (Excel o CSV)»", await visible(titulo));
  check(
    "el selector acepta .xlsx y .csv",
    /\.xlsx/.test((await pagina.locator("#importar-archivo").getAttribute("accept")) ?? "") && /\.csv/.test((await pagina.locator("#importar-archivo").getAttribute("accept")) ?? ""),
  );

  await pagina.locator("#importar-archivo").setInputFiles(rutaXls);
  check("un .xls antiguo → aviso para guardarlo como .xlsx", await visible(pagina.getByText(/Excel antiguo \(\.xls\)/)));

  await pagina.selectOption("#importar-aula", aula.id);
  await pagina.locator("#importar-archivo").setInputFiles(rutaXlsx);
  check("el .xlsx elegido se muestra como «Excel»", await visible(pagina.getByText("Archivo: alumnos.xlsx · Excel")));
  await pagina.getByTestId("importar-alumnos").click();
  const fin = pagina.getByText(/Importación terminada: 2 cuenta\(s\) nueva\(s\)/);
  check("importa: «2 cuentas nuevas» y 1 fila con error", await visible(fin, 60_000) && /1 fila\(s\) con error/.test((await fin.textContent()) ?? ""));
  check("ofrece descargar las credenciales de las cuentas nuevas", await visible(pagina.getByText("Descargar credenciales de las cuentas nuevas (2)")));
  check("la consola no soltó errores", erroresConsola.length === 0, erroresConsola.join(" | "));

  const alumnos = await prisma.usuario.findMany({
    where: { email: { in: [correo("uno"), correo("dos")] } },
    select: { id: true, rol: true, perfilEstudiante: { select: { etapa: true, curso: true } }, matriculas: { select: { aulaId: true } } },
  });
  creados.usuarios.push(...alumnos.map((a) => a.id));
  check(
    "en la base: 2 ESTUDIANTES de 2.º de Secundaria matriculados en el aula elegida",
    alumnos.length === 2 && alumnos.every((a) => a.rol === "ESTUDIANTE" && a.perfilEstudiante?.etapa === "SECUNDARIA" && a.perfilEstudiante?.curso === 2 && a.matriculas.some((m) => m.aulaId === aula.id)),
    JSON.stringify(alumnos),
  );
  await contexto.close();
} finally {
  await navegador.close();
  await prisma.matricula.deleteMany({ where: { aulaId: { in: creados.aulas } } });
  await prisma.aula.deleteMany({ where: { id: { in: creados.aulas } } });
  await prisma.usuario.deleteMany({ where: { id: { in: creados.usuarios } } });
  await prisma.$disconnect();
  rmSync(temporal, { recursive: true, force: true });
}

console.log(`\nT15 · importar XLSX en el navegador: ${ok} correctas, ${fallos.length} fallidas`);
process.exit(fallos.length ? 1 : 0);
