// Pedido de Virrey (18-12-2026) — tres ajustes del panel de administración:
//
//   1. Menú superior con orden lógico (carga → estructura → revisión →
//      ejercicios → aulas → control y vistas).
//   2. Eliminar usuarios: confirmación explícita (escribir el correo), nunca la
//      propia cuenta, registro en Auditoría; con historial NO se borra, se da
//      de baja (suspender).
//   3. Eliminar aulas: confirmación explícita (escribir el código), con trabajo
//      de alumnos NO se borra, se desactiva; registro en Auditoría.
//
// Crea sus propios datos (prefijo qa-elim-) en una base LOCAL y los borra al
// terminar. Necesita el servidor en marcha y Chrome/Chromium.
//
//   DATABASE_URL=postgresql://…@127.0.0.1:…/… ADMIN_EMAIL=… ADMIN_PASSWORD=… \
//     node qa/admin-eliminar-navegador.mjs

import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { randomBytes } from "node:crypto";

import { PrismaClient } from "@prisma/client";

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
  console.log("Eliminar usuarios/aulas · navegador: OMITIDA — no hay Chrome/Chromium.");
  process.exit(0);
}
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
const prisma = new PrismaClient();
const ADMIN_EMAIL = process.env.ADMIN_EMAIL || "admin@mentoriamath.local";
const ADMIN_PASSWORD = process.env.ADMIN_PASSWORD || "Admin-2026";

const PREFIJO = "qa-elim-";
const sufijo = randomBytes(3).toString("hex");
const correo = (quien) => `${PREFIJO}${quien}-${sufijo}@local.test`;
const codigo = () => randomBytes(3).toString("hex").toUpperCase();

async function limpiar() {
  const usuarios = await prisma.usuario.findMany({ where: { email: { startsWith: PREFIJO } }, select: { id: true } });
  const aulas = await prisma.aula.findMany({ where: { nombre: { startsWith: "QA Eliminar" } }, select: { id: true } });
  const ids = [...usuarios.map((u) => u.id), ...aulas.map((a) => a.id)];
  await prisma.aula.deleteMany({ where: { id: { in: aulas.map((a) => a.id) } } });
  await prisma.usuario.deleteMany({ where: { id: { in: usuarios.map((u) => u.id) } } });
  await prisma.logAuditoria.deleteMany({ where: { entidadId: { in: ids } } });
}

const ORDEN_ESPERADO = [
  "Estado", "Colegios", "Usuarios", "Importar paquete", "Temas", "Revisión curricular",
  "Ejercicios", "Aulas", "Auditoría", "Panel Docente", "Panel Directivo",
];

const navegador = await chromium.launch({ executablePath: CHROME, headless: true });
const ids = {};
try {
  await limpiar();

  // ── Datos de prueba ─────────────────────────────────────────────────────
  const inst = await prisma.institucion.findFirst({ select: { id: true } });
  check("hay al menos una institución en la base", Boolean(inst));
  const nuevo = (quien, rol, extra = {}) =>
    prisma.usuario.create({
      data: { email: correo(quien), nombre: `QA Elim ${quien}`, passwordHash: "x", rol, ...extra },
      select: { id: true, email: true, nombre: true },
    });
  const docente = await nuevo("docente", "DOCENTE", { institucionId: inst.id });
  const sinHistorial = await nuevo("sin-historial", "ESTUDIANTE");
  const conHistorial = await nuevo("con-historial", "ESTUDIANTE");
  const aulaVacia = await prisma.aula.create({
    data: { nombre: "QA Eliminar vacía", grado: 1, seccion: "Z", codigoAcceso: codigo(), institucionId: inst.id, docenteId: docente.id },
  });
  const aulaConTrabajo = await prisma.aula.create({
    data: { nombre: "QA Eliminar con trabajo", grado: 1, seccion: "Y", codigoAcceso: codigo(), institucionId: inst.id, docenteId: docente.id },
  });
  await prisma.matricula.create({ data: { aulaId: aulaVacia.id, estudianteId: sinHistorial.id } });
  await prisma.matricula.create({ data: { aulaId: aulaConTrabajo.id, estudianteId: conHistorial.id } });
  const tarea = await prisma.tarea.create({
    data: { titulo: "QA tarea", fechaVencimiento: new Date(Date.now() + 86400000), aulaId: aulaConTrabajo.id, docenteId: docente.id },
  });
  await prisma.entregaTarea.create({ data: { tareaId: tarea.id, estudianteId: conHistorial.id, completada: true } });
  Object.assign(ids, { docente: docente.id, sinHistorial: sinHistorial.id, conHistorial: conHistorial.id });

  const cookie = await iniciarSesion(BASE, ADMIN_EMAIL, ADMIN_PASSWORD);
  check("sesión de SUPERADMIN", Boolean(cookie));
  const yo = await prisma.usuario.findUnique({ where: { email: ADMIN_EMAIL }, select: { id: true } });
  const api = (ruta, metodo = "GET", cuerpo) =>
    fetch(`${BASE}${ruta}`, {
      method: metodo,
      headers: { cookie, ...(cuerpo ? { "Content-Type": "application/json" } : {}) },
      body: cuerpo ? JSON.stringify(cuerpo) : undefined,
    });

  // ── API: las puertas ────────────────────────────────────────────────────
  console.log("\n · API");
  const anonimo = await fetch(`${BASE}/api/admin/usuarios/${sinHistorial.id}`, { method: "DELETE", body: "{}" });
  check("sin sesión, DELETE de usuario no pasa (401)", anonimo.status === 401, String(anonimo.status));
  const propio = await api(`/api/admin/usuarios/${yo.id}`, "DELETE", { confirmacion: ADMIN_EMAIL });
  check("el administrador no puede eliminarse a sí mismo (409)", propio.status === 409, String(propio.status));
  const sinConfirmar = await api(`/api/admin/usuarios/${sinHistorial.id}`, "DELETE", {});
  check("sin confirmación, no borra (400)", sinConfirmar.status === 400, String(sinConfirmar.status));
  const malConfirmado = await api(`/api/admin/usuarios/${sinHistorial.id}`, "DELETE", { confirmacion: "otro@correo.com" });
  check("con un correo que no es el suyo, no borra (409)", malConfirmado.status === 409, String(malConfirmado.status));
  const historial = await api(`/api/admin/usuarios/${conHistorial.id}`, "DELETE", { confirmacion: conHistorial.email });
  const cuerpoHistorial = await historial.json();
  check("un alumno con entregas no se borra: 409 usuario_con_historial", historial.status === 409 && cuerpoHistorial.codigo === "usuario_con_historial", JSON.stringify(cuerpoHistorial));
  const docenteConTareas = await api(`/api/admin/usuarios/${docente.id}`, "DELETE", { confirmacion: docente.email });
  check("un docente con tareas asignadas tampoco se borra (409)", docenteConTareas.status === 409, String(docenteConTareas.status));
  const aulaMal = await api(`/api/admin/aulas/${aulaVacia.id}`, "DELETE", { confirmacion: "NOPE00" });
  check("un aula no se borra con un código equivocado (409)", aulaMal.status === 409, String(aulaMal.status));
  const aulaTrabajo = await api(`/api/admin/aulas/${aulaConTrabajo.id}`, "DELETE", { confirmacion: aulaConTrabajo.codigoAcceso });
  const cuerpoAula = await aulaTrabajo.json();
  check("un aula con trabajo de alumnos no se borra: 409 aula_con_trabajo", aulaTrabajo.status === 409 && cuerpoAula.codigo === "aula_con_trabajo", JSON.stringify(cuerpoAula));
  check("…y sigue intacta", Boolean(await prisma.aula.findUnique({ where: { id: aulaConTrabajo.id } })));

  // ── Navegador ───────────────────────────────────────────────────────────
  const contexto = await navegador.newContext({ viewport: { width: 1360, height: 1000 } });
  await contexto.addCookies(cookie.split(";").map((par) => {
    const [nombre, ...resto] = par.trim().split("=");
    return { name: nombre, value: resto.join("="), url: BASE };
  }));
  const pagina = await contexto.newPage();
  const erroresConsola = [];
  pagina.on("pageerror", (e) => erroresConsola.push(String(e)));

  console.log("\n · 1. Menú");
  await pagina.goto(`${BASE}/admin/usuarios`, { waitUntil: "networkidle" });
  const menu = (await pagina.locator("nav a[href^='/admin'], nav a[href='/docente'], nav a[href='/director']").allTextContents()).map((t) => t.trim());
  check("el menú sigue el orden del flujo de trabajo", JSON.stringify(menu) === JSON.stringify(ORDEN_ESPERADO), menu.join(" | "));

  console.log("\n · 2. Usuarios");
  await pagina.getByLabel("Buscar").fill(ADMIN_EMAIL);
  const filaYo = pagina.locator("tr", { hasText: ADMIN_EMAIL });
  await filaYo.waitFor();
  check("en la fila propia («tú»), «Eliminar» está deshabilitado", await filaYo.getByTestId("eliminar-usuario").isDisabled());

  await pagina.getByLabel("Buscar").fill(sinHistorial.email);
  const filaA = pagina.locator("tr", { hasText: sinHistorial.email });
  await filaA.waitFor();
  await filaA.getByTestId("eliminar-usuario").click();
  const dialogo = pagina.getByTestId("confirmar-eliminacion");
  await dialogo.getByLabel(/escribe el correo/).waitFor();
  check("la confirmación explica qué pasa (matrícula y Auditoría)", /Deja de estar matriculado en 1 aula/.test(await dialogo.innerText()) && /Auditoría/.test(await dialogo.innerText()));
  const botonEliminar = dialogo.getByTestId("confirmar-eliminar");
  check("«Eliminar definitivamente» empieza deshabilitado", await botonEliminar.isDisabled());
  await dialogo.getByLabel(/escribe el correo/).fill("no-es-el-correo@x.com");
  check("…y sigue deshabilitado con un correo distinto", await botonEliminar.isDisabled());
  await dialogo.getByLabel(/escribe el correo/).fill(sinHistorial.email.toUpperCase());
  check("se habilita al escribir el correo (sin importar mayúsculas)", await botonEliminar.isEnabled());
  await botonEliminar.click();
  await dialogo.waitFor({ state: "detached" });
  await pagina.getByText(/Se eliminó la cuenta de/).waitFor();
  check("la fila desaparece de la tabla", (await filaA.count()) === 0);
  check("la cuenta ya no existe en la base", !(await prisma.usuario.findUnique({ where: { id: sinHistorial.id } })));
  check("su matrícula se fue con ella, el aula sigue", (await prisma.matricula.count({ where: { estudianteId: sinHistorial.id } })) === 0 && Boolean(await prisma.aula.findUnique({ where: { id: aulaVacia.id } })));
  const logUsuario = await prisma.logAuditoria.findFirst({ where: { accion: "USUARIO_ELIMINADO", entidadId: sinHistorial.id } });
  check("Auditoría: USUARIO_ELIMINADO con quién lo hizo y el correo borrado", logUsuario?.usuarioId === yo.id && logUsuario?.datosPrevios?.email === sinHistorial.email);

  await pagina.getByLabel("Buscar").fill(conHistorial.email);
  const filaB = pagina.locator("tr", { hasText: conHistorial.email });
  await filaB.waitFor();
  await filaB.getByTestId("eliminar-usuario").click();
  await pagina.getByTestId("bloqueo-eliminacion").waitFor();
  check("con historial, explica por qué no se borra (1 entrega)", /1 entrega/.test(await pagina.getByTestId("bloqueo-eliminacion").innerText()));
  check("…y no ofrece «Eliminar definitivamente»", (await pagina.getByTestId("confirmar-eliminar").count()) === 0);
  await pagina.getByTestId("alternativa-eliminacion").click();
  await pagina.getByText(/quedó dado de baja/).waitFor();
  const b = await prisma.usuario.findUnique({ where: { id: conHistorial.id }, select: { activo: true } });
  check("«Dar de baja» suspende la cuenta y la conserva", b && b.activo === false);
  check("…con su entrega intacta", (await prisma.entregaTarea.count({ where: { estudianteId: conHistorial.id } })) === 1);
  check("Auditoría: CUENTA_SUSPENDIDA", Boolean(await prisma.logAuditoria.findFirst({ where: { accion: "CUENTA_SUSPENDIDA", entidadId: conHistorial.id } })));

  console.log("\n · 3. Aulas");
  await pagina.goto(`${BASE}/admin/aulas`, { waitUntil: "networkidle" });
  const filaY = pagina.locator("tr", { hasText: "QA Eliminar con trabajo" });
  await filaY.getByTestId("eliminar-aula").click();
  await pagina.getByTestId("bloqueo-eliminacion").waitFor();
  check("aula con trabajo: explica por qué no se borra", /1 entrega/.test(await pagina.getByTestId("bloqueo-eliminacion").innerText()));
  await pagina.getByTestId("alternativa-eliminacion").click();
  await pagina.getByText(/quedó desactivada/).waitFor();
  const y = await prisma.aula.findUnique({ where: { id: aulaConTrabajo.id }, select: { activa: true } });
  check("«Desactivar el aula» la cierra y la conserva", y && y.activa === false);
  check("Auditoría: AULA_DESACTIVADA", Boolean(await prisma.logAuditoria.findFirst({ where: { accion: "AULA_DESACTIVADA", entidadId: aulaConTrabajo.id } })));

  const filaX = pagina.locator("tr", { hasText: "QA Eliminar vacía" });
  await filaX.getByTestId("eliminar-aula").click();
  const dialogoAula = pagina.getByTestId("confirmar-eliminacion");
  await dialogoAula.getByLabel(/escribe el código/).waitFor();
  check("«Eliminar definitivamente» del aula empieza deshabilitado", await dialogoAula.getByTestId("confirmar-eliminar").isDisabled());
  await dialogoAula.getByLabel(/escribe el código/).fill(aulaVacia.codigoAcceso);
  await dialogoAula.getByTestId("confirmar-eliminar").click();
  await pagina.getByText(/Se eliminó el aula/).waitFor();
  check("el aula vacía ya no existe", !(await prisma.aula.findUnique({ where: { id: aulaVacia.id } })));
  check("Auditoría: AULA_ELIMINADA", Boolean(await prisma.logAuditoria.findFirst({ where: { accion: "AULA_ELIMINADA", entidadId: aulaVacia.id } })));
  const filaFuera = await pagina.locator("tr", { hasText: "QA Eliminar vacía" }).waitFor({ state: "detached", timeout: 15000 }).then(() => true, () => false);
  check("la fila del aula eliminada desaparece de la tabla", filaFuera);

  console.log("\n · Auditoría");
  await pagina.goto(`${BASE}/admin/auditoria`, { waitUntil: "networkidle" });
  await pagina.getByText("Aula eliminada").first().waitFor({ timeout: 15000 }).catch(() => {});
  const textoAuditoria = await pagina.locator("main").innerText();
  check("la pantalla de Auditoría muestra «Usuario eliminado», «Aula eliminada» y «Aula desactivada»",
    /Usuario eliminado/.test(textoAuditoria) && /Aula eliminada/.test(textoAuditoria) && /Aula desactivada/.test(textoAuditoria));

  check("sin errores de JavaScript en el navegador", erroresConsola.length === 0, erroresConsola.join(" | "));
} catch (e) {
  check("la prueba terminó sin excepciones", false, String(e?.stack ?? e));
} finally {
  await navegador.close();
  await limpiar().catch(() => {});
  await prisma.$disconnect();
}

console.log(`\nEliminar usuarios/aulas y menú: ${ok} correctas, ${fallos.length} fallidas`);
process.exit(fallos.length ? 1 : 0);
