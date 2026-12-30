// VERIFICACIÓN POST-FUSIÓN EN STAGING (T23) — SÓLO LECTURA.
//
//   STAGING_URL=https://<app de staging> ADMIN_EMAIL=… ADMIN_PASSWORD=… \
//   [STAGING_DATABASE_URL=<cadena de la base de STAGING, nunca la de producción>] \
//     node qa/verificar-staging.mjs
//
// Qué comprueba, sin escribir nada salvo la auditoría que deja la vista previa:
//   1. La app responde y la base está migrada y sembrada (/api/health).
//   2. El SUPERADMIN entra; «Importar Paquete JSON» trae «Subir libro (PDF)».
//   3. «Subir libro (PDF)» obtiene su ticket y el servicio de ingesta acepta
//      llamadas del navegador desde el origen de staging (CORS) y tiene catálogo.
//   4. La VISTA PREVIA de un paquete sintético (`qa/datos/…`) valida contra el
//      catálogo CNEB real: el paquete es del catálogo maestro (es_catalogo_maestro
//      = true, institucion_id = null) y se puede importar. NO se importa.
//   5. Opcional, con STAGING_DATABASE_URL (sólo SELECT): las 4 migraciones de
//      T22 están aplicadas, y ningún ejercicio maestro quedó con colegio.
//
// Las credenciales se pasan por el entorno de quien lo ejecuta: no se guardan.

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { iniciarSesion } from "./sesion.mjs";

const BASE = (process.env.STAGING_URL || "").replace(/\/+$/, "");
if (!/^https?:\/\//.test(BASE) || !process.env.ADMIN_EMAIL || !process.env.ADMIN_PASSWORD) {
  console.log("Uso: STAGING_URL=https://… ADMIN_EMAIL=… ADMIN_PASSWORD=… node qa/verificar-staging.mjs");
  process.exit(2);
}

let ok = 0;
const fallos = [];
function check(nombre, condicion, detalle = "") {
  if (condicion) {
    ok++;
    console.log(`  ✓ ${nombre}${detalle ? ` (${detalle})` : ""}`);
  } else {
    fallos.push(`${nombre}${detalle ? ` — ${detalle}` : ""}`);
    console.log(`  ✗ ${nombre}${detalle ? ` — ${detalle}` : ""}`);
  }
}
const json = (r) => r.json().catch(() => null);

console.log(`Verificación de staging: ${BASE}\n`);

// 1. Salud
const salud = await fetch(`${BASE}/api/health`).then(async (r) => ({ estado: r.status, cuerpo: await json(r) })).catch(() => null);
check("la app responde en /api/health", salud?.estado === 200, salud ? String(salud.estado) : "sin respuesta");
check("base de datos migrada y sembrada", salud?.cuerpo?.status === "ok" && salud?.cuerpo?.base_datos === "ok",
  JSON.stringify(salud?.cuerpo ?? {}).slice(0, 200));
if (salud?.cuerpo?.version) console.log(`    versión desplegada: ${salud.cuerpo.version}`);

// 2. Sesión y pantallas
const cookie = await iniciarSesion(BASE, process.env.ADMIN_EMAIL, process.env.ADMIN_PASSWORD).catch(() => null);
check("el SUPERADMIN inicia sesión", Boolean(cookie));
if (!cookie) {
  console.log(`\n${ok} OK, ${fallos.length} fallos`);
  process.exit(1);
}
const conSesion = (ruta, init = {}) => fetch(`${BASE}${ruta}`, { ...init, headers: { cookie, ...(init.headers ?? {}) }, redirect: "manual" });
const importar = await conSesion("/admin/importar");
const htmlImportar = await importar.text();
check("«Importar Paquete JSON» abre y trae el botón «Subir libro (PDF)»", importar.status === 200 && htmlImportar.includes("Subir libro (PDF)"));
const libro = await conSesion("/admin/importar/libro");
check("la pantalla «Subir libro (PDF)» abre", libro.status === 200 && (await libro.text()).includes("Procesar capítulo"));

// 3. Ticket y servicio de ingesta
const sesion = await conSesion("/api/admin/ingesta/libro/sesion", { method: "POST" });
const cuerpoSesion = await json(sesion);
check("la app entrega el ticket del servicio de ingesta", sesion.status === 200 && /^v1\.\d+\.[0-9a-f]{16}\.[0-9a-f]{64}$/.test(cuerpoSesion?.ticket ?? ""),
  sesion.status === 200 ? cuerpoSesion?.servicio : `${sesion.status} ${cuerpoSesion?.error ?? ""}`);
if (cuerpoSesion?.servicio) {
  const servicio = cuerpoSesion.servicio;
  const saludServicio = await fetch(`${servicio}/salud`).then(json).catch(() => null);
  check("el servicio de ingesta responde y tiene el catálogo CNEB", saludServicio?.ok === true && saludServicio?.catalogo === "ok", JSON.stringify(saludServicio));
  const cors = await fetch(`${servicio}/libro/recortar`, { method: "OPTIONS", headers: { Origin: new URL(BASE).origin, "Access-Control-Request-Method": "POST" } }).catch(() => null);
  check("el servicio acepta al navegador desde staging (INGESTA_ORIGENES_PERMITIDOS)", cors?.status === 204, cors ? String(cors.status) : "sin respuesta");
  const prueba = await fetch(`${servicio}/libro/armar`, { method: "POST", headers: { Authorization: `Ticket ${cuerpoSesion.ticket}`, "Content-Type": "application/json" },
    body: JSON.stringify({ capitulo: { numero: 1 }, paginas: [{ pagina: 1, tipo_pagina: "contenido", descartado: [], bloques: [] }] }) }).catch(() => null);
  check("el servicio reconoce el ticket de la app (mismo INGESTA_VALIDADOR_TOKEN)", prueba?.status === 200, prueba ? String(prueba.status) : "sin respuesta");
}

// 4. Vista previa (no importa)
const paquete = readFileSync(fileURLToPath(new URL("./datos/t23-paquete-sintetico-cneb.json", import.meta.url)));
const contenido = JSON.parse(paquete.toString("utf8"));
// Números al azar en cada ejecución: así ningún ejercicio choca con lo que ya
// esté importado (la vista previa rechaza enunciados repetidos, T20).
const r = 20 + Math.floor(Math.random() * 900);
const [e1, e2, e3, e4] = contenido.ejercicios;
Object.assign(e1, { enunciado_katex: `x + ${r} = ${r + 7}`, respuesta_correcta: "7" });
Object.assign(e2, { enunciado_katex: `2x - ${r} = ${14 - r}`, respuesta_correcta: "7" });
Object.assign(e3, { enunciado_katex: String.raw`\frac{x}{3} = ` + r, respuesta_correcta: String(3 * r) });
Object.assign(e4, { enunciado_katex: `{a}x + ${r} = {b} + ${r}` });
const cuerpoPaquete = JSON.stringify(contenido);
check("el paquete de prueba es del catálogo maestro (es_catalogo_maestro = true, institucion_id = null)",
  contenido.metadata_catalogo.es_catalogo_maestro === true && contenido.metadata_catalogo.institucion_id === null);
const previa = await conSesion("/api/admin/ingesta/previsualizar", { method: "POST", headers: { "Content-Type": "application/json" }, body: cuerpoPaquete });
const cuerpoPrevia = (await json(previa))?.previsualizacion;
check("la vista previa valida contra el catálogo CNEB real y el paquete es importable (no se importa)",
  previa.status === 200 && cuerpoPrevia?.estado === "importable",
  `${previa.status} ${cuerpoPrevia?.estado ?? ""} ${cuerpoPrevia?.mensaje ?? ""}`.trim());

// 5. Base de datos (opcional, sólo lectura)
if (process.env.STAGING_DATABASE_URL) {
  const { PrismaClient } = await import("@prisma/client");
  const prisma = new PrismaClient({ datasources: { db: { url: process.env.STAGING_DATABASE_URL } } });
  try {
    const migraciones = await prisma.$queryRaw`SELECT migration_name FROM _prisma_migrations WHERE finished_at IS NOT NULL AND rolled_back_at IS NULL`;
    const aplicadas = new Set(migraciones.map((m) => m.migration_name));
    for (const m of ["20261218100000_usuarios_dni", "20261218110000_instituciones_marca", "20261218120000_institucion_temas", "20261218130000_copy_on_write"]) {
      check(`migración aplicada: ${m}`, aplicadas.has(m));
    }
    const [fila] = await prisma.$queryRaw`SELECT
        count(*) FILTER (WHERE ambito = 'MAESTRO')::int AS maestros,
        count(*) FILTER (WHERE ambito = 'MAESTRO' AND origen_maestro_id IS NULL AND "institucionId" IS NOT NULL)::int AS maestros_con_colegio,
        count(*) FILTER (WHERE origen_maestro_id IS NOT NULL AND "institucionId" IS NULL)::int AS clones_sin_colegio
      FROM ejercicios`;
    check("el catálogo maestro sigue intacto: ningún ejercicio maestro tiene colegio", fila.maestros_con_colegio === 0, `${fila.maestros} ejercicios maestros`);
    check("las versiones de colegio (Copy-on-Write) siempre tienen colegio", fila.clones_sin_colegio === 0);
  } catch (e) {
    check("consulta de sólo lectura a la base de staging", false, String(e?.message ?? e).slice(0, 200));
  } finally {
    await prisma.$disconnect();
  }
} else {
  console.log("  · (sin STAGING_DATABASE_URL: se omiten las comprobaciones de la base)");
}

console.log(`\nStaging: ${ok} OK, ${fallos.length} fallos`);
if (fallos.length) {
  for (const f of fallos) console.log(`  - ${f}`);
  process.exit(1);
}
