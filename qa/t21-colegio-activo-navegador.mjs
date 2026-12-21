// T21 — EL ADMINISTRADOR ELIGE UN COLEGIO Y TODO EL PANEL SE ORIENTA A ÉL.
//
//   DATABASE_URL=<base DESECHABLE local, ya migrada> BASE_URL=http://localhost:3000 \
//   ADMIN_EMAIL=… ADMIN_PASSWORD=… \
//     node --experimental-strip-types --no-warnings qa/t21-colegio-activo-navegador.mjs
//
// Pedido del cliente (17-12-2026): «al hacer clic en el colegio, todo el
// contenido (director, docentes, aulas) debe estar orientado a sólo ese
// colegio». Crea DOS colegios sintéticos («QA-T21 Norte» y «QA-T21 Sur»), cada
// uno con su director, su docente, su aula y su alumno, y comprueba en un
// navegador de verdad que, con uno elegido, ninguna pantalla muestra lo del
// otro. Borra al empezar y al terminar lo que crea, así que SÓLO acepta una
// base en localhost.

import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

import { PrismaClient } from "@prisma/client";
import bcrypt from "bcryptjs";

import { BASE_URL as BASE, exigirServidor } from "./base-url.mjs";
import { iniciarSesion } from "./sesion.mjs";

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
  console.log("✗ Esta prueba crea y borra colegios de prueba: sólo se ejecuta contra una base en localhost.");
  process.exit(1);
}
await exigirServidor();
if (!CHROME) {
  console.log("T21 · navegador: OMITIDA — no hay Chrome/Chromium.");
  process.exit(0);
}
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
const prisma = new PrismaClient();

const PREFIJO = "QA-T21";
const DOMINIO = "@t21.qa.local";
const CLAVE = "Clave-QA-T21";

async function limpiar() {
  const colegios = await prisma.institucion.findMany({ where: { nombre: { startsWith: PREFIJO } }, select: { id: true } });
  const ids = colegios.map((c) => c.id);
  await prisma.logAuditoria.deleteMany({ where: { usuario: { email: { endsWith: DOMINIO } } } });
  await prisma.usuario.deleteMany({ where: { email: { endsWith: DOMINIO } } });
  if (ids.length) {
    await prisma.aula.deleteMany({ where: { institucionId: { in: ids } } });
    await prisma.institucion.deleteMany({ where: { id: { in: ids } } });
  }
}

async function crearColegio(etiqueta) {
  const hash = await bcrypt.hash(CLAVE, 10);
  const minus = etiqueta.toLowerCase();
  const colegio = await prisma.institucion.create({ data: { nombre: `${PREFIJO} ${etiqueta}` } });
  const usuario = (rol, quien) =>
    prisma.usuario.create({
      data: {
        nombre: `${quien} ${etiqueta} T21`,
        email: `${rol.toLowerCase()}.${minus}${DOMINIO}`,
        passwordHash: hash,
        rol,
        ...(rol === "ESTUDIANTE" ? { perfilEstudiante: { create: {} } } : { institucionId: colegio.id }),
      },
    });
  const director = await usuario("DIRECTOR", "Directora");
  const docente = await usuario("DOCENTE", "Docente");
  const alumno = await usuario("ESTUDIANTE", "Alumno");
  const aula = await prisma.aula.create({
    data: {
      nombre: `Aula ${etiqueta} T21`,
      grado: 1,
      seccion: "A",
      etapa: "SECUNDARIA",
      codigoAcceso: `T21${etiqueta.slice(0, 3).toUpperCase()}${Date.now().toString(36).slice(-4).toUpperCase()}`,
      institucionId: colegio.id,
      docenteId: docente.id,
    },
  });
  await prisma.matricula.create({ data: { aulaId: aula.id, estudianteId: alumno.id, origen: "ADMIN" } });
  return { colegio, director, docente, alumno, aula };
}

const navegador = await chromium.launch({ executablePath: CHROME, headless: true });
try {
  await limpiar();
  const norte = await crearColegio("Norte");
  const sur = await crearColegio("Sur");
  const nombres = (c) => [c.director.nombre, c.docente.nombre, c.alumno.nombre];

  const admin = await iniciarSesion(BASE, process.env.ADMIN_EMAIL || "admin@mentoriamath.local", process.env.ADMIN_PASSWORD || "Admin-2026");
  check("sesión de SUPERADMIN", Boolean(admin));
  const contexto = await navegador.newContext({ viewport: { width: 1280, height: 1000 } });
  await contexto.addCookies(
    admin.split(";").map((par) => {
      const [nombre, ...resto] = par.trim().split("=");
      return { name: nombre, value: resto.join("="), url: BASE };
    }),
  );
  const pagina = await contexto.newPage();
  pagina.setDefaultNavigationTimeout(180_000);
  pagina.setDefaultTimeout(60_000);
  const erroresConsola = [];
  pagina.on("pageerror", (e) => erroresConsola.push(String(e)));

  const textoMain = async () => pagina.locator("main").innerText();
  const barra = () => pagina.getByTestId("barra-colegio-activo");
  const tablaUsuarios = async () => {
    await pagina.waitForFunction(() => !document.querySelector("main")?.innerText.includes("Cargando…"), null, { timeout: 30_000 });
    return textoMain();
  };

  // 0. Sin colegio elegido: se ve toda la plataforma.
  await pagina.goto(`${BASE}/admin`, { waitUntil: "networkidle" });
  check("sin elegir: la barra dice «todos los colegios»", (await barra().innerText()).includes("todos los colegios"));
  // Pedido de Virrey: el menú de pestañas no muestra barra de desplazamiento
  // horizontal; si no cabe, las pestañas pasan a otra línea.
  const menu = await pagina.evaluate(() => {
    const d = document.querySelector("nav.border-b > div");
    return { desborda: d.scrollWidth > d.clientWidth, overflowX: getComputedStyle(d).overflowX };
  });
  check("el menú no tiene barra de desplazamiento horizontal", !menu.desborda && menu.overflowX === "visible", JSON.stringify(menu));

  // 1. Clic en el colegio Norte, desde «Colegios».
  await pagina.goto(`${BASE}/admin/colegios`, { waitUntil: "networkidle" });
  const filaNorte = pagina.getByTestId("colegio").filter({ hasText: norte.colegio.nombre });
  await filaNorte.getByTestId("nombre-colegio").click();
  await pagina.waitForURL(/\/admin$/);
  await pagina.waitForLoadState("networkidle");
  check("clic en el nombre del colegio → lleva al panel", pagina.url().endsWith("/admin"));
  check("la barra muestra el colegio elegido", (await barra().getAttribute("data-colegio")) === norte.colegio.id && (await barra().innerText()).includes(norte.colegio.nombre));
  const estado = await textoMain();
  check("«Estado» habla de ese colegio", estado.includes(`Estado de ${norte.colegio.nombre}`));
  const fichas = await pagina.getByTestId("fichas-colegio").innerText();
  check("«Estado»: 3 usuarios, 1 alumno, 1 docente, 1 aula", /Usuarios\s*3/.test(fichas) && /Estudiantes\s*1/.test(fichas) && /Docentes\s*1/.test(fichas) && /Aulas\s*1/.test(fichas), fichas.replace(/\s+/g, " "));

  // 2. Usuarios: sólo los de Norte.
  await pagina.getByRole("navigation").getByRole("link", { name: "Usuarios", exact: true }).click();
  await pagina.waitForURL(/\/admin\/usuarios$/);
  let usuarios = await tablaUsuarios();
  check("«Usuarios»: director, docente y alumno de Norte", nombres(norte).every((n) => usuarios.includes(n)), usuarios.slice(0, 400));
  check("«Usuarios»: nadie de Sur", nombres(sur).every((n) => !usuarios.includes(n)));
  check("«Usuarios»: el filtro de colegio queda fijo en Norte", (await pagina.getByTestId("filtro-colegio-fijo").innerText()).includes(norte.colegio.nombre));

  // 3. Aulas: sólo la de Norte, y sólo Norte para crear una.
  await pagina.getByRole("navigation").getByRole("link", { name: "Aulas", exact: true }).click();
  await pagina.waitForURL(/\/admin\/aulas$/);
  await pagina.waitForLoadState("networkidle");
  const aulas = await textoMain();
  check("«Aulas»: la de Norte sí, la de Sur no", aulas.includes(norte.aula.nombre) && !aulas.includes(sur.aula.nombre));
  const opcionesInstitucion = await pagina.locator("select option").allInnerTexts();
  check("«Aulas»: Sur no se ofrece en ningún selector", !opcionesInstitucion.some((t) => t.includes(sur.colegio.nombre)));

  // 4. Se mantiene al navegar por otras secciones y en los paneles.
  await pagina.getByRole("navigation").getByRole("link", { name: "Temas", exact: true }).click();
  await pagina.waitForURL(/\/admin\/temas$/);
  check("se mantiene al pasar por «Temas»", (await barra().getAttribute("data-colegio")) === norte.colegio.id);
  await pagina.goto(`${BASE}/director`, { waitUntil: "networkidle" });
  const director = await textoMain();
  check("«Panel Directivo»: el de Norte", director.includes(norte.colegio.nombre) && director.includes(norte.aula.nombre) && !director.includes(sur.aula.nombre), director.slice(0, 300));
  check("la cabecera muestra el colegio elegido", (await pagina.getByTestId("colegio-cabecera").innerText()).includes(norte.colegio.nombre));
  await pagina.goto(`${BASE}/docente`, { waitUntil: "networkidle" });
  const docente = await textoMain();
  check("«Panel Docente»: el alumno de Norte sí, el de Sur no", docente.includes(norte.alumno.nombre) && !docente.includes(sur.alumno.nombre));

  // 5. Un docente creado con Norte elegido nace vinculado a Norte.
  await pagina.goto(`${BASE}/admin/usuarios`, { waitUntil: "networkidle" });
  await tablaUsuarios();
  await pagina.getByRole("button", { name: "Crear docente" }).click();
  await pagina.locator("#nuevo-docente-nombre").fill("Docente Nuevo T21");
  await pagina.locator("#nuevo-docente-email").fill(`nuevo.docente${DOMINIO}`);
  await pagina.locator("#nuevo-docente-password").fill(CLAVE);
  await pagina.locator("main").getByRole("button", { name: "Crear docente" }).last().click();
  await pagina.getByRole("status").filter({ hasText: "Docente Nuevo T21" }).waitFor({ timeout: 30_000 });
  const nuevo = await prisma.usuario.findUnique({ where: { email: `nuevo.docente${DOMINIO}` }, select: { institucionId: true } });
  check("docente creado con Norte elegido → vinculado a Norte", nuevo?.institucionId === norte.colegio.id, JSON.stringify(nuevo));

  // 6. Cambiar a Sur.
  await pagina.goto(`${BASE}/admin/colegios`, { waitUntil: "networkidle" });
  check("«Colegios» marca Norte como «Colegio actual»", (await pagina.getByTestId("colegio").filter({ hasText: norte.colegio.nombre }).innerText()).includes("Colegio actual"));
  await pagina.getByTestId("colegio").filter({ hasText: sur.colegio.nombre }).getByTestId("entrar-colegio").click();
  await pagina.waitForURL(/\/admin$/);
  await pagina.goto(`${BASE}/admin/usuarios`, { waitUntil: "networkidle" });
  usuarios = await tablaUsuarios();
  check("con Sur: sólo los de Sur", nombres(sur).every((n) => usuarios.includes(n)) && nombres(norte).every((n) => !usuarios.includes(n)));

  // 7. «Ver todos los colegios» vuelve a la plataforma entera.
  await pagina.getByTestId("ver-todos-colegios").click();
  await pagina.waitForFunction(() => document.querySelector("[data-testid=barra-colegio-activo]")?.getAttribute("data-colegio") === "", null, { timeout: 30_000 });
  await pagina.goto(`${BASE}/admin/usuarios`, { waitUntil: "networkidle" });
  await pagina.locator("#filtro-busqueda").fill("T21");
  await pagina.waitForTimeout(800);
  usuarios = await tablaUsuarios();
  check("«Ver todos»: vuelven a verse los dos colegios", [...nombres(norte), ...nombres(sur)].every((n) => usuarios.includes(n)));

  // 8. Sólo el SUPERADMIN puede elegir colegio, y un id inventado no vale.
  const sesionDocente = await iniciarSesion(BASE, norte.docente.email, CLAVE);
  const rDocente = await fetch(`${BASE}/api/admin/colegio-activo`, {
    method: "POST",
    headers: { "content-type": "application/json", cookie: sesionDocente ?? "" },
    body: JSON.stringify({ institucionId: sur.colegio.id }),
  });
  check("un DOCENTE no puede elegir colegio (401/403)", [401, 403].includes(rDocente.status) || rDocente.redirected, String(rDocente.status));
  const rInventado = await fetch(`${BASE}/api/admin/colegio-activo`, {
    method: "POST",
    headers: { "content-type": "application/json", cookie: admin },
    body: JSON.stringify({ institucionId: "no-existe-t21" }),
  });
  check("un colegio inexistente se rechaza (404)", rInventado.status === 404, String(rInventado.status));

  check("sin errores de JavaScript en la página", erroresConsola.length === 0, erroresConsola.join(" | "));
} finally {
  await navegador.close();
  await limpiar().catch((e) => console.log(`  (limpieza: ${e.message})`));
  await prisma.$disconnect();
}

console.log(`\nT21 · colegio activo en el navegador: ${ok} correctas, ${fallos.length} fallidas`);
if (fallos.length) {
  for (const f of fallos) console.log(`  ✗ ${f}`);
  process.exit(1);
}
