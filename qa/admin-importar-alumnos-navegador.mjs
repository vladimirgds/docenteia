// Pedido de Virrey (21-12-2026): «¿dónde está la carga masiva de estudiantes
// vía Excel/CSV?». Hasta ahora sólo la tenía el gestor del colegio; ahora el
// administrador de la plataforma también la tiene en /admin/aulas, sobre el
// colegio activo, con las MISMAS reglas (lib/gestor/importar-alumnos.ts).
//
// Comprueba: las puertas de la API, el tope max_alumnos (todo o nada), que sin
// colegio elegido la pantalla lo pide, la importación real desde el navegador
// (cuentas, matrícula con origen ADMIN, credenciales, Auditoría), el enlace
// desde Usuarios y las notas del catálogo en Estado.
//
// Crea sus propios datos (prefijo qa-carga-) en una base LOCAL y los borra al
// terminar. Necesita el servidor en marcha y Chrome/Chromium.
//
//   DATABASE_URL=postgresql://…@127.0.0.1:…/… ADMIN_EMAIL=… ADMIN_PASSWORD=… \
//     node qa/admin-importar-alumnos-navegador.mjs

import { existsSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { randomBytes } from "node:crypto";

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
  console.log("✗ Esta prueba crea y borra cuentas: sólo se ejecuta contra una base en localhost.");
  process.exit(1);
}
await exigirServidor();
if (!CHROME) {
  console.log("Carga masiva (admin) · navegador: OMITIDA — no hay Chrome/Chromium.");
  process.exit(0);
}
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
const prisma = new PrismaClient();
const ADMIN_EMAIL = process.env.ADMIN_EMAIL || "admin@mentoriamath.local";
const ADMIN_PASSWORD = process.env.ADMIN_PASSWORD || "Admin-2026";

const PREFIJO = "qa-carga-";
const NOMBRE_COLEGIO = "QA Carga masiva";
const sufijo = randomBytes(3).toString("hex");
const correo = (quien) => `${PREFIJO}${quien}-${sufijo}@local.test`;
const codigo = () => randomBytes(3).toString("hex").toUpperCase();

async function limpiar() {
  const colegios = await prisma.institucion.findMany({ where: { nombre: { startsWith: NOMBRE_COLEGIO } }, select: { id: true } });
  const aulas = await prisma.aula.findMany({ where: { institucionId: { in: colegios.map((c) => c.id) } }, select: { id: true } });
  const usuarios = await prisma.usuario.findMany({ where: { email: { startsWith: PREFIJO } }, select: { id: true } });
  const matriculas = await prisma.matricula.findMany({ where: { aulaId: { in: aulas.map((a) => a.id) } }, select: { id: true } });
  await prisma.logAuditoria.deleteMany({ where: { entidadId: { in: [...usuarios.map((u) => u.id), ...matriculas.map((m) => m.id), ...aulas.map((a) => a.id)] } } });
  await prisma.usuario.deleteMany({ where: { id: { in: usuarios.map((u) => u.id) } } });
  await prisma.aula.deleteMany({ where: { id: { in: aulas.map((a) => a.id) } } });
  await prisma.institucion.deleteMany({ where: { id: { in: colegios.map((c) => c.id) } } });
}

const carpeta = mkdtempSync(path.join(os.tmpdir(), "qa-carga-"));
const navegador = await chromium.launch({ executablePath: CHROME, headless: true });
try {
  await limpiar();

  // ── Datos: un colegio con tope de 3 alumnos y dos aulas ──────────────────
  const colegio = await prisma.institucion.create({ data: { nombre: `${NOMBRE_COLEGIO} ${sufijo}`, maxAlumnos: 3 } });
  const aulaA = await prisma.aula.create({
    data: { nombre: "QA Carga 1A", etapa: "SECUNDARIA", grado: 1, seccion: "A", codigoAcceso: codigo(), institucionId: colegio.id },
  });
  const aulaB = await prisma.aula.create({
    data: { nombre: "QA Carga 1B", etapa: "SECUNDARIA", grado: 1, seccion: "B", codigoAcceso: codigo(), institucionId: colegio.id },
  });
  const otroColegio = await prisma.institucion.create({ data: { nombre: `${NOMBRE_COLEGIO} otro ${sufijo}` } });
  const aulaAjena = await prisma.aula.create({
    data: { nombre: "QA Carga ajena", grado: 1, seccion: "Z", codigoAcceso: codigo(), institucionId: otroColegio.id },
  });

  const cookie = await iniciarSesion(BASE, ADMIN_EMAIL, ADMIN_PASSWORD);
  check("sesión de SUPERADMIN", Boolean(cookie));
  const yo = await prisma.usuario.findUnique({ where: { email: ADMIN_EMAIL }, select: { id: true } });
  const api = (cuerpo, conSesion = cookie) =>
    fetch(`${BASE}/api/admin/importar-alumnos`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(conSesion ? { cookie: conSesion } : {}) },
      body: JSON.stringify(cuerpo),
    });

  // ── API: las puertas ─────────────────────────────────────────────────────
  console.log("\n · API");
  const csvCorto = `nombre;correo\nQA Uno;${correo("api")}\n`;
  const anonimo = await api({ institucionId: colegio.id, csv: csvCorto, aulaId: aulaA.id }, null);
  check("sin sesión, no importa (401)", anonimo.status === 401, String(anonimo.status));
  const cookieDocente = await iniciarSesion(BASE, "docente@mentoriamath.local", "Docente-2026");
  if (cookieDocente) {
    const docente = await api({ institucionId: colegio.id, csv: csvCorto, aulaId: aulaA.id }, cookieDocente);
    check("un docente no puede usar la carga del administrador (403)", docente.status === 403, String(docente.status));
  }
  const sinColegio = await api({ csv: csvCorto, aulaId: aulaA.id });
  check("sin colegio, 400", sinColegio.status === 400, String(sinColegio.status));
  const inventado = await api({ institucionId: "no-existe-123", csv: csvCorto, aulaId: aulaA.id });
  check("con un colegio que no existe, 404", inventado.status === 404, String(inventado.status));
  const ajena = await api({ institucionId: colegio.id, csv: csvCorto, aulaId: aulaAjena.id });
  check("con un aula de OTRO colegio, 404 y nada creado", ajena.status === 404 && !(await prisma.usuario.findUnique({ where: { email: correo("api") } })), String(ajena.status));
  const losDos = await api({ institucionId: colegio.id, csv: csvCorto, xlsx: "UEsDBA==", aulaId: aulaA.id });
  check("CSV y Excel a la vez, 400", losDos.status === 400, String(losDos.status));

  const csvGrande = ["nombre;correo", ...[1, 2, 3, 4].map((n) => `QA Exceso ${n};${correo(`exceso${n}`)}`)].join("\n");
  const exceso = await api({ institucionId: colegio.id, csv: csvGrande, aulaId: aulaA.id });
  const cuerpoExceso = await exceso.json();
  const creadosExceso = await prisma.usuario.count({ where: { email: { startsWith: `${PREFIJO}exceso` } } });
  check("4 alumnos en un colegio de máximo 3: 409 y NO se importa a nadie", exceso.status === 409 && creadosExceso === 0, `${exceso.status} · ${JSON.stringify(cuerpoExceso).slice(0, 160)} · creados ${creadosExceso}`);

  // ── Navegador ────────────────────────────────────────────────────────────
  const contexto = await navegador.newContext({ viewport: { width: 1360, height: 1000 }, acceptDownloads: true });
  const cookies = cookie.split(";").map((par) => {
    const [nombre, ...resto] = par.trim().split("=");
    return { name: nombre, value: resto.join("="), url: BASE };
  });
  await contexto.addCookies(cookies);
  const pagina = await contexto.newPage();
  // La primera visita a cada página compila en el servidor de desarrollo.
  pagina.setDefaultNavigationTimeout(120_000);
  pagina.setDefaultTimeout(60_000);
  const erroresConsola = [];
  pagina.on("pageerror", (e) => erroresConsola.push(String(e)));

  console.log("\n · Sin colegio elegido");
  await contexto.clearCookies();
  await contexto.addCookies(cookies);
  await pagina.goto(`${BASE}/admin/aulas`, { waitUntil: "networkidle" });
  const aviso = pagina.getByTestId("importar-alumnos-admin-aviso");
  check("en Aulas, la tarjeta pide elegir primero el colegio", (await aviso.count()) === 1 && /elige primero el colegio/.test(await aviso.innerText()));

  console.log("\n · Enlace desde Usuarios");
  await pagina.goto(`${BASE}/admin/usuarios`, { waitUntil: "networkidle" });
  const enlace = pagina.getByTestId("enlace-carga-masiva");
  check("Usuarios indica dónde está la carga masiva", /carga masiva/i.test(await enlace.innerText()) && (await enlace.locator("a").getAttribute("href")) === "/admin/aulas");

  console.log("\n · Con el colegio activo");
  await contexto.addCookies([{ name: "mentoria_colegio_admin", value: colegio.id, url: BASE }]);
  await pagina.goto(`${BASE}/admin/aulas`, { waitUntil: "networkidle" });
  const tarjeta = pagina.getByTestId("importar-alumnos-admin");
  await tarjeta.waitFor({ timeout: 30_000 });
  check("aparece la tarjeta «Importar alumnos (Excel o CSV)»", /Importar alumnos \(Excel o CSV\)/.test(await tarjeta.innerText()));
  const opciones = (await tarjeta.locator("#importar-aula option").allTextContents()).map((t) => t.trim());
  check("el aula por defecto ofrece sólo las aulas del colegio", JSON.stringify(opciones.sort()) === JSON.stringify(["QA Carga 1A", "QA Carga 1B"]), opciones.join(" | "));

  const archivo = path.join(carpeta, "alumnos.csv");
  writeFileSync(
    archivo,
    [
      "nombre;correo;contraseña;aula",
      `QA Ana;${correo("ana")};;`,
      `QA Luis;${correo("luis")};Clave-QA-2026;${aulaB.codigoAcceso}`,
      `QA Mal;no-es-un-correo;;`,
    ].join("\n") + "\n",
  );
  await tarjeta.locator("#importar-aula").selectOption(aulaA.id);
  await tarjeta.locator("#importar-archivo").setInputFiles(archivo);
  await tarjeta.getByTestId("importar-alumnos").click();
  const tabla = tarjeta.getByTestId("resultado-importacion");
  await tabla.waitFor({ timeout: 60_000 });
  const textoTabla = await tabla.innerText();
  check("el resultado muestra a Ana en 1A con contraseña generada", /QA Ana[\s\S]*Cuenta creada y matriculada en QA Carga 1A \(contraseña generada\)/.test(textoTabla), textoTabla.slice(0, 300));
  check("…a Luis en 1B (por el código del aula del archivo)", /QA Luis[\s\S]*matriculada en QA Carga 1B/.test(textoTabla));
  const filaMal = tabla.locator("tbody tr").filter({ has: pagina.locator("td:first-child", { hasText: /^4$/ }) });
  check(
    "…y la fila mal escrita (línea 4) como error en rojo, sin frenar a las demás",
    (await filaMal.count()) === 1 && (await filaMal.locator("td.text-red-700").count()) === 1,
    await filaMal.innerText().catch(() => "sin fila 4"),
  );
  const estado = await tarjeta.locator("[role=status]").or(pagina.locator("[data-testid=importar-alumnos-admin] [role=status]")).first().innerText().catch(() => "");
  check("aviso con el resumen (2 cuentas nuevas, 1 fila con error)", /2 cuenta\(s\) nueva\(s\)/.test(estado) && /1 fila\(s\) con error/.test(estado), estado);

  const [descarga] = await Promise.all([
    pagina.waitForEvent("download"),
    tarjeta.getByRole("button", { name: /Descargar credenciales de las cuentas nuevas \(2\)/ }).click(),
  ]);
  const rutaCred = path.join(carpeta, "cred.csv");
  await descarga.saveAs(rutaCred);
  const cred = (await import("node:fs")).readFileSync(rutaCred, "utf8");
  check("se descargan las credenciales de las 2 cuentas nuevas", cred.includes(correo("ana")) && cred.includes("Clave-QA-2026"));

  // ── La base ──────────────────────────────────────────────────────────────
  console.log("\n · La base");
  const ana = await prisma.usuario.findUnique({
    where: { email: correo("ana") },
    include: { matriculas: true, perfilEstudiante: true },
  });
  check("Ana existe como ESTUDIANTE", ana?.rol === "ESTUDIANTE");
  check("…matriculada en 1A con origen ADMIN y creada por el administrador", ana?.matriculas.length === 1 && ana.matriculas[0].aulaId === aulaA.id && ana.matriculas[0].origen === "ADMIN" && ana.matriculas[0].creadoPorId === yo.id, JSON.stringify(ana?.matriculas));
  check("…con el grado del aula en su perfil (Secundaria, 1.º)", ana?.perfilEstudiante?.etapa === "SECUNDARIA" && ana.perfilEstudiante.curso === 1, JSON.stringify(ana?.perfilEstudiante));
  const luis = await prisma.usuario.findUnique({ where: { email: correo("luis") }, include: { matriculas: true } });
  check("Luis matriculado en 1B", luis?.matriculas[0]?.aulaId === aulaB.id);
  const auditoria = await prisma.logAuditoria.findMany({ where: { entidadId: { in: [ana?.id, luis?.id].filter(Boolean) } } });
  check("Auditoría: USUARIO_CREADO de los dos, hecho por el administrador, «por: ADMIN»", auditoria.length === 2 && auditoria.every((a) => a.accion === "USUARIO_CREADO" && a.usuarioId === yo.id && a.datosNuevos?.por === "ADMIN"), JSON.stringify(auditoria.map((a) => [a.accion, a.datosNuevos])));

  console.log("\n · El tope sigue valiendo desde la pantalla");
  const archivo2 = path.join(carpeta, "alumnos2.csv");
  writeFileSync(archivo2, ["nombre;correo", `QA Dos;${correo("dos")}`, `QA Tres;${correo("tres")}`].join("\n") + "\n");
  await tarjeta.locator("#importar-archivo").setInputFiles(archivo2);
  await tarjeta.getByTestId("importar-alumnos").click();
  const avisoTope = pagina.locator("[data-testid=importar-alumnos-admin] [role=status]");
  await pagina.waitForFunction(() => /máximo|cupo|plazas|alumnos/i.test(document.querySelector("[data-testid=importar-alumnos-admin] [role=status]")?.textContent ?? "") && !/Importación terminada/.test(document.querySelector("[data-testid=importar-alumnos-admin] [role=status]")?.textContent ?? ""), null, { timeout: 60_000 });
  const textoTope = await avisoTope.innerText();
  const creadosTope = await prisma.usuario.count({ where: { email: { in: [correo("dos"), correo("tres")] } } });
  check("2 + 2 alumnos con máximo 3: la pantalla lo avisa y no crea a nadie", creadosTope === 0, `${textoTope} · creados ${creadosTope}`);

  console.log("\n · Plantilla CSV con DNI (21-12-2026)");
  const [plantilla] = await Promise.all([pagina.waitForEvent("download"), tarjeta.getByRole("button", { name: "Descargar plantilla" }).click()]);
  const rutaPlantilla = path.join(carpeta, "plantilla.csv");
  await plantilla.saveAs(rutaPlantilla);
  const textoPlantilla = (await import("node:fs")).readFileSync(rutaPlantilla, "utf8").replace(/^\uFEFF/, "");
  check("la plantilla trae Nombre, Correo, DNI, Contraseña y Aula, en ese orden", textoPlantilla.split(/\r?\n/)[0] === "Nombre;Correo;DNI;Contraseña;Aula", textoPlantilla.split(/\r?\n/)[0]);
  const plantillaImportable = path.join(carpeta, "plantilla-propia.csv");
  writeFileSync(plantillaImportable, `Nombre;Correo;DNI;Contraseña;Aula\nQA Dni;${correo("dni")};7${String(Date.now()).slice(-7)};;\n`);
  // Hay plaza para uno (Ana y Luis ocupan 2 de 3).
  await tarjeta.locator("#importar-archivo").setInputFiles(plantillaImportable);
  await tarjeta.getByTestId("importar-alumnos").click();
  await pagina.waitForFunction(() => /Importación terminada/.test(document.querySelector("[data-testid=importar-alumnos-admin] [role=status]")?.textContent ?? ""), null, { timeout: 60_000 });
  const conDni = await prisma.usuario.findUnique({ where: { email: correo("dni") }, select: { dni: true } });
  check("…y un archivo con esa cabecera se importa con su DNI", /^7\d{7}$/.test(conDni?.dni ?? ""), JSON.stringify(conDni));

  console.log("\n · Renombrar un aula (21-12-2026)");
  const filaB = pagina.locator("tr", { hasText: aulaB.codigoAcceso }).first(); // el código no cambia al editar el nombre
  await filaB.getByTestId("renombrar-aula").click();
  await filaB.getByTestId("nombre-aula-nuevo").fill("QA Carga 1.º B Secundaria");
  await filaB.getByTestId("guardar-nombre-aula").click();
  await pagina.locator("text=QA Carga 1.º B Secundaria").first().waitFor({ timeout: 30_000 });
  const renombrada = await prisma.aula.findUnique({ where: { id: aulaB.id }, select: { nombre: true, codigoAcceso: true } });
  check("el administrador renombra el aula desde la tabla", renombrada?.nombre === "QA Carga 1.º B Secundaria" && renombrada.codigoAcceso === aulaB.codigoAcceso, JSON.stringify(renombrada));
  const logRenombre = await prisma.logAuditoria.findFirst({ where: { entidadId: aulaB.id, accion: "AULA_RENOMBRADA" } });
  check("…y queda en Auditoría con el nombre anterior", logRenombre?.datosPrevios?.nombre === "QA Carga 1B" && logRenombre?.datosNuevos?.nombre === "QA Carga 1.º B Secundaria", JSON.stringify(logRenombre));
  const vacio = await fetch(`${BASE}/api/admin/aulas/${aulaB.id}`, { method: "PATCH", headers: { cookie, "Content-Type": "application/json" }, body: JSON.stringify({ nombre: "   " }) });
  check("un nombre vacío no se acepta (400)", vacio.status === 400, String(vacio.status));

  // El gestor del colegio también renombra, sólo aulas de SU colegio.
  const claveGestor = "Gestor-QA-2026";
  await prisma.usuario.create({ data: { email: correo("gestor"), nombre: "QA Gestor", rol: "GESTOR", institucionId: colegio.id, passwordHash: await bcrypt.hash(claveGestor, 10) } });
  const cookieGestor = await iniciarSesion(BASE, correo("gestor"), claveGestor);
  check("sesión del gestor del colegio", Boolean(cookieGestor));
  const patchGestor = (id, cuerpo) => fetch(`${BASE}/api/gestor/aulas/${id}`, { method: "PATCH", headers: { cookie: cookieGestor, "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) });
  const rg = await patchGestor(aulaA.id, { nombre: "QA Carga 1.º A Secundaria" });
  const aulaARen = await prisma.aula.findUnique({ where: { id: aulaA.id }, select: { nombre: true } });
  check("el gestor renombra un aula de su colegio (200)", rg.status === 200 && aulaARen?.nombre === "QA Carga 1.º A Secundaria", `${rg.status} ${aulaARen?.nombre}`);
  const logGestor = await prisma.logAuditoria.findFirst({ where: { entidadId: aulaA.id, accion: "AULA_RENOMBRADA" } });
  check("…queda en Auditoría («por: GESTOR», con el nombre anterior)", logGestor?.datosPrevios?.nombre === "QA Carga 1A" && logGestor?.datosNuevos?.por === "GESTOR", JSON.stringify(logGestor));
  const ajenaGestor = await patchGestor(aulaAjena.id, { nombre: "Intruso" });
  check("…pero no un aula de otro colegio (404)", ajenaGestor.status === 404 && (await prisma.aula.findUnique({ where: { id: aulaAjena.id } }))?.nombre === "QA Carga ajena", String(ajenaGestor.status));
  const paginaGestor = await (await navegador.newContext({ viewport: { width: 1360, height: 900 } })).newPage();
  paginaGestor.setDefaultNavigationTimeout(120_000);
  await paginaGestor.context().addCookies(cookieGestor.split(";").map((par) => {
    const [nombre, ...resto] = par.trim().split("=");
    return { name: nombre, value: resto.join("="), url: BASE };
  }));
  await paginaGestor.goto(`${BASE}/gestor`, { waitUntil: "networkidle" });
  const filaGestor = paginaGestor.locator("[data-testid=aula-gestor]", { hasText: aulaA.codigoAcceso });
  await filaGestor.getByTestId("renombrar-aula").click();
  await filaGestor.getByTestId("nombre-aula-nuevo").fill("QA Carga Primero A");
  await filaGestor.getByTestId("nombre-aula-nuevo").press("Enter");
  await paginaGestor.locator("text=Aula renombrada: QA Carga Primero A.").waitFor({ timeout: 30_000 });
  check("en el panel del gestor, el lápiz renombra el aula (Intro guarda)", (await prisma.aula.findUnique({ where: { id: aulaA.id } }))?.nombre === "QA Carga Primero A");
  await paginaGestor.close();
  const csvGestor = await fetch(`${BASE}/gestor`, { headers: { cookie: cookieGestor } });
  check("el panel del gestor responde", csvGestor.status === 200, String(csvGestor.status));

  console.log("\n · Estado: el catálogo explica qué es");
  await pagina.goto(`${BASE}/admin`, { waitUntil: "networkidle" });
  const textoEstado = await pagina.locator("main").innerText();
  check("la ficha se llama «Preguntas del test diagnóstico» y dice que son fijas", /Preguntas del test diagnóstico/.test(textoEstado) && /Fijas: vienen con la plataforma/.test(textoEstado));
  check("y la nota aclara que eliminar usuarios o aulas no cambia el catálogo", /eliminar usuarios o aulas no lo cambia/.test(textoEstado));

  check("sin errores de JavaScript en la página", erroresConsola.length === 0, erroresConsola.join(" | "));
} catch (e) {
  check("la prueba terminó sin excepciones", false, String(e?.stack ?? e).slice(0, 600));
} finally {
  await navegador.close();
  await limpiar().catch((e) => console.log("  (limpieza)", e.message));
  await prisma.$disconnect();
  rmSync(carpeta, { recursive: true, force: true });
}

console.log("\n═══════════════════════════════════════════════════════════");
console.log(` ${ok} comprobaciones superadas · ${fallos.length} fallidas`);
if (fallos.length) for (const f of fallos) console.log(`   · ${f}`);
console.log("═══════════════════════════════════════════════════════════\n");
process.exit(fallos.length > 0 ? 1 : 0);
