// T22 · BLOQUE C — COLORES DE MARCA DEL COLEGIO.
//
//   DATABASE_URL=<base DESECHABLE local, ya migrada> BASE_URL=http://localhost:3000 \
//   ADMIN_EMAIL=… ADMIN_PASSWORD=… \
//     node --experimental-strip-types --no-warnings qa/t22-marca.mjs
//
// IC §D «Smart Auto-Branding»: paleta sacada del logo, contraste WCAG AA,
// variables --brand-*, vista previa y 2 variantes. Comprueba la lógica de
// colores (sin servidor), la base (formato), quién puede guardar, que el
// servidor rechaza lo que no se lee bien y que la cabecera aplica la paleta
// sólo a los usuarios de ese colegio. Con Chrome, además, el editor real:
// sacar colores de un logo, elegir una opción y guardarla.

import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

import { PrismaClient } from "@prisma/client";
import bcrypt from "bcryptjs";

import { BASE_URL as BASE, exigirServidor } from "./base-url.mjs";
import { iniciarSesion } from "./sesion.mjs";
import {
  ajustarContraste,
  coloresDominantes,
  contraste,
  cssDeMarca,
  normalizarHex,
  problemaDePaleta,
  proponerPaletas,
} from "../lib/marca/paleta.ts";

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

console.log("\n— Lógica de colores (sin servidor) —");
check("normaliza #abcdef → #ABCDEF", normalizarHex("#abcdef") === "#ABCDEF");
check("rechaza texto CSS como color", normalizarHex("red;}body{display:none") === null && normalizarHex("#12345") === null);
check("contraste blanco/negro = 21:1", Math.abs(contraste("#FFFFFF", "#000000") - 21) < 0.01);
const amarillo = ajustarContraste("#FFD400");
check("un amarillo claro se oscurece hasta cumplir AA (≥ 4,5:1)", contraste(amarillo, "#FFFFFF") >= 4.5, amarillo);
check("un azul que ya cumple no se toca", ajustarContraste("#1D4ED8") === "#1D4ED8");
// Logo sintético: fondo blanco, 60 % rojo, 25 % azul, algo de transparente.
const px = [];
for (let i = 0; i < 1000; i++) {
  if (i < 150) px.push(255, 255, 255, 255);
  else if (i < 750) px.push(200, 20, 30, 255);
  else if (i < 1000 - 50) px.push(20, 40, 160, 255);
  else px.push(0, 0, 0, 0);
}
const dominantes = coloresDominantes(px);
check("del logo salen rojo y azul, sin el blanco del fondo ni lo transparente", dominantes.length === 2 && dominantes[0].startsWith("#C") && dominantes[1].startsWith("#1"), dominantes.join(","));
const paletas = proponerPaletas(dominantes);
check("propone 2 variantes", paletas.length === 2, JSON.stringify(paletas));
check("las 2 variantes cumplen AA", paletas.every((p) => problemaDePaleta(p) === null), JSON.stringify(paletas.map(problemaDePaleta)));
check("una paleta con primario claro se rechaza", /principal/.test(problemaDePaleta({ colorPrimario: "#FFE066", colorSecundario: "#1D4ED8", colorSuperficieSuave: "#F8FAFC" }) ?? ""));
const css = cssDeMarca(paletas[0]);
check("las variables --brand-* y --primary salen en el CSS", css.includes("--brand-primary:") && css.includes("--brand-tint:") && css.includes("--primary:"));
check("CSS con un color inválido → no se escribe nada", cssDeMarca({ colorPrimario: "x}" }) === null);

const url = process.env.DIRECT_URL || process.env.DATABASE_URL || "";
if (!["127.0.0.1", "localhost"].includes(new URL(url || "postgresql://x@invalido/x").hostname)) {
  console.log("\n(Parte de servidor OMITIDA: sólo se ejecuta contra una base en localhost.)");
  terminar();
}
await exigirServidor();
const prisma = new PrismaClient();
const PREFIJO = "QA-T22M";
const DOMINIO = "@t22m.qa.local";
const CLAVE = "Clave-QA-T22";

async function limpiar() {
  const ids = (await prisma.institucion.findMany({ where: { nombre: { startsWith: PREFIJO } }, select: { id: true } })).map((c) => c.id);
  await prisma.logAuditoria.deleteMany({ where: { OR: [{ usuario: { email: { endsWith: DOMINIO } } }, { entidadId: { in: ids } }] } });
  await prisma.usuario.deleteMany({ where: { email: { endsWith: DOMINIO } } });
  if (ids.length) {
    await prisma.aula.deleteMany({ where: { institucionId: { in: ids } } });
    await prisma.institucion.deleteMany({ where: { id: { in: ids } } });
  }
}
async function pedir(cookie, ruta, metodo = "GET", cuerpo) {
  const r = await fetch(`${BASE}${ruta}`, {
    method: metodo,
    headers: { cookie, ...(cuerpo ? { "Content-Type": "application/json" } : {}) },
    body: cuerpo ? JSON.stringify(cuerpo) : undefined,
  });
  let datos = null;
  try {
    datos = await r.json();
  } catch {}
  return { status: r.status, datos };
}
let ip = 10;
const otraIp = () => ({ "x-forwarded-for": `10.23.0.${ip++}` });

// Logo SVG de dos colores (rojo y azul) guardado en la base, como sin Storage.
const LOGO = `<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect width="100" height="60" fill="#C81E1E"/><rect y="60" width="100" height="40" fill="#1E3A8A"/></svg>`;

try {
  await limpiar();
  const hash = await bcrypt.hash(CLAVE, 10);
  const norte = await prisma.institucion.create({ data: { nombre: `${PREFIJO} Norte` } });
  const sur = await prisma.institucion.create({ data: { nombre: `${PREFIJO} Sur` } });
  await prisma.logoInstitucion.create({ data: { institucionId: norte.id, tipo: "image/svg+xml", datos: Buffer.from(LOGO) } });
  await prisma.institucion.update({ where: { id: norte.id }, data: { logoUrl: `/api/instituciones/${norte.id}/logo?v=1` } });
  const usuario = (rol, quien, colegio) =>
    prisma.usuario.create({ data: { nombre: `${quien} T22M`, email: `${quien.toLowerCase()}${DOMINIO}`, passwordHash: hash, rol, institucionId: colegio.id } });
  await usuario("DIRECTOR", "directora", norte);
  await usuario("GESTOR", "gestor", norte);
  await usuario("DOCENTE", "docente", norte);
  await usuario("DIRECTOR", "directorsur", sur);

  console.log("\n— La base de datos —");
  let rechazada = false;
  try {
    await prisma.$executeRawUnsafe(`UPDATE "instituciones" SET "color_primario" = '#abcdef' WHERE "id" = $1`, norte.id);
  } catch {
    rechazada = true;
  }
  check("rechaza un color en minúsculas (se normaliza antes)", rechazada);
  rechazada = false;
  try {
    await prisma.$executeRawUnsafe(`UPDATE "instituciones" SET "color_secundario" = 'red;}' WHERE "id" = $1`, norte.id);
  } catch {
    rechazada = true;
  }
  check("rechaza texto CSS como color", rechazada);

  console.log("\n— Quién puede guardar —");
  const valida = paletas[0];
  const directora = await iniciarSesion(BASE, `directora${DOMINIO}`, CLAVE, otraIp());
  const gestor = await iniciarSesion(BASE, `gestor${DOMINIO}`, CLAVE, otraIp());
  const docente = await iniciarSesion(BASE, `docente${DOMINIO}`, CLAVE, otraIp());
  const directorSur = await iniciarSesion(BASE, `directorsur${DOMINIO}`, CLAVE, otraIp());
  const admin = await iniciarSesion(BASE, process.env.ADMIN_EMAIL || "admin@mentoriamath.local", process.env.ADMIN_PASSWORD || "Admin-2026", otraIp());
  const ruta = `/api/instituciones/${norte.id}/marca`;
  const rDoc = await pedir(docente, ruta, "PUT", valida);
  check("un DOCENTE no puede (403)", rDoc.status === 403, String(rDoc.status));
  const rSur = await pedir(directorSur, ruta, "PUT", valida);
  check("el director de OTRO colegio no puede (403)", rSur.status === 403, String(rSur.status));
  const rMala = await pedir(directora, ruta, "PUT", { colorPrimario: "#FFE066", colorSecundario: "#1D4ED8", colorSuperficieSuave: "#F8FAFC" });
  check("una paleta que no cumple AA se rechaza en el servidor (422)", rMala.status === 422 && /principal/.test(rMala.datos?.error ?? ""), JSON.stringify(rMala));
  const rDir = await pedir(directora, ruta, "PUT", { ...valida, colorPrimario: valida.colorPrimario.toLowerCase() });
  check("la directora de ese colegio guarda (minúsculas → mayúsculas)", rDir.status === 200 && rDir.datos?.colegio?.colorPrimario === valida.colorPrimario, JSON.stringify(rDir));
  const rGes = await pedir(gestor, ruta, "PUT", paletas[1]);
  check("el gestor de ese colegio también puede", rGes.status === 200, JSON.stringify(rGes));
  const rAdm = await pedir(admin, ruta, "PUT", valida);
  check("el administrador de la plataforma también puede", rAdm.status === 200, JSON.stringify(rAdm));
  check("cada cambio queda en la auditoría", (await prisma.logAuditoria.count({ where: { entidadId: norte.id, accion: "MARCA_MODIFICADA" } })) === 3);

  console.log("\n— Se aplica sólo a ese colegio —");
  const html = async (cookie, ruta2) => (await fetch(`${BASE}${ruta2}`, { headers: { cookie } })).text();
  const pagNorte = await html(directora, "/director");
  check("el panel de la directora lleva los colores de su colegio", pagNorte.includes(`--brand-primary:${valida.colorPrimario}`), pagNorte.slice(0, 0));
  const pagSur = await html(directorSur, "/director");
  check("el de otro colegio sin paleta, no", !pagSur.includes("--brand-primary"));
  const rQuitar = await pedir(directora, ruta, "PUT", { colorPrimario: null, colorSecundario: null, colorSuperficieSuave: null });
  check("«Volver a los colores de la plataforma» los quita", rQuitar.status === 200 && rQuitar.datos?.colegio?.colorPrimario === null);
  check("…y la página deja de llevarlos", !(await html(directora, "/director")).includes("--brand-primary"));

  console.log("\n— Editor real (navegador) —");
  if (!CHROME) {
    console.log("  (omitido: no hay Chrome/Chromium)");
  } else {
    const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
    const navegador = await chromium.launch({ executablePath: CHROME, headless: true });
    try {
      const contexto = await navegador.newContext({ viewport: { width: 1280, height: 1000 } });
      await contexto.addCookies(
        directora.split(";").map((par) => {
          const [nombre, ...resto] = par.trim().split("=");
          return { name: nombre, value: resto.join("="), url: BASE };
        }),
      );
      const pagina = await contexto.newPage();
      pagina.setDefaultNavigationTimeout(180_000);
      pagina.setDefaultTimeout(60_000);
      const errores = [];
      pagina.on("pageerror", (e) => errores.push(String(e)));
      await pagina.goto(`${BASE}/director`, { waitUntil: "networkidle" });
      await pagina.getByTestId("configurar-colegio").click();
      await pagina.waitForURL(/\/director\/colegio$/);
      await pagina.getByTestId("sacar-colores-logo").click();
      await pagina.getByTestId("propuesta-marca").first().waitFor();
      check("del logo salen 2 opciones con vista previa", (await pagina.getByTestId("propuesta-marca").count()) === 2);
      await pagina.getByTestId("propuesta-marca").nth(1).click();
      await pagina.getByTestId("guardar-marca").click();
      await pagina.getByTestId("aviso-marca").filter({ hasText: "guardados" }).waitFor();
      const guardado = await prisma.institucion.findUnique({ where: { id: norte.id }, select: { colorPrimario: true, colorSecundario: true } });
      check("se guarda la opción elegida, sacada del logo", guardado?.colorPrimario === paletas[1].colorPrimario || guardado?.colorPrimario?.startsWith("#1"), JSON.stringify(guardado));
      await pagina.waitForFunction(() => getComputedStyle(document.documentElement).getPropertyValue("--brand-primary").trim() !== "", null, { timeout: 30_000 });
      check("la página aplica el color al momento", true);
      check("sin errores de JavaScript", errores.length === 0, errores.join(" | "));
    } finally {
      await navegador.close();
    }
  }
} finally {
  await limpiar().catch((e) => console.log("  (limpieza:", String(e), ")"));
  await prisma.$disconnect();
}
terminar();

function terminar() {
  console.log(`\nT22 · marca: ${ok} correctas, ${fallos.length} fallidas`);
  if (fallos.length) {
    for (const f of fallos) console.log(`  ✗ ${f}`);
    process.exit(1);
  }
  process.exit(0);
}
