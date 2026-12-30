// T17 — El GESTOR ACADÉMICO elimina aulas de SU colegio (pedido del cliente,
// 14-12-2026), sobre el MANEJADOR REAL de `DELETE /api/gestor/aulas/[id]`.
//
//   INGESTA_PGLITE_DIR=<carpeta FUERA del proyecto con node_modules/@electric-sql/{pglite,pglite-socket}> \
//   node --experimental-transform-types --no-warnings qa/t17-gestor-eliminar-aula.mjs
//
// PGlite en memoria con TODAS las migraciones del repositorio; sólo `@/auth` se
// sustituye (qa/s1-cargador.mjs). Datos sintéticos.
//
// Qué se prueba:
//   · Se elimina: aula vacía; aula con matrículas (las cuentas se conservan);
//     aula con tareas en las que nadie trabajó. Queda en la auditoría.
//   · NO se elimina (409 aula_con_trabajo, sin tocar nada): aula con una
//     entrega, con un intento o con una sesión de tutoría.
//   · Autorización: otro colegio → 404; docente, director, alumno → 403; sin
//     sesión → 401; gestor suspendido → 401.
//   · Respuestas sin detalles internos.

import { readFileSync, readdirSync } from "node:fs";
import { createRequire, register } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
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
function fin(omitida = false) {
  console.log(`\nT17 · el gestor elimina aulas: ${ok} correctas, ${fallos.length} fallidas${omitida ? " (parte de base de datos OMITIDA)" : ""}`);
  process.exit(fallos.length ? 1 : 0);
}

const DIR = process.env.INGESTA_PGLITE_DIR;
if (!DIR) {
  console.log("\n · Base de datos: OMITIDA — falta INGESTA_PGLITE_DIR.");
  fin(true);
}
if (path.resolve(DIR).toLowerCase().startsWith(RAIZ.toLowerCase())) {
  check("INGESTA_PGLITE_DIR está FUERA del proyecto", false);
  fin();
}
const reqPg = createRequire(path.join(path.resolve(DIR), "package.json"));
const { PGlite } = reqPg("@electric-sql/pglite");
const { PGLiteSocketServer } = reqPg("@electric-sql/pglite-socket");

console.log("\n · P. PGlite desechable con TODAS las migraciones del repositorio");
const db = new PGlite();
let falloMig = null;
const dirMig = path.join(RAIZ, "prisma", "migrations");
for (const m of readdirSync(dirMig).filter((d) => /^\d/.test(d)).sort()) {
  try {
    await db.exec(readFileSync(path.join(dirMig, m, "migration.sql"), "utf8"));
  } catch (e) {
    falloMig = `${m}: ${e.message}`;
    break;
  }
}
check("todas las migraciones se aplican en una base vacía", falloMig === null, falloMig ?? "");
if (falloMig) fin();
const servidor = new PGLiteSocketServer({ db, port: 0, host: "127.0.0.1" });
await servidor.start();
const URL_LOCAL = `postgresql://postgres:local@127.0.0.1:${servidor.server.address().port}/postgres?sslmode=disable&connection_limit=1`;

register("./s1-cargador.mjs", import.meta.url);
const { PrismaClient } = createRequire(path.join(RAIZ, "package.json"))("@prisma/client");
const prisma = new PrismaClient({ datasources: { db: { url: URL_LOCAL } } });
globalThis.prisma = prisma;

const id = (x) => `${x}-t17`;
let codigo = 0;
try {
  // ── Datos sintéticos ────────────────────────────────────────────────────
  await prisma.institucion.createMany({ data: [{ id: id("colA"), nombre: "Colegio A T17" }, { id: id("colB"), nombre: "Colegio B T17" }] });
  const ROLES = { gA: ["GESTOR", "colA"], gB: ["GESTOR", "colB"], gSusp: ["GESTOR", "colA"], doc: ["DOCENTE", "colA"], dir: ["DIRECTOR", "colA"], al1: ["ESTUDIANTE", null], al2: ["ESTUDIANTE", null] };
  await prisma.usuario.createMany({
    data: Object.entries(ROLES).map(([k, [rol, col]]) => ({ id: id(k), email: `${k}.t17@ejemplo.invalid`, passwordHash: "x", nombre: k, rol, institucionId: col ? id(col) : null, activo: k !== "gSusp" })),
  });
  const AULAS = ["vacia", "matric", "tareaSin", "conEntrega", "conIntento", "conTutoria", "otra", "authz"];
  for (const [i, k] of AULAS.entries()) {
    await prisma.aula.create({ data: { id: id(k), nombre: `Aula ${k}`, grado: 1, seccion: String.fromCharCode(65 + i), codigoAcceso: `T17${k.toUpperCase()}`.slice(0, 12), etapa: "SECUNDARIA", institucionId: id("colA"), docenteId: id("doc") } });
  }
  await prisma.matricula.createMany({ data: [{ aulaId: id("matric"), estudianteId: id("al1") }, { aulaId: id("matric"), estudianteId: id("al2") }, { aulaId: id("conEntrega"), estudianteId: id("al1") }] });
  const tarea = (aula) => prisma.tarea.create({ data: { id: id(`t-${aula}`), titulo: `Tarea ${aula}`, fechaVencimiento: new Date(Date.now() + 864e5), aulaId: id(aula), docenteId: id("doc") } });
  for (const a of ["tareaSin", "conEntrega", "conIntento", "conTutoria"]) await tarea(a);
  await prisma.entregaTarea.create({ data: { tareaId: id("t-conEntrega"), estudianteId: id("al1") } });
  await prisma.intentoTarea.create({ data: { tareaId: id("t-conIntento"), estudianteId: id("al1"), numero: 1 } });
  await prisma.sesionTutoria.create({ data: { tareaId: id("t-conTutoria"), estudianteId: id("al1") } });

  // ── Ruta real ───────────────────────────────────────────────────────────
  const { DELETE } = await import(pathToFileURL(path.join(RAIZ, "app/api/gestor/aulas/[id]/route.ts")).href);
  const eliminar = async (quien, aula) => {
    globalThis.__s1Sesion = quien ? { user: { id: id(quien), rol: ROLES[quien][0], name: quien, institucionId: null } } : null;
    const res = await DELETE(new Request("http://local.invalid/api/gestor/aulas/x", { method: "DELETE" }), { params: Promise.resolve({ id: id(aula) }) });
    const texto = await res.text();
    let json = null;
    try { json = JSON.parse(texto); } catch {}
    return { status: res.status, json, texto };
  };
  const existe = async (aula) => Boolean(await prisma.aula.findUnique({ where: { id: id(aula) }, select: { id: true } }));
  const sinFiltrar = (r) => !/prisma|P20\d\d|SELECT|stack|postgres/i.test(r.texto);

  console.log("\n · A. Se elimina un aula SIN trabajo de alumnos");
  {
    const r = await eliminar("gA", "vacia");
    check("aula vacía → 200 y ya no existe", r.status === 200 && r.json?.ok === true && !(await existe("vacia")), `${r.status} ${r.texto.slice(0, 160)}`);
    const log = await prisma.logAuditoria.findFirst({ where: { entidadId: id("vacia"), accion: "AULA_ELIMINADA" } });
    check("  …queda en la auditoría (quién, nombre, código)", log?.usuarioId === id("gA") && log?.datosNuevos?.nombre === "Aula vacia" && log?.datosNuevos?.por === "GESTOR" && typeof log?.datosNuevos?.codigoAcceso === "string");
    const r2 = await eliminar("gA", "vacia");
    check("eliminarla otra vez → 404", r2.status === 404, `${r2.status}`);

    const m = await eliminar("gA", "matric");
    check("aula con 2 matrículas y sin trabajo → 200, informa 2 matrículas", m.status === 200 && m.json?.matriculas === 2 && !(await existe("matric")), `${m.status} ${m.texto.slice(0, 160)}`);
    check("  …las matrículas se van, las CUENTAS de los alumnos se conservan",
      (await prisma.matricula.count({ where: { aulaId: id("matric") } })) === 0 && (await prisma.usuario.count({ where: { id: { in: [id("al1"), id("al2")] } } })) === 2);
    check("  …el alumno sigue matriculado en sus otras aulas", (await prisma.matricula.count({ where: { estudianteId: id("al1") } })) === 1);

    const t = await eliminar("gA", "tareaSin");
    check("aula con una tarea en la que nadie trabajó → 200, la tarea se va", t.status === 200 && t.json?.tareas === 1 && !(await existe("tareaSin")) && !(await prisma.tarea.findUnique({ where: { id: id("t-tareaSin") } })), `${t.status} ${t.texto.slice(0, 160)}`);
  }

  console.log("\n · B. NO se elimina un aula CON trabajo de alumnos (409, sin tocar nada)");
  for (const [aula, tabla, campo] of [["conEntrega", "entregaTarea", "entregas"], ["conIntento", "intentoTarea", "intentos"], ["conTutoria", "sesionTutoria", "sesiones"]]) {
    const r = await eliminar("gA", aula);
    check(`${aula} → 409 aula_con_trabajo, con el recuento`, r.status === 409 && r.json?.codigo === "aula_con_trabajo" && r.json?.trabajo?.[campo] === 1, `${r.status} ${r.texto.slice(0, 200)}`);
    check(`  …el aula, su tarea y el trabajo siguen ahí`, (await existe(aula)) && Boolean(await prisma.tarea.findUnique({ where: { id: id(`t-${aula}`) } })) && (await prisma[tabla].count({ where: { tareaId: id(`t-${aula}`) } })) === 1);
    check(`  …el mensaje propone desactivarla y no filtra detalles internos`, /Desactívala/.test(r.json?.error ?? "") && sinFiltrar(r));
  }
  check("con trabajo: no queda registro AULA_ELIMINADA", (await prisma.logAuditoria.count({ where: { accion: "AULA_ELIMINADA", entidadId: { in: [id("conEntrega"), id("conIntento"), id("conTutoria")] } } })) === 0);
  check("…y las matrículas del aula con entrega siguen", (await prisma.matricula.count({ where: { aulaId: id("conEntrega") } })) === 1);

  console.log("\n · C. Autorización");
  {
    const b = await eliminar("gB", "otra");
    check("gestor de OTRO colegio → 404 (como si no existiera) y el aula sigue", b.status === 404 && (await existe("otra")), `${b.status}`);
    for (const quien of ["doc", "dir", "al1"]) {
      const r = await eliminar(quien, "authz");
      check(`${ROLES[quien][0]} → 403 y el aula sigue`, r.status === 403 && (await existe("authz")), `${r.status}`);
    }
    const s = await eliminar(null, "authz");
    check("sin sesión → 401", s.status === 401 && (await existe("authz")), `${s.status}`);
    const susp = await eliminar("gSusp", "authz");
    check("gestor suspendido → 401", susp.status === 401 && (await existe("authz")), `${susp.status}`);
    const ok2 = await eliminar("gA", "authz");
    check("control: el gestor de SU colegio sí la elimina", ok2.status === 200 && !(await existe("authz")), `${ok2.status}`);
  }
} catch (e) {
  codigo = 1;
  check("la prueba se ejecuta sin errores", false, e?.stack?.split("\n").slice(0, 3).join(" | ") ?? String(e));
} finally {
  await prisma.$disconnect();
  await servidor.stop();
  await db.close();
}
if (codigo) fin();
fin();
