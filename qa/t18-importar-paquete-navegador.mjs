// T18 — «IMPORTAR PAQUETE JSON» EN EL NAVEGADOR (panel de administración).
//
//   DATABASE_URL=<base DESECHABLE local, ya migrada> BASE_URL=http://localhost:3000 \
//   ADMIN_EMAIL=… ADMIN_PASSWORD=… \
//     node --experimental-strip-types --no-warnings qa/t18-importar-paquete-navegador.mjs
//
// El servidor debe tener la importación activada (variable de entorno del
// servidor) y un validador: en local, `INGESTA_CATALOGO_CNEB=ingesta/demo-catalogo-sintetico.json`
// con el .venv del proyecto. Datos 100 % SINTÉTICOS: los dos capítulos de
// demostración de lib/revision/demostracion.ts. Antes de empezar borra lo que
// una ejecución anterior importó con esos códigos, así que SÓLO acepta una
// base en localhost.

import { existsSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import path from "node:path";
import { createHash } from "node:crypto";

import { PrismaClient } from "@prisma/client";

import { BASE_URL as BASE, exigirServidor } from "./base-url.mjs";
import { iniciarSesion } from "./sesion.mjs";
import { PAQUETES_DEMOSTRACION } from "../lib/revision/demostracion.ts";

const require = createRequire(import.meta.url);
const CHROME =
  process.env.CHROME ||
  [
    path.join(process.env.LOCALAPPDATA ?? "", "ms-playwright/chromium-1255/chrome-win64/chrome.exe"),
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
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

const url = process.env.DIRECT_URL || process.env.DATABASE_URL || "";
if (!["127.0.0.1", "localhost"].includes(new URL(url || "postgresql://x@invalido/x").hostname)) {
  console.log("✗ Esta prueba borra datos de demostración: sólo se ejecuta contra una base en localhost.");
  process.exit(1);
}
await exigirServidor();
if (!CHROME) {
  console.log("T18 · navegador: OMITIDA — no hay Chrome/Chromium.");
  process.exit(0);
}
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
const prisma = new PrismaClient();

const [demo, conErrores] = ["demo-ecuaciones", "demo-con-errores"].map((id) => PAQUETES_DEMOSTRACION.find((p) => p.id === id).paquete);
// El capítulo completo: 4 ejercicios, uno con fracción en LaTeX y uno plantilla.
// Hasta T19 el de LaTeX se rechazaba (T18 §4); ahora el motor lo lee traducido
// y lo verifica.
const bueno = demo;
const LATEX = String.raw`\frac{x}{3} = 5`;
const CODIGOS = [bueno, conErrores].map((p) => p.metadata_catalogo.codigo_paquete);

async function limpiarDemostracion() {
  const paquetes = await prisma.paqueteCurricular.findMany({ where: { codigoPaquete: { in: CODIGOS } }, select: { id: true } });
  const ids = paquetes.map((p) => p.id);
  if (ids.length === 0) return;
  await prisma.$transaction([
    prisma.paqueteEjercicio.deleteMany({ where: { paqueteId: { in: ids } } }),
    prisma.ejercicio.deleteMany({ where: { paqueteId: { in: ids } } }),
    prisma.procedimiento.deleteMany({ where: { paqueteId: { in: ids } } }),
    prisma.nodoConocimiento.deleteMany({ where: { paqueteId: { in: ids } } }),
    prisma.paqueteCurricular.deleteMany({ where: { id: { in: ids } } }),
  ]);
}

const temporal = mkdtempSync(path.join(tmpdir(), "t18-navegador-"));
const navegador = await chromium.launch({ executablePath: CHROME, headless: true });
try {
  await limpiarDemostracion();
  const archivo = (nombre, paquete) => {
    const ruta = path.join(temporal, nombre);
    writeFileSync(ruta, JSON.stringify(paquete, null, 2));
    return ruta;
  };
  const rutaBueno = archivo("capitulo-ecuaciones.json", bueno);
  const rutaErrores = archivo("capitulo-con-errores.json", conErrores);
  const shaBueno = createHash("sha256").update(JSON.stringify(bueno, null, 2)).digest("hex");

  const admin = await iniciarSesion(BASE, process.env.ADMIN_EMAIL || "admin@mentoriamath.local", process.env.ADMIN_PASSWORD || "Admin-2026");
  check("sesión de SUPERADMIN", Boolean(admin));
  const contexto = await navegador.newContext({ viewport: { width: 1280, height: 1000 } });
  await contexto.addCookies(admin.split(";").map((par) => {
    const [nombre, ...resto] = par.trim().split("=");
    return { name: nombre, value: resto.join("="), url: BASE };
  }));
  const pagina = await contexto.newPage();
  const erroresConsola = [];
  pagina.on("pageerror", (e) => erroresConsola.push(String(e)));
  pagina.on("dialog", (d) => d.accept());

  await pagina.goto(`${BASE}/admin`, { waitUntil: "networkidle" });
  await pagina.getByRole("link", { name: "Importar paquete", exact: true }).click();
  await pagina.waitForURL(/\/admin\/importar$/);
  check("el menú de administración («Importar paquete») lleva a «Importar Paquete JSON»", (await pagina.locator("h1").innerText()).includes("Importar Paquete JSON"));
  check("el botón de importar empieza deshabilitado", await pagina.getByTestId("importar-paquete").isDisabled());

  // 1. Paquete con errores: se rechaza en la vista previa y no se puede importar.
  await pagina.getByTestId("archivo-paquete").setInputFiles(rutaErrores);
  await pagina.getByTestId("previsualizar-paquete").click();
  await pagina.getByTestId("resultado-previsualizacion").waitFor({ timeout: 180_000 });
  const estadoErr = await pagina.getByTestId("estado-ingesta").innerText();
  const textoErr = await pagina.getByTestId("resultado-previsualizacion").innerText();
  check("capítulo con errores → «Rechazado» con la lista de errores", estadoErr === "Rechazado" && /Errores \(\d+\)/.test(textoErr), `${estadoErr} · ${textoErr.slice(0, 300)}`);
  check("…y «Importar» sigue deshabilitado", await pagina.getByTestId("importar-paquete").isDisabled());
  check("…la vista previa no escribió nada", (await prisma.paqueteCurricular.count({ where: { codigoPaquete: { in: CODIGOS }, estado: "IMPORTADO" } })) === 0);

  // 2. Paquete válido: vista previa importable → importar.
  await pagina.getByTestId("archivo-paquete").setInputFiles(rutaBueno);
  check("elegir otro archivo borra la vista previa anterior", (await pagina.getByTestId("resultado-previsualizacion").count()) === 0);
  await pagina.getByTestId("previsualizar-paquete").click();
  await pagina.getByTestId("resultado-previsualizacion").waitFor({ timeout: 180_000 });
  const textoPrev = await pagina.getByTestId("resultado-previsualizacion").innerText();
  check("capítulo válido → «Listo para importar», unidad nueva, 4 ejercicios y su sha256",
    (await pagina.getByTestId("estado-ingesta").innerText()) === "Listo para importar" && /Unidad nueva/.test(textoPrev) && /4 ejercicios/.test(textoPrev) && textoPrev.includes(shaBueno),
    textoPrev.slice(0, 400));
  check("…«Importar Paquete JSON» se habilita", await pagina.getByTestId("importar-paquete").isEnabled());
  await pagina.getByTestId("importar-paquete").click();
  await pagina.getByTestId("resultado-importacion").waitFor({ timeout: 180_000 });
  const textoImp = await pagina.getByTestId("resultado-importacion").innerText();
  check("importación → «Importado», versión 1, 4 ejercicios nuevos, aviso de borrador",
    (await pagina.getByTestId("estado-ingesta").innerText()) === "Importado" && /Versión 1/.test(textoImp) && /4 nuevos/.test(textoImp) && /borrador/.test(textoImp), textoImp.slice(0, 400));

  const paq = await prisma.paqueteCurricular.findFirst({ where: { sha256: shaBueno, estado: "IMPORTADO" }, include: { ejercicios: true, procedimientos: true, temas: true, miembros: true } });
  check("base: un paquete IMPORTADO, vigente, v1, con el sha256 del archivo", Boolean(paq) && paq.vigente && paq.version === 1);
  check("base: 4 ejercicios MAESTRO en BORRADOR, sin colegio, con paqueteId", paq?.ejercicios.length === 4 && paq.ejercicios.every((e) => e.ambito === "MAESTRO" && e.estado === "BORRADOR" && e.institucionId === null));
  check("base: procedimientos y tema del paquete, y 4 miembros de versión", (paq?.procedimientos.length ?? 0) >= 1 && paq?.temas.length === 1 && paq?.miembros.length === 4);
  const conLatex = paq?.ejercicios.find((e) => e.enunciado === LATEX);
  check("T19: el ejercicio en LaTeX se guarda en LaTeX, con respuesta 15 y verificado por el motor",
    conLatex?.respuestaCorrecta === "15" && conLatex?.informeValidacion?.verificado === true, conLatex ? { r: conLatex.respuestaCorrecta, v: conLatex.informeValidacion?.verificado } : "no está");
  const log = await prisma.logAuditoria.findFirst({ where: { accion: "INGESTA_IMPORTADA", entidadId: shaBueno } });
  check("auditoría: INGESTA_IMPORTADA con el hash, sin el contenido", Boolean(log) && !JSON.stringify(log.datosNuevos).includes("x + 5 = 12"));

  // 3. La tabla de la página muestra el intento; el mismo archivo otra vez es «Ya importado».
  await pagina.reload({ waitUntil: "networkidle" });
  const tabla = await pagina.getByTestId("paquetes-recientes").innerText();
  check("«Últimos intentos» muestra el capítulo como v1 (vigente) con 4 ejercicios", /Ecuaciones lineales \(demostración\)[\s\S]*v1 \(vigente\)\s+4/.test(tabla), tabla.slice(0, 400));
  await pagina.getByTestId("archivo-paquete").setInputFiles(rutaBueno);
  await pagina.getByTestId("previsualizar-paquete").click();
  await pagina.getByTestId("resultado-previsualizacion").waitFor({ timeout: 180_000 });
  check("el mismo archivo otra vez → «Ya importado» y no se puede reimportar",
    (await pagina.getByTestId("estado-ingesta").innerText()) === "Ya importado" && (await pagina.getByTestId("importar-paquete").isDisabled()));
  await pagina.screenshot({ path: process.env.CAPTURA || path.join(temporal, "importar.png"), fullPage: true });

  // 4. Otros roles: ni la página ni la ruta.
  const docente = await iniciarSesion(BASE, process.env.DOCENTE_EMAIL || "docente@mentoriamath.local", process.env.DOCENTE_PASSWORD || "Docente-2026");
  const rPag = await fetch(`${BASE}/admin/importar`, { headers: { cookie: docente ?? "" }, redirect: "manual" });
  check("un DOCENTE no entra a /admin/importar", rPag.status >= 300 && rPag.status < 400, String(rPag.status));
  const rApi = await fetch(`${BASE}/api/admin/ingesta/importar`, { method: "POST", headers: { cookie: docente ?? "", "Content-Type": "application/json", "x-ingesta-confirmacion": shaBueno }, body: JSON.stringify(bueno, null, 2) });
  check("un DOCENTE recibe 403 en la ruta de importar", rApi.status === 403, String(rApi.status));

  check("sin errores de JavaScript en la página", erroresConsola.length === 0, erroresConsola.join(" | "));
} finally {
  await navegador.close();
  await prisma.$disconnect();
  rmSync(temporal, { recursive: true, force: true });
}

console.log(`\nT18 · Importar Paquete JSON en el navegador: ${ok} correctas, ${fallos.length} fallidas`);
process.exit(fallos.length ? 1 : 0);
