// T22 · BLOQUE E — COPY-ON-WRITE POR COLEGIO Y «RESTAURAR VERSIÓN ORIGINAL».
//
//   DATABASE_URL=<base DESECHABLE local, ya migrada> BASE_URL=http://localhost:3000 \
//     node --experimental-strip-types --no-warnings qa/t22-copia-escritura.mjs
//
// IC §C: «Si un docente edita un guion, ejemplo o ejercicio, se clona
// automáticamente vinculándolo a su institucion_id y origen_maestro_id,
// ocultando el original solo para ese colegio e incluyendo el botón
// "Restaurar versión original"». Dos colegios (Norte y Sur), cada uno con su
// docente, aula y alumno, y un tema del catálogo con un ejercicio y un ejemplo.
// La docente de Norte edita los tres: Norte ve su versión, Sur el original, y
// restaurar devuelve el original. Comprueba también las garantías de la base.

import { PrismaClient } from "@prisma/client";
import bcrypt from "bcryptjs";

import { BASE_URL as BASE, exigirServidor } from "./base-url.mjs";
import { iniciarSesion } from "./sesion.mjs";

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
  console.log("✗ Esta prueba crea y borra datos de prueba: sólo se ejecuta contra una base en localhost.");
  process.exit(1);
}
await exigirServidor();
const prisma = new PrismaClient();
const PREFIJO = "QA-T22E";
const DOMINIO = "@t22e.qa.local";
const CLAVE = "Clave-QA-T22";
let ip = 10;
const otraIp = () => ({ "x-forwarded-for": `10.25.0.${ip++}` });

async function limpiar() {
  const ids = (await prisma.institucion.findMany({ where: { nombre: { startsWith: PREFIJO } }, select: { id: true } })).map((c) => c.id);
  const temas = (await prisma.nodoConocimiento.findMany({ where: { OR: [{ titulo: { startsWith: PREFIJO } }, { clave: { startsWith: "qa-t22e" } }] }, select: { id: true } })).map((t) => t.id);
  const usuarios = (await prisma.usuario.findMany({ where: { email: { endsWith: DOMINIO } }, select: { id: true } })).map((u) => u.id);
  await prisma.logAuditoria.deleteMany({ where: { OR: [{ usuarioId: { in: usuarios } }, { entidadId: { in: temas } }] } });
  await prisma.ejercicioVersion.deleteMany({ where: { ejercicio: { nodoId: { in: temas } } } });
  await prisma.ejercicio.deleteMany({ where: { nodoId: { in: temas }, origenMaestroId: { not: null } } });
  await prisma.ejercicio.deleteMany({ where: { nodoId: { in: temas } } });
  await prisma.procedimiento.deleteMany({ where: { nodoId: { in: temas }, origenMaestroId: { not: null } } });
  await prisma.procedimiento.deleteMany({ where: { nodoId: { in: temas } } });
  await prisma.nodoConocimiento.deleteMany({ where: { id: { in: temas }, origenMaestroId: { not: null } } });
  await prisma.nodoConocimiento.deleteMany({ where: { id: { in: temas } } });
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
const html = async (cookie, ruta) => (await fetch(`${BASE}${ruta}`, { headers: { cookie } })).text();
async function falla(promesa) {
  try {
    await promesa;
    return false;
  } catch {
    return true;
  }
}

try {
  await limpiar();
  const hash = await bcrypt.hash(CLAVE, 10);
  const sufijo = Date.now().toString(36);
  const crearColegio = async (etiqueta) => {
    const m = etiqueta.toLowerCase();
    const colegio = await prisma.institucion.create({ data: { nombre: `${PREFIJO} ${etiqueta}` } });
    const docente = await prisma.usuario.create({ data: { nombre: `Docente ${etiqueta}`, email: `docente.${m}${DOMINIO}`, passwordHash: hash, rol: "DOCENTE", institucionId: colegio.id } });
    const alumno = await prisma.usuario.create({
      data: { nombre: `Alumno ${etiqueta}`, email: `alumno.${m}${DOMINIO}`, passwordHash: hash, rol: "ESTUDIANTE", perfilEstudiante: { create: { etapa: "SECUNDARIA", curso: 1, nivelActual: "BASICO", metadatos: {} } } },
    });
    const aula = await prisma.aula.create({
      data: { nombre: `Aula ${etiqueta} T22E`, grado: 1, seccion: "A", etapa: "SECUNDARIA", codigoAcceso: `E${m.slice(0, 2).toUpperCase()}${sufijo.slice(-5).toUpperCase()}`, institucionId: colegio.id, docenteId: docente.id },
    });
    await prisma.matricula.create({ data: { aulaId: aula.id, estudianteId: alumno.id, origen: "ADMIN" } });
    return { colegio, docente, alumno };
  };
  const norte = await crearColegio("Norte");
  const sur = await crearColegio("Sur");

  // Catálogo de la plataforma: un tema, un ejercicio y un ejemplo.
  const tema = await prisma.nodoConocimiento.create({
    data: { clave: `qa-t22e-${sufijo}`, titulo: `${PREFIJO} Sumas`, descripcion: "Guion original del catálogo.", estado: "PUBLICADO", orden: -100 },
  });
  const ejercicio = await prisma.ejercicio.create({
    data: { nodoId: tema.id, nivel: "BASICO", enunciado: `${PREFIJO} 3 + 3`, respuestaCorrecta: "6", pistas: ["Cuenta", "Suma", "Revisa"], ambito: "MAESTRO", estado: "PUBLICADO", validado: true },
  });
  const ejemplo = await prisma.procedimiento.create({
    data: {
      nodoId: tema.id,
      titulo: `${PREFIJO} Ejemplo original`,
      ejemplo: "3 + 3",
      pasos: [{ explica: "Sumamos", escribe: "6", tipo: "transformacion" }],
      ambito: "MAESTRO",
      estado: "PUBLICADO",
    },
  });

  const docNorte = await iniciarSesion(BASE, `docente.norte${DOMINIO}`, CLAVE, otraIp());
  const docSur = await iniciarSesion(BASE, `docente.sur${DOMINIO}`, CLAVE, otraIp());
  const aluNorte = await iniciarSesion(BASE, `alumno.norte${DOMINIO}`, CLAVE, otraIp());
  const aluSur = await iniciarSesion(BASE, `alumno.sur${DOMINIO}`, CLAVE, otraIp());
  check("sesiones de prueba", Boolean(docNorte && docSur && aluNorte && aluSur));

  console.log("\n— Ejercicio —");
  const e1 = await pedir(docNorte, `/api/docente/ejercicios/${ejercicio.id}`, "PATCH", { pistas: ["Pista de Norte 1", "Pista de Norte 2", "Pista de Norte 3"] });
  const clonE = e1.datos?.ejercicio;
  check("la docente de Norte edita un ejercicio del catálogo (200)", e1.status === 200, JSON.stringify(e1).slice(0, 300));
  check("…se guarda como la versión de su colegio (clon con origen y colegio)", clonE && clonE.id !== ejercicio.id && clonE.origenMaestroId === ejercicio.id && clonE.institucionId === norte.colegio.id, JSON.stringify(clonE).slice(0, 200));
  const maestraE = await prisma.ejercicio.findUnique({ where: { id: ejercicio.id } });
  check("el original del catálogo NO cambia", maestraE.pistas[0] === "Cuenta" && maestraE.institucionId === null);
  check("el clon conserva el mismo enunciado que el original (índice único sin clones)", clonE?.enunciado === ejercicio.enunciado);
  const listaNorte = (await pedir(docNorte, `/api/docente/ejercicios?q=${encodeURIComponent(PREFIJO)}`)).datos?.ejercicios ?? [];
  check("Norte ve su versión y NO el original", listaNorte.some((x) => x.id === clonE?.id) && !listaNorte.some((x) => x.id === ejercicio.id), JSON.stringify(listaNorte.map((x) => x.id)));
  const listaSur = (await pedir(docSur, `/api/docente/ejercicios?q=${encodeURIComponent(PREFIJO)}`)).datos?.ejercicios ?? [];
  check("Sur sigue viendo el original y no la versión de Norte", listaSur.some((x) => x.id === ejercicio.id) && !listaSur.some((x) => x.id === clonE?.id), JSON.stringify(listaSur.map((x) => x.id)));
  const e2 = await pedir(docNorte, `/api/docente/ejercicios/${ejercicio.id}`, "PATCH", { pistas: ["Otra 1", "Otra 2", "Otra 3"] });
  check("editar otra vez el original desde Norte actualiza la MISMA versión (no un segundo clon)", e2.datos?.ejercicio?.id === clonE?.id && (await prisma.ejercicio.count({ where: { origenMaestroId: ejercicio.id } })) === 1, JSON.stringify(e2).slice(0, 200));
  check("no se puede mover la versión del colegio a otro tema (409)", (await pedir(docNorte, `/api/docente/ejercicios/${ejercicio.id}`, "PATCH", { nodoId: "otro" })).status === 409);
  check("la pantalla de ejercicios de Norte marca «Versión de tu colegio»", (await html(docNorte, "/docente/ejercicios")).includes("Versión de tu colegio"));

  console.log("\n— Ejemplo paso a paso (procedimiento) —");
  const p1 = await pedir(docNorte, `/api/docente/procedimientos/${ejemplo.id}`, "PATCH", { titulo: `${PREFIJO} Ejemplo de Norte`, confirmarSinVerificar: true });
  const clonP = p1.datos?.procedimiento;
  check("editar un ejemplo del catálogo crea la versión de Norte", p1.status === 200 && clonP?.id !== ejemplo.id && clonP?.origenMaestroId === ejemplo.id, JSON.stringify(p1).slice(0, 300));
  check("el ejemplo original no cambia", (await prisma.procedimiento.findUnique({ where: { id: ejemplo.id } })).titulo === ejemplo.titulo);
  const pizNorte = await html(aluNorte, "/estudiante/pizarra");
  check("el alumno de Norte ve la versión de su colegio, no el original", pizNorte.includes(`${PREFIJO} Ejemplo de Norte`) && !pizNorte.includes(ejemplo.titulo));
  const pizSur = await html(aluSur, "/estudiante/pizarra");
  check("el alumno de Sur ve el original", pizSur.includes(ejemplo.titulo) && !pizSur.includes(`${PREFIJO} Ejemplo de Norte`));

  console.log("\n— Guion del tema —");
  const t1 = await pedir(docNorte, `/api/docente/temas/${tema.id}`, "PATCH", { titulo: `${PREFIJO} Sumas (Norte)`, descripcion: "Guion adaptado por Norte." });
  check("la docente adapta el guion de un tema del catálogo (200)", t1.status === 200 && t1.datos?.tema?.titulo === `${PREFIJO} Sumas (Norte)` && t1.datos?.tema?.id === tema.id, JSON.stringify(t1).slice(0, 300));
  check("…sin cambiar el original", (await prisma.nodoConocimiento.findUnique({ where: { id: tema.id } })).titulo === tema.titulo);
  check("cambiar algo que no es guion (el motor) se rechaza (409)", (await pedir(docNorte, `/api/docente/temas/${tema.id}`, "PATCH", { motor: "ECUACIONES_LINEALES" })).status === 409);
  const temasNorte = (await pedir(docNorte, "/api/docente/temas")).datos?.temas ?? [];
  const suyo = temasNorte.find((t) => t.id === tema.id);
  check("la lista de temas de Norte muestra su guion, con la marca de versión del colegio", suyo?.titulo === `${PREFIJO} Sumas (Norte)` && Boolean(suyo?.guionColegio), JSON.stringify(suyo));
  check("…y el clon del guion no aparece como un tema más", !temasNorte.some((t) => t.titulo === `${PREFIJO} Sumas (Norte)` && t.id !== tema.id));
  const temasSur = (await pedir(docSur, "/api/docente/temas")).datos?.temas ?? [];
  check("Sur ve el título original", temasSur.find((t) => t.id === tema.id)?.titulo === tema.titulo);
  check("el alumno de Norte ve el título de su colegio en la lección", (await html(aluNorte, "/estudiante/leccion")).includes(`${PREFIJO} Sumas (Norte)`));
  check("el alumno de Sur ve el original", (await html(aluSur, "/estudiante/leccion")).includes(tema.titulo) && !(await html(aluSur, "/estudiante/leccion")).includes("(Norte)"));

  console.log("\n— «Hay una versión nueva del original» (E-1) —");
  await new Promise((r) => setTimeout(r, 1200));
  await prisma.nodoConocimiento.update({ where: { id: tema.id }, data: { descripcion: "Guion corregido por el catálogo." } });
  const trasCorregir = (await pedir(docNorte, "/api/docente/temas")).datos?.temas?.find((t) => t.id === tema.id);
  check("la corrección del catálogo no pisa la versión de Norte", trasCorregir?.descripcion === "Guion adaptado por Norte.", JSON.stringify(trasCorregir?.descripcion));
  check("…pero se le avisa de que hay una versión nueva del original", trasCorregir?.guionColegio?.originalActualizado === true);

  console.log("\n— Restaurar versión original —");
  check("la docente de Sur no puede restaurar la versión de Norte (404)", (await pedir(docSur, "/api/docente/restaurar-original", "POST", { tipo: "ejercicio", id: clonE.id })).status === 404);
  check("un alumno no puede (403)", (await pedir(aluNorte, "/api/docente/restaurar-original", "POST", { tipo: "ejercicio", id: clonE.id })).status === 403);
  const r1 = await pedir(docNorte, "/api/docente/restaurar-original", "POST", { tipo: "ejercicio", id: clonE.id });
  check("Norte restaura el ejercicio original (200)", r1.status === 200 && r1.datos?.originalId === ejercicio.id, JSON.stringify(r1));
  check("restaurar ARCHIVA la versión del colegio, no la borra", (await prisma.ejercicio.findUnique({ where: { id: clonE.id } }))?.estado === "ARCHIVADO");
  const listaNorte2 = (await pedir(docNorte, `/api/docente/ejercicios?q=${encodeURIComponent(PREFIJO)}`)).datos?.ejercicios ?? [];
  check("Norte vuelve a ver el original (y no la versión archivada)", listaNorte2.some((x) => x.id === ejercicio.id) && !listaNorte2.some((x) => x.id === clonE.id));
  const e3 = await pedir(docNorte, `/api/docente/ejercicios/${ejercicio.id}`, "PATCH", { pistas: ["Nueva 1", "Nueva 2", "Nueva 3"] });
  check("editar después de restaurar crea una versión nueva", e3.status === 200 && e3.datos?.ejercicio?.id !== clonE.id && e3.datos?.ejercicio?.origenMaestroId === ejercicio.id);
  check("restaurar con el id del original también vale (ejemplo)", (await pedir(docNorte, "/api/docente/restaurar-original", "POST", { tipo: "procedimiento", id: ejemplo.id })).status === 200);
  check("…y el alumno de Norte vuelve a ver el ejemplo original", (await html(aluNorte, "/estudiante/pizarra")).includes(ejemplo.titulo));
  check("restaurar el guion del tema", (await pedir(docNorte, "/api/docente/restaurar-original", "POST", { tipo: "tema", id: tema.id })).status === 200);
  check("…y Norte vuelve a ver el título original", (await pedir(docNorte, "/api/docente/temas")).datos?.temas?.find((t) => t.id === tema.id)?.titulo === tema.titulo);
  check("cada restauración queda en la auditoría", (await prisma.logAuditoria.count({ where: { accion: "VERSION_ORIGINAL_RESTAURADA", usuario: { email: `docente.norte${DOMINIO}` } } })) === 3);

  console.log("\n— Garantías de la base —");
  const vivo = await prisma.ejercicio.findFirst({ where: { origenMaestroId: ejercicio.id, estado: { not: "ARCHIVADO" } } });
  check("un segundo clon VIVO del mismo original y colegio se rechaza", await falla(prisma.ejercicio.create({ data: { nodoId: tema.id, nivel: "BASICO", respuestaCorrecta: "6", enunciado: `${PREFIJO} otro`, ambito: "MAESTRO", estado: "BORRADOR", institucionId: norte.colegio.id, origenMaestroId: ejercicio.id } })));
  check("un clon sin colegio se rechaza", await falla(prisma.ejercicio.create({ data: { nodoId: tema.id, nivel: "BASICO", respuestaCorrecta: "6", enunciado: `${PREFIJO} sin colegio`, ambito: "MAESTRO", estado: "BORRADOR", origenMaestroId: ejercicio.id } })));
  check("una fila no puede ser clon de sí misma", await falla(prisma.ejercicio.update({ where: { id: vivo.id }, data: { origenMaestroId: vivo.id } })));
  check("Sur puede tener su propio clon del mismo original", !(await falla(prisma.ejercicio.create({ data: { nodoId: tema.id, nivel: "BASICO", respuestaCorrecta: "6", enunciado: ejercicio.enunciado, ambito: "MAESTRO", estado: "BORRADOR", institucionId: sur.colegio.id, origenMaestroId: ejercicio.id } }))));
  // El índice cubre (motor, nivel, enunciado): con motor, como en el catálogo real.
  // (Sin motor, NULL ≠ NULL en PostgreSQL: así era ya antes de este bloque.)
  const conMotor = { nodoId: tema.id, nivel: "BASICO", respuestaCorrecta: "6", motor: "ARITMETICA", enunciado: `${PREFIJO} con motor`, ambito: "MAESTRO", estado: "BORRADOR" };
  await prisma.ejercicio.create({ data: conMotor });
  check("un DUPLICADO del catálogo que no es clon sigue rechazado", await falla(prisma.ejercicio.create({ data: conMotor })));
} finally {
  await limpiar().catch((e) => console.log("  (limpieza:", String(e), ")"));
  await prisma.$disconnect();
}

console.log(`\nT22 · copia por colegio: ${ok} correctas, ${fallos.length} fallidas`);
if (fallos.length) {
  for (const f of fallos) console.log(`  ✗ ${f}`);
  process.exit(1);
}
