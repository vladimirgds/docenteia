// T22 · BLOQUE B — INGRESO CON DNI O CORREO.
//
//   DATABASE_URL=<base DESECHABLE local, ya migrada> BASE_URL=http://localhost:3000 \
//   ADMIN_EMAIL=… ADMIN_PASSWORD=… \
//     node --experimental-strip-types --no-warnings qa/t22-dni.mjs
//
// IC §D: «permitir únicamente ingreso con DNI / Correo y Contraseña». Comprueba
// la base (formato y unicidad), las altas del administrador y del gestor, la
// importación por archivo, el cambio de DNI con su auditoría y el inicio de
// sesión por DNI (también en el formulario real, con un navegador). Crea y
// borra sus propios datos, así que SÓLO acepta una base en localhost.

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
  console.log("✗ Esta prueba crea y borra usuarios de prueba: sólo se ejecuta contra una base en localhost.");
  process.exit(1);
}
await exigirServidor();
const prisma = new PrismaClient();

const PREFIJO = "QA-T22";
const DOMINIO = "@t22.qa.local";
const CLAVE = "Clave-QA-T22";
// DNI de prueba: empiezan por 9922 para no chocar con datos reales de demo.
const DNI = { alumno: "99220001", docente: "99220002", import1: "99220003", import2: "99220004", nuevo: "99220005" };
// IP inventada por petición de login: el bloqueo por intentos fallidos es por IP.
let ip = 10;
const otraIp = () => ({ "x-forwarded-for": `10.22.0.${ip++}` });

async function limpiar() {
  const colegios = await prisma.institucion.findMany({ where: { nombre: { startsWith: PREFIJO } }, select: { id: true } });
  const ids = colegios.map((c) => c.id);
  await prisma.logAuditoria.deleteMany({ where: { OR: [{ usuario: { email: { endsWith: DOMINIO } } }, { entidadId: { in: (await prisma.usuario.findMany({ where: { email: { endsWith: DOMINIO } }, select: { id: true } })).map((u) => u.id) } }] } });
  await prisma.usuario.deleteMany({ where: { OR: [{ email: { endsWith: DOMINIO } }, { dni: { startsWith: "9922" } }] } });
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

/** ¿Violó la base el CHECK o el índice? (la consulta debe FALLAR). */
async function rechazaLaBase(dni) {
  try {
    await prisma.$executeRawUnsafe(`UPDATE "usuarios" SET "dni" = $1 WHERE "email" = $2`, dni, `gestor${DOMINIO}`);
    return false;
  } catch {
    return true;
  }
}

try {
  await limpiar();
  const hash = await bcrypt.hash(CLAVE, 10);
  const colegio = await prisma.institucion.create({ data: { nombre: `${PREFIJO} Colegio` } });
  await prisma.usuario.create({ data: { nombre: "Gestor T22", email: `gestor${DOMINIO}`, passwordHash: hash, rol: "GESTOR", institucionId: colegio.id } });
  const aula = await prisma.aula.create({
    data: { nombre: "Aula T22", grado: 1, seccion: "A", etapa: "SECUNDARIA", codigoAcceso: `T22${Date.now().toString(36).slice(-5).toUpperCase()}`, institucionId: colegio.id },
  });

  console.log("\n— La base de datos —");
  check("rechaza un DNI de 7 dígitos", await rechazaLaBase("1234567"));
  check("rechaza un DNI con letras", await rechazaLaBase("1234567A"));
  check("acepta varios usuarios sin DNI (NULL)", (await prisma.usuario.count({ where: { dni: null } })) > 1);

  const admin = await iniciarSesion(BASE, process.env.ADMIN_EMAIL || "admin@mentoriamath.local", process.env.ADMIN_PASSWORD || "Admin-2026", otraIp());
  check("sesión de SUPERADMIN", Boolean(admin));

  console.log("\n— Alta por el administrador —");
  const alta = (dni, sufijo) =>
    pedir(admin, "/api/admin/usuarios", "POST", { nombre: `Alumno ${sufijo} T22`, email: `alumno.${sufijo}${DOMINIO}`, password: CLAVE, rol: "ESTUDIANTE", dni });
  const r1 = await alta(DNI.alumno, "uno");
  check("crea un alumno con DNI (201)", r1.status === 201 && r1.datos?.usuario?.dni === DNI.alumno, JSON.stringify(r1));
  const r2 = await alta(DNI.alumno, "dos");
  check("un DNI repetido se rechaza con un mensaje claro (409)", r2.status === 409 && /DNI/.test(r2.datos?.error ?? ""), JSON.stringify(r2));
  const r3 = await alta("1234", "tres");
  check("un DNI corto se rechaza antes de la base (400)", r3.status === 400, JSON.stringify(r3));
  const r4 = await alta("", "cuatro");
  check("sin DNI se sigue pudiendo crear la cuenta", r4.status === 201 && r4.datos?.usuario?.dni === null, JSON.stringify(r4));

  console.log("\n— Inicio de sesión —");
  check("entra con su DNI", Boolean(await iniciarSesion(BASE, DNI.alumno, CLAVE, otraIp())));
  check("entra con su correo, como antes", Boolean(await iniciarSesion(BASE, `alumno.uno${DOMINIO}`, CLAVE, otraIp())));
  check("DNI con contraseña equivocada no entra", !(await iniciarSesion(BASE, DNI.alumno, "otra-clave-mala", otraIp())));
  check("DNI que no existe no entra", !(await iniciarSesion(BASE, "99229999", CLAVE, otraIp())));
  check("texto que no es DNI ni correo no entra", !(await iniciarSesion(BASE, "1234abcd", CLAVE, otraIp())));

  console.log("\n— Cambiar el DNI desde el panel —");
  const id = r1.datos.usuario.id;
  const p1 = await pedir(admin, `/api/admin/usuarios/${id}`, "PATCH", { dni: DNI.nuevo });
  check("el administrador cambia el DNI", p1.status === 200 && p1.datos?.usuario?.dni === DNI.nuevo, JSON.stringify(p1));
  check("el cambio queda en la auditoría", (await prisma.logAuditoria.count({ where: { entidadId: id, accion: "DNI_MODIFICADO" } })) === 1);
  check("entra con el DNI nuevo", Boolean(await iniciarSesion(BASE, DNI.nuevo, CLAVE, otraIp())));
  check("el DNI antiguo ya no sirve", !(await iniciarSesion(BASE, DNI.alumno, CLAVE, otraIp())));
  const busqueda = await pedir(admin, `/api/admin/usuarios?q=${DNI.nuevo.slice(0, 6)}`);
  check("la búsqueda encuentra por DNI", busqueda.datos?.usuarios?.some((u) => u.id === id), JSON.stringify(busqueda.datos?.usuarios?.map((u) => u.email)));
  const p2 = await pedir(admin, `/api/admin/usuarios/${id}`, "PATCH", { dni: "" });
  check("vaciarlo quita el DNI", p2.status === 200 && p2.datos?.usuario?.dni === null, JSON.stringify(p2));
  const otro = r4.datos.usuario.id;
  await pedir(admin, `/api/admin/usuarios/${id}`, "PATCH", { dni: DNI.alumno });
  const p3 = await pedir(admin, `/api/admin/usuarios/${otro}`, "PATCH", { dni: DNI.alumno });
  check("no se puede poner el DNI de otra cuenta (409)", p3.status === 409 && /DNI/.test(p3.datos?.error ?? ""), JSON.stringify(p3));

  console.log("\n— Gestor del colegio —");
  const gestor = await iniciarSesion(BASE, `gestor${DOMINIO}`, CLAVE, otraIp());
  check("sesión de GESTOR", Boolean(gestor));
  const d1 = await pedir(gestor, "/api/gestor/docentes", "POST", { nombre: "Docente T22", email: `docente${DOMINIO}`, password: CLAVE, dni: DNI.docente });
  check("registra un docente con DNI", d1.status === 201, JSON.stringify(d1));
  check("el docente entra con su DNI", Boolean(await iniciarSesion(BASE, DNI.docente, CLAVE, otraIp())));
  const e1 = await pedir(gestor, "/api/gestor/estudiantes", "POST", { nombre: "Alumna Gestor T22", email: `alumna.gestor${DOMINIO}`, password: CLAVE, dni: DNI.docente, aulaId: aula.id });
  check("alumno nuevo con un DNI ya usado → 409 con mensaje de DNI", e1.status === 409 && /DNI/.test(e1.datos?.error ?? ""), JSON.stringify(e1));

  const csv = [
    "nombre;correo;dni;contraseña;aula",
    `Importado Uno T22;import.uno${DOMINIO};${DNI.import1};${CLAVE};${aula.codigoAcceso}`,
    `Importado Dos T22;import.dos${DOMINIO};${DNI.import2};;${aula.codigoAcceso}`,
    `Importado Tres T22;import.tres${DOMINIO};${DNI.import2};;${aula.codigoAcceso}`,
    `Importado Cuatro T22;import.cuatro${DOMINIO};${DNI.alumno};;${aula.codigoAcceso}`,
    `Importado Cinco T22;import.cinco${DOMINIO};12AB;;${aula.codigoAcceso}`,
    `Importado Seis T22;import.seis${DOMINIO};;;${aula.codigoAcceso}`,
  ].join("\n");
  const imp = await pedir(gestor, "/api/gestor/importar", "POST", { csv });
  const res = imp.datos?.resultados ?? [];
  const deLinea = (n) => res.find((r) => r.linea === n);
  check("importación: responde 200", imp.status === 200, JSON.stringify(imp.datos).slice(0, 300));
  check("importación: crea las filas con DNI válido y la que no trae DNI", deLinea(2)?.estado === "creado" && deLinea(3)?.estado === "creado" && deLinea(7)?.estado === "creado", JSON.stringify(res));
  check("importación: DNI repetido dentro del archivo → error en esa fila", deLinea(4)?.estado === "error" && /repite/.test(deLinea(4)?.error ?? ""));
  check("importación: DNI de otra cuenta → error en esa fila", deLinea(5)?.estado === "error" && /otra cuenta/.test(deLinea(5)?.error ?? ""));
  check("importación: DNI mal escrito → error en esa fila", deLinea(6)?.estado === "error" && /8 dígitos/.test(deLinea(6)?.error ?? ""));
  check("importación: el alumno importado entra con su DNI", Boolean(await iniciarSesion(BASE, DNI.import1, CLAVE, otraIp())));
  const resumen = await pedir(gestor, "/api/gestor/resumen");
  check("el panel del gestor muestra el DNI del alumno", resumen.datos?.estudiantes?.some((a) => a.dni === DNI.import1), JSON.stringify(resumen.datos?.estudiantes?.slice(0, 2)));

  console.log("\n— Formulario de inicio de sesión (navegador) —");
  if (!CHROME) {
    console.log("  (omitido: no hay Chrome/Chromium)");
  } else {
    const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
    const navegador = await chromium.launch({ executablePath: CHROME, headless: true });
    try {
      const pagina = await (await navegador.newContext({ extraHTTPHeaders: otraIp() })).newPage();
      pagina.setDefaultNavigationTimeout(180_000);
      pagina.setDefaultTimeout(60_000);
      await pagina.goto(`${BASE}/login`, { waitUntil: "networkidle" });
      check("la etiqueta dice «DNI o correo electrónico»", (await pagina.locator('label[for="email"]').innerText()).includes("DNI o correo"));
      await pagina.fill("#email", DNI.import1);
      await pagina.fill("#password", CLAVE);
      await pagina.click('button[type="submit"]');
      await pagina.waitForURL((u) => !u.pathname.startsWith("/login"), { timeout: 120_000 }).catch(() => {});
      check("escribir el DNI en el formulario abre la sesión", !new URL(pagina.url()).pathname.startsWith("/login"), pagina.url());
    } finally {
      await navegador.close();
    }
  }
} finally {
  await limpiar().catch((e) => console.log("  (limpieza:", String(e), ")"));
  await prisma.$disconnect();
}

console.log(`\nT22 · DNI: ${ok} correctas, ${fallos.length} fallidas`);
if (fallos.length) {
  for (const f of fallos) console.log(`  ✗ ${f}`);
  process.exit(1);
}
