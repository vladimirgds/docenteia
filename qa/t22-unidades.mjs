// T22 · BLOQUE D — EL DIRECTOR ACTIVA O DESACTIVA UNIDADES DE SU COLEGIO.
//
//   DATABASE_URL=<base DESECHABLE local, ya migrada> BASE_URL=http://localhost:3000 \
//   ADMIN_EMAIL=… ADMIN_PASSWORD=… \
//     node --experimental-strip-types --no-warnings qa/t22-unidades.mjs
//
// IC §C: «Director/Coordinador (activa/desactiva unidades según su sílabo)».
// Dos colegios con un alumno cada uno y un tema del catálogo (con subtema y
// una explicación publicada). El director de Norte lo desactiva: el alumno de
// Norte deja de verlo (lección y explicaciones), el de Sur lo sigue viendo y
// no se borra nada. Comprueba también permisos, auditoría, el borrado en
// cascada y la pantalla real del director.

import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

import { PrismaClient } from "@prisma/client";
import bcrypt from "bcryptjs";

import { BASE_URL as BASE, exigirServidor } from "./base-url.mjs";
import { iniciarSesion } from "./sesion.mjs";
import { conDescendientes } from "../lib/colegio/unidades.ts";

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

console.log("\n— Lógica (sin servidor) —");
const arbol = [
  { id: "a", padreId: null },
  { id: "a1", padreId: "a" },
  { id: "a11", padreId: "a1" },
  { id: "b", padreId: null },
];
check("desactivar un tema oculta también sus subtemas (todos los niveles)", [...conDescendientes(["a"], arbol)].sort().join() === "a,a1,a11");
check("desactivar un subtema no toca a su padre ni a otros temas", [...conDescendientes(["a1"], arbol)].sort().join() === "a1,a11");

const url = process.env.DIRECT_URL || process.env.DATABASE_URL || "";
if (!["127.0.0.1", "localhost"].includes(new URL(url || "postgresql://x@invalido/x").hostname)) {
  console.log("✗ Esta prueba crea y borra datos de prueba: sólo se ejecuta contra una base en localhost.");
  process.exit(1);
}
await exigirServidor();
const prisma = new PrismaClient();
const PREFIJO = "QA-T22U";
const DOMINIO = "@t22u.qa.local";
const CLAVE = "Clave-QA-T22";
let ip = 10;
const otraIp = () => ({ "x-forwarded-for": `10.24.0.${ip++}` });

async function limpiar() {
  const ids = (await prisma.institucion.findMany({ where: { nombre: { startsWith: PREFIJO } }, select: { id: true } })).map((c) => c.id);
  const temas = (await prisma.nodoConocimiento.findMany({ where: { titulo: { startsWith: PREFIJO } }, select: { id: true } })).map((t) => t.id);
  await prisma.logAuditoria.deleteMany({ where: { OR: [{ usuario: { email: { endsWith: DOMINIO } } }, { entidadId: { in: temas } }] } });
  await prisma.procedimiento.deleteMany({ where: { nodoId: { in: temas } } });
  await prisma.nodoConocimiento.deleteMany({ where: { id: { in: temas }, padreId: { not: null } } });
  await prisma.nodoConocimiento.deleteMany({ where: { id: { in: temas } } });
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
const html = async (cookie, ruta) => (await fetch(`${BASE}${ruta}`, { headers: { cookie } })).text();

try {
  await limpiar();
  const hash = await bcrypt.hash(CLAVE, 10);
  const sufijo = Date.now().toString(36);
  const tema = await prisma.nodoConocimiento.create({
    data: { clave: `qa-t22u-${sufijo}`, titulo: `${PREFIJO} Conjuntos`, estado: "PUBLICADO", orden: -100 },
  });
  const subtema = await prisma.nodoConocimiento.create({
    data: { clave: `qa-t22u-sub-${sufijo}`, titulo: `${PREFIJO} Unión de conjuntos`, estado: "PUBLICADO", padreId: tema.id },
  });
  const crearColegio = async (etiqueta) => {
    const colegio = await prisma.institucion.create({ data: { nombre: `${PREFIJO} ${etiqueta}` } });
    const m = etiqueta.toLowerCase();
    const director = await prisma.usuario.create({ data: { nombre: `Director ${etiqueta}`, email: `director.${m}${DOMINIO}`, passwordHash: hash, rol: "DIRECTOR", institucionId: colegio.id } });
    const docente = await prisma.usuario.create({ data: { nombre: `Docente ${etiqueta}`, email: `docente.${m}${DOMINIO}`, passwordHash: hash, rol: "DOCENTE", institucionId: colegio.id } });
    const alumno = await prisma.usuario.create({
      data: { nombre: `Alumno ${etiqueta}`, email: `alumno.${m}${DOMINIO}`, passwordHash: hash, rol: "ESTUDIANTE", perfilEstudiante: { create: { etapa: "SECUNDARIA", curso: 1, nivelActual: "BASICO", metadatos: {} } } },
    });
    const aula = await prisma.aula.create({
      data: { nombre: `Aula ${etiqueta} T22U`, grado: 1, seccion: "A", etapa: "SECUNDARIA", codigoAcceso: `U${m.slice(0, 2).toUpperCase()}${sufijo.slice(-5).toUpperCase()}`, institucionId: colegio.id, docenteId: docente.id },
    });
    await prisma.matricula.create({ data: { aulaId: aula.id, estudianteId: alumno.id, origen: "ADMIN" } });
    return { colegio, director, docente, alumno };
  };
  const norte = await crearColegio("Norte");
  const sur = await crearColegio("Sur");
  const explicacion = await prisma.procedimiento.create({
    data: {
      nodoId: subtema.id,
      titulo: `${PREFIJO} Explicación de la unión`,
      ejemplo: "A ∪ B",
      pasos: [{ explica: "Juntamos los elementos", escribe: "A ∪ B", tipo: "transformacion" }],
      estado: "PUBLICADO",
      ambito: "MAESTRO",
    },
  });

  const directorNorte = await iniciarSesion(BASE, `director.norte${DOMINIO}`, CLAVE, otraIp());
  const alumnoNorte = await iniciarSesion(BASE, `alumno.norte${DOMINIO}`, CLAVE, otraIp());
  const alumnoSur = await iniciarSesion(BASE, `alumno.sur${DOMINIO}`, CLAVE, otraIp());
  const docenteNorte = await iniciarSesion(BASE, `docente.norte${DOMINIO}`, CLAVE, otraIp());
  check("sesiones de prueba", Boolean(directorNorte && alumnoNorte && alumnoSur && docenteNorte));

  console.log("\n— Antes: todo activo (sin filas) —");
  check("el alumno de Norte ve el tema en la lección", (await html(alumnoNorte, "/estudiante/leccion")).includes(tema.titulo));
  const lista = await pedir(directorNorte, "/api/director/unidades");
  const fila = lista.datos?.unidades?.find((u) => u.id === tema.id);
  check("el director ve el tema con su subtema, activos", fila?.activo === true && fila?.subtemas?.[0]?.activo === true, JSON.stringify(fila));

  console.log("\n— Permisos —");
  check("un DOCENTE no puede cambiarlo (403)", (await pedir(docenteNorte, "/api/director/unidades", "PUT", { nodoId: tema.id, activo: false })).status === 403);
  check("un ALUMNO tampoco (403)", (await pedir(alumnoNorte, "/api/director/unidades", "PUT", { nodoId: tema.id, activo: false })).status === 403);
  const propioSur = await prisma.nodoConocimiento.create({ data: { clave: `qa-t22u-sur-${sufijo}`, titulo: `${PREFIJO} Tema propio de Sur`, estado: "PUBLICADO", institucionId: sur.colegio.id } });
  check("un tema propio de OTRO colegio no existe para él (404)", (await pedir(directorNorte, "/api/director/unidades", "PUT", { nodoId: propioSur.id, activo: false })).status === 404);
  check("…ni aparece en su lista", !lista.datos?.unidades?.some((u) => u.id === propioSur.id));

  console.log("\n— El director de Norte desactiva el tema —");
  const r = await pedir(directorNorte, "/api/director/unidades", "PUT", { nodoId: tema.id, activo: false });
  check("desactivar responde 200", r.status === 200, JSON.stringify(r));
  check("queda en la auditoría", (await prisma.logAuditoria.count({ where: { entidadId: tema.id, accion: "UNIDAD_DESACTIVADA" } })) === 1);
  const lecNorte = await html(alumnoNorte, "/estudiante/leccion");
  check("el alumno de Norte ya no lo ve en la lección", !lecNorte.includes(tema.titulo));
  check("…ni la explicación de su subtema en la pizarra", !(await html(alumnoNorte, "/estudiante/pizarra")).includes(explicacion.titulo));
  check("el alumno de Sur lo sigue viendo", (await html(alumnoSur, "/estudiante/leccion")).includes(tema.titulo));
  check("…y su explicación también", (await html(alumnoSur, "/estudiante/pizarra")).includes(explicacion.titulo));
  check("no se borró nada: el tema, el subtema y la explicación siguen", (await prisma.nodoConocimiento.count({ where: { id: { in: [tema.id, subtema.id] } } })) === 2 && Boolean(await prisma.procedimiento.findUnique({ where: { id: explicacion.id } })));

  console.log("\n— Reactivar —");
  await pedir(directorNorte, "/api/director/unidades", "PUT", { nodoId: tema.id, activo: true });
  check("al reactivarlo el alumno de Norte lo vuelve a ver", (await html(alumnoNorte, "/estudiante/leccion")).includes(tema.titulo));
  await pedir(directorNorte, "/api/director/unidades", "PUT", { nodoId: subtema.id, activo: false });
  const lec2 = await html(alumnoNorte, "/estudiante/leccion");
  check("desactivar sólo el subtema deja el tema y quita la explicación del subtema", lec2.includes(tema.titulo) && !(await html(alumnoNorte, "/estudiante/pizarra")).includes(explicacion.titulo));

  console.log("\n— Base de datos —");
  let duplicada = false;
  try {
    await prisma.institucionTema.create({ data: { institucionId: norte.colegio.id, nodoId: subtema.id, activo: true } });
  } catch {
    duplicada = true;
  }
  check("una segunda fila del mismo colegio y tema se rechaza", duplicada);
  await prisma.institucion.delete({ where: { id: sur.colegio.id } }).catch(() => {});
  await prisma.institucionTema.create({ data: { institucionId: norte.colegio.id, nodoId: propioSur.id, activo: false } }).catch(() => {});
  const antes = await prisma.institucionTema.count({ where: { institucionId: norte.colegio.id } });
  await prisma.aula.deleteMany({ where: { institucionId: norte.colegio.id } });
  await prisma.usuario.updateMany({ where: { institucionId: norte.colegio.id }, data: { institucionId: null } });
  await prisma.institucion.delete({ where: { id: norte.colegio.id } });
  check("borrar el colegio borra sus activaciones (CASCADE)", antes > 0 && (await prisma.institucionTema.count({ where: { institucionId: norte.colegio.id } })) === 0);
} finally {
  await limpiar().catch((e) => console.log("  (limpieza:", String(e), ")"));
}

console.log("\n— Pantalla del director (navegador) —");
if (!CHROME) {
  console.log("  (omitido: no hay Chrome/Chromium)");
} else {
  const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
  const hash = await bcrypt.hash(CLAVE, 10);
  const sufijo = Date.now().toString(36);
  const colegio = await prisma.institucion.create({ data: { nombre: `${PREFIJO} Pantalla` } });
  await prisma.usuario.create({ data: { nombre: "Directora Pantalla", email: `director.pantalla${DOMINIO}`, passwordHash: hash, rol: "DIRECTOR", institucionId: colegio.id } });
  const tema = await prisma.nodoConocimiento.create({ data: { clave: `qa-t22u-p-${sufijo}`, titulo: `${PREFIJO} Funciones`, estado: "PUBLICADO", orden: -100 } });
  const navegador = await chromium.launch({ executablePath: CHROME, headless: true });
  try {
    const cookie = await iniciarSesion(BASE, `director.pantalla${DOMINIO}`, CLAVE, otraIp());
    const contexto = await navegador.newContext({ viewport: { width: 1280, height: 1000 } });
    await contexto.addCookies(
      cookie.split(";").map((par) => {
        const [nombre, ...resto] = par.trim().split("=");
        return { name: nombre, value: resto.join("="), url: BASE };
      }),
    );
    const pagina = await contexto.newPage();
    pagina.setDefaultNavigationTimeout(180_000);
    pagina.setDefaultTimeout(60_000);
    const errores = [];
    pagina.on("pageerror", (e) => errores.push(String(e)));
    await pagina.goto(`${BASE}/director/colegio`, { waitUntil: "networkidle" });
    const unidad = pagina.getByTestId("unidad").filter({ hasText: tema.titulo });
    check("la pantalla lista el tema, activo", (await unidad.getAttribute("data-activa")) === "true");
    await unidad.getByTestId("interruptor-unidad").first().click();
    await pagina.getByTestId("aviso-unidades").filter({ hasText: "ya no se ofrece" }).waitFor();
    const filaBd = await prisma.institucionTema.findUnique({ where: { institucionId_nodoId: { institucionId: colegio.id, nodoId: tema.id } } });
    check("el interruptor lo desactiva en la base", filaBd?.activo === false, JSON.stringify(filaBd));
    check("sin errores de JavaScript", errores.length === 0, errores.join(" | "));
  } finally {
    await navegador.close();
    await limpiar().catch(() => {});
  }
}
await prisma.$disconnect();

console.log(`\nT22 · unidades: ${ok} correctas, ${fallos.length} fallidas`);
if (fallos.length) {
  for (const f of fallos) console.log(`  ✗ ${f}`);
  process.exit(1);
}
