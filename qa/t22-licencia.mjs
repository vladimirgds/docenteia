// T22 · LICENCIA DEL COLEGIO (`fecha_expiracion`, IC §D «Control de Licencias»).
//
//   DATABASE_URL=<base DESECHABLE local, ya migrada> BASE_URL=http://localhost:3000 \
//   ADMIN_EMAIL=… ADMIN_PASSWORD=… \
//     node --experimental-strip-types --no-warnings qa/t22-licencia.mjs
//
// Política (lib/instituciones/licencia.ts): aviso 30 días antes; vencida →
// sin matrículas ni alumnos nuevos; 15 días después → los usuarios del colegio
// no entran (el administrador sí). Nada se borra y ampliar la fecha lo deshace.

import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

import { PrismaClient } from "@prisma/client";
import bcrypt from "bcryptjs";

import { BASE_URL as BASE, exigirServidor } from "./base-url.mjs";
import { iniciarSesion, leerCookies } from "./sesion.mjs";
import { estadoLicencia, hoyEnPeru } from "../lib/instituciones/licencia.ts";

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

console.log("\n— Reglas (sin servidor) —");
const ahora = new Date("2026-12-17T15:00:00Z"); // 10:00 en Lima
check("sin fecha → sin vencimiento", estadoLicencia(null, ahora).estado === "sin_fecha");
check("a 46 días → vigente", estadoLicencia("2027-02-01", ahora).estado === "vigente");
check("a 24 días → por vencer (aviso)", estadoLicencia("2027-01-10", ahora).estado === "por_vencer" && estadoLicencia("2027-01-10", ahora).dias === 24);
check("el mismo día del vencimiento todavía vale (por vencer, 0 días)", estadoLicencia("2026-12-17", ahora).estado === "por_vencer" && estadoLicencia("2026-12-17", ahora).dias === 0);
check("el día siguiente → vencida", estadoLicencia("2026-12-16", ahora).estado === "vencida");
check("15 días después todavía es gracia → vencida", estadoLicencia("2026-12-02", ahora).estado === "vencida");
check("16 días después → bloqueada", estadoLicencia("2026-12-01", ahora).estado === "bloqueada");
check("«hoy» es el día de Perú, no el de UTC (22:00 en Lima)", hoyEnPeru(new Date("2026-12-18T03:00:00Z")) === "2026-12-17");

const url = process.env.DIRECT_URL || process.env.DATABASE_URL || "";
if (!["127.0.0.1", "localhost"].includes(new URL(url || "postgresql://x@invalido/x").hostname)) {
  console.log("✗ Esta prueba crea y borra datos de prueba: sólo se ejecuta contra una base en localhost.");
  process.exit(1);
}
await exigirServidor();
const prisma = new PrismaClient();
const PREFIJO = "QA-T22L";
const DOMINIO = "@t22l.qa.local";
const CLAVE = "Clave-QA-T22";
let ip = 10;
const otraIp = () => ({ "x-forwarded-for": `10.26.0.${ip++}` });
const dia = (delta) => {
  const d = new Date(`${hoyEnPeru()}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + delta);
  return d.toISOString().slice(0, 10);
};

async function limpiar() {
  const ids = (await prisma.institucion.findMany({ where: { nombre: { startsWith: PREFIJO } }, select: { id: true } })).map((c) => c.id);
  const usuarios = (await prisma.usuario.findMany({ where: { email: { endsWith: DOMINIO } }, select: { id: true } })).map((u) => u.id);
  await prisma.logAuditoria.deleteMany({ where: { OR: [{ usuarioId: { in: usuarios } }, { entidadId: { in: [...ids, ...usuarios] } }] } });
  await prisma.usuario.deleteMany({ where: { id: { in: usuarios } } });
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
/** Intento de login crudo: devuelve si abrió sesión y el `code` del error. */
async function intentar(email, password) {
  const cabeceras = otraIp();
  const rCsrf = await fetch(`${BASE}/api/auth/csrf`, { headers: cabeceras });
  const cookies = leerCookies(rCsrf);
  const { csrfToken } = await rCsrf.json();
  const r = await fetch(`${BASE}/api/auth/callback/credentials`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded", cookie: cookies, ...cabeceras },
    body: new URLSearchParams({ csrfToken, email, password, callbackUrl: BASE, redirect: "false" }).toString(),
    redirect: "manual",
  });
  const destino = r.headers.get("location") ?? "";
  return { sesion: /session-token/.test(leerCookies(r)), code: new URL(destino, BASE).searchParams.get("code") };
}
const html = async (cookie, ruta) => (await fetch(`${BASE}${ruta}`, { headers: { cookie } })).text();

try {
  await limpiar();
  const hash = await bcrypt.hash(CLAVE, 10);
  const colegio = await prisma.institucion.create({ data: { nombre: `${PREFIJO} Colegio` } });
  const otro = await prisma.institucion.create({ data: { nombre: `${PREFIJO} Otro` } });
  const staff = (rol, quien) => prisma.usuario.create({ data: { nombre: `${quien} T22L`, email: `${quien}${DOMINIO}`, passwordHash: hash, rol, institucionId: colegio.id } });
  const docente = await staff("DOCENTE", "docente");
  await staff("DIRECTOR", "directora");
  await staff("GESTOR", "gestor");
  const sufijo = Date.now().toString(36).slice(-5).toUpperCase();
  const aula = await prisma.aula.create({ data: { nombre: "Aula T22L", grado: 1, seccion: "A", etapa: "SECUNDARIA", codigoAcceso: `L1${sufijo}`, institucionId: colegio.id, docenteId: docente.id } });
  const aulaOtro = await prisma.aula.create({ data: { nombre: "Aula Otro T22L", grado: 1, seccion: "A", etapa: "SECUNDARIA", codigoAcceso: `L2${sufijo}`, institucionId: otro.id } });
  const alumno = (quien) =>
    prisma.usuario.create({ data: { nombre: `${quien} T22L`, email: `${quien}${DOMINIO}`, passwordHash: hash, rol: "ESTUDIANTE", perfilEstudiante: { create: { etapa: "SECUNDARIA", curso: 1, nivelActual: "BASICO", metadatos: {} } } } });
  const soloAqui = await alumno("alumna.sola");
  const enDos = await alumno("alumno.dos");
  const nuevo = await alumno("alumno.nuevo");
  await prisma.matricula.create({ data: { aulaId: aula.id, estudianteId: soloAqui.id, origen: "ADMIN" } });
  await prisma.matricula.create({ data: { aulaId: aula.id, estudianteId: enDos.id, origen: "ADMIN" } });
  await prisma.matricula.create({ data: { aulaId: aulaOtro.id, estudianteId: enDos.id, origen: "ADMIN" } });

  const admin = await iniciarSesion(BASE, process.env.ADMIN_EMAIL || "admin@mentoriamath.local", process.env.ADMIN_PASSWORD || "Admin-2026", otraIp());
  const gestor = await iniciarSesion(BASE, `gestor${DOMINIO}`, CLAVE, otraIp());
  const directora = await iniciarSesion(BASE, `directora${DOMINIO}`, CLAVE, otraIp());
  const alumnaSola = await iniciarSesion(BASE, `alumna.sola${DOMINIO}`, CLAVE, otraIp());
  const alumnoNuevo = await iniciarSesion(BASE, `alumno.nuevo${DOMINIO}`, CLAVE, otraIp());
  check("sesiones de prueba", Boolean(admin && gestor && directora && alumnaSola && alumnoNuevo));
  const fijar = (fecha, quien = admin) => pedir(quien, `/api/admin/instituciones/${colegio.id}/licencia`, "PUT", { fechaExpiracion: fecha });

  console.log("\n— El administrador fija la fecha —");
  check("el gestor no puede fijarla (403)", (await fijar(dia(10), gestor)).status === 403);
  check("una fecha que no existe se rechaza (400)", (await fijar("2027-02-30")).status === 400);
  const r10 = await fijar(dia(10));
  check("el administrador la fija (200, por vencer)", r10.status === 200 && r10.datos?.licencia?.estado === "por_vencer", JSON.stringify(r10));
  check("queda en la auditoría", (await prisma.logAuditoria.count({ where: { entidadId: colegio.id, accion: "LICENCIA_MODIFICADA" } })) === 1);

  console.log("\n— 30 días antes: aviso —");
  const pDir = await html(directora, "/director");
  check("la directora ve el aviso de vencimiento", pDir.includes('data-testid="aviso-licencia"') && pDir.includes("vence el"));
  check("el alumno no ve el aviso", !(await html(alumnaSola, "/estudiante/leccion")).includes('data-testid="aviso-licencia"'));
  const rMatricula = await pedir(gestor, "/api/gestor/matriculas", "POST", { email: `alumno.nuevo${DOMINIO}`, aulaId: aula.id });
  check("antes de vencer se sigue matriculando", rMatricula.status === 201 || rMatricula.status === 200, JSON.stringify(rMatricula));
  await prisma.matricula.deleteMany({ where: { estudianteId: nuevo.id } });

  console.log("\n— Vencida (gracia): sin altas ni matrículas nuevas —");
  await fijar(dia(-1));
  const rM2 = await pedir(gestor, "/api/gestor/matriculas", "POST", { email: `alumno.nuevo${DOMINIO}`, aulaId: aula.id });
  check("el gestor ya no puede matricular (409 licencia_vencida)", rM2.status === 409 && rM2.datos?.codigo === "licencia_vencida", JSON.stringify(rM2));
  const rE = await pedir(gestor, "/api/gestor/estudiantes", "POST", { nombre: "Nueva T22L", email: `nueva${DOMINIO}`, password: CLAVE, aulaId: aula.id });
  check("ni crear alumnos nuevos (409)", rE.status === 409 && /licencia/.test(rE.datos?.error ?? ""), JSON.stringify(rE));
  const rU = await pedir(alumnoNuevo, "/api/estudiante/unirse", "POST", { codigoAcceso: aula.codigoAcceso });
  check("ni unirse con el código del aula (409, mensaje para el alumno)", rU.status === 409 && rU.datos?.codigo === "licencia_vencida", JSON.stringify(rU));
  check("los usuarios siguen entrando durante la gracia", (await intentar(`docente${DOMINIO}`, CLAVE)).sesion && (await intentar(`alumna.sola${DOMINIO}`, CLAVE)).sesion);
  check("el aviso pasa a rojo", (await html(directora, "/director")).includes('data-tono="grave"'));

  console.log("\n— Pasada la gracia: sin acceso —");
  await fijar(dia(-16));
  const iDoc = await intentar(`docente${DOMINIO}`, CLAVE);
  check("el docente no entra (code licencia_vencida)", !iDoc.sesion && iDoc.code === "licencia_vencida", JSON.stringify(iDoc));
  check("la directora tampoco", !(await intentar(`directora${DOMINIO}`, CLAVE)).sesion);
  check("la alumna que sólo está en este colegio tampoco", !(await intentar(`alumna.sola${DOMINIO}`, CLAVE)).sesion);
  check("el alumno que también está en otro colegio vigente SÍ entra", (await intentar(`alumno.dos${DOMINIO}`, CLAVE)).sesion);
  const iMala = await intentar(`docente${DOMINIO}`, "otra-clave-mala");
  check("con contraseña equivocada no se revela la licencia", !iMala.sesion && iMala.code !== "licencia_vencida", JSON.stringify(iMala));
  check("el administrador de la plataforma sí entra", Boolean(await iniciarSesion(BASE, process.env.ADMIN_EMAIL || "admin@mentoriamath.local", process.env.ADMIN_PASSWORD || "Admin-2026", otraIp())));
  check("no se borró nada", (await prisma.matricula.count({ where: { aulaId: aula.id } })) === 2 && (await prisma.usuario.count({ where: { email: { endsWith: DOMINIO } } })) === 6);

  if (CHROME) {
    const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
    const navegador = await chromium.launch({ executablePath: CHROME, headless: true });
    try {
      const pagina = await (await navegador.newContext({ extraHTTPHeaders: otraIp() })).newPage();
      pagina.setDefaultNavigationTimeout(180_000);
      await pagina.goto(`${BASE}/login`, { waitUntil: "networkidle" });
      await pagina.fill("#email", `docente${DOMINIO}`);
      await pagina.fill("#password", CLAVE);
      await pagina.click('button[type="submit"]');
      await pagina.getByText("La licencia de tu colegio venció").waitFor({ timeout: 60_000 }).catch(() => {});
      check("el formulario explica que la licencia venció", (await pagina.locator("form").innerText()).includes("La licencia de tu colegio venció"));
    } finally {
      await navegador.close();
    }
  }

  console.log("\n— Ampliar la fecha lo deshace —");
  await fijar(dia(60));
  check("con la fecha ampliada el docente vuelve a entrar", (await intentar(`docente${DOMINIO}`, CLAVE)).sesion);
  const rM3 = await pedir(gestor, "/api/gestor/matriculas", "POST", { email: `alumno.nuevo${DOMINIO}`, aulaId: aula.id });
  check("…y se vuelve a matricular", rM3.status === 201 || rM3.status === 200, JSON.stringify(rM3));
  const rSin = await fijar(null);
  check("«sin vencimiento» quita la fecha", rSin.status === 200 && (await prisma.institucion.findUnique({ where: { id: colegio.id } })).fechaExpiracion === null);
} finally {
  await limpiar().catch((e) => console.log("  (limpieza:", String(e), ")"));
  await prisma.$disconnect();
}

console.log(`\nT22 · licencia: ${ok} correctas, ${fallos.length} fallidas`);
if (fallos.length) {
  for (const f of fallos) console.log(`  ✗ ${f}`);
  process.exit(1);
}
