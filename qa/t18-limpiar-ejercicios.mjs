// T18 — scripts/limpiar-ejercicios-antiguos.ts contra un PostgreSQL DESECHABLE (PGlite).
//
//   INGESTA_PGLITE_DIR=<carpeta FUERA del proyecto con @electric-sql/{pglite,pglite-socket}> \
//   node --no-warnings qa/t18-limpiar-ejercicios.mjs
//
// Base en memoria con TODAS las migraciones (bloque A incluido) y la semilla
// real; el script se ejecuta como proceso hijo con una URL local construida
// aquí (nunca DATABASE_URL del entorno). Comprueba: la simulación no escribe,
// la confirmación de base es obligatoria, lo importado no se toca, el respaldo
// existe ANTES de borrar (si no se puede escribir, no se borra), un RESTRICT
// detiene todo, la semilla de despliegue no recrea el banco, y la restauración
// deja la tabla exactamente como estaba.

import { execFile } from "node:child_process";
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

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

const DIR = process.env.INGESTA_PGLITE_DIR;
if (!DIR) {
  console.log("T18 · limpieza: OMITIDA — falta INGESTA_PGLITE_DIR.");
  process.exit(0);
}
const req = createRequire(path.join(path.resolve(DIR), "noop.js"));
const { PGlite } = req("@electric-sql/pglite");
const { PGLiteSocketServer } = req("@electric-sql/pglite-socket");

const db = await PGlite.create();
await db.exec("CREATE ROLE anon NOLOGIN; CREATE ROLE authenticated NOLOGIN;");
const dirMig = path.join(RAIZ, "prisma", "migrations");
for (const m of readdirSync(dirMig).filter((d) => /^\d/.test(d)).sort()) {
  await db.exec(readFileSync(path.join(dirMig, m, "migration.sql"), "utf8"));
}
const servidor = new PGLiteSocketServer({ db, port: 0, host: "127.0.0.1" });
await servidor.start();
const URL_LOCAL = `postgresql://postgres:local@127.0.0.1:${servidor.server.address().port}/postgres?sslmode=disable&connection_limit=1&pgbouncer=true`;
const TMP = mkdtempSync(path.join(tmpdir(), "t18-limpieza-"));
const RESPALDOS = path.join(TMP, "respaldos");

const correr = (archivo, args) =>
  new Promise((resolve) =>
    execFile(process.execPath, ["--experimental-strip-types", "--no-warnings", path.join(RAIZ, archivo), ...args],
      { cwd: RAIZ, env: { PATH: process.env.PATH, SYSTEMROOT: process.env.SYSTEMROOT ?? "", DATABASE_URL: URL_LOCAL, DIRECT_URL: URL_LOCAL }, maxBuffer: 16 << 20, timeout: 600_000 },
      (error, stdout, stderr) => resolve({ codigo: error ? error.code ?? 1 : 0, salida: `${stdout}${stderr}` })));
const limpiar = (...args) => correr("scripts/limpiar-ejercicios-antiguos.ts", args);
const q = async (sql, params = []) => (await db.query(sql, params)).rows;
const n = async (sql, params = []) => (await q(sql, params))[0].n;
const foto = async (tabla) => (await q(`select row_to_json(t)::text j from ${tabla} t order by id`)).map((r) => r.j);
const respaldos = () => (existsSync(RESPALDOS) ? readdirSync(RESPALDOS).filter((f) => f.endsWith(".json")) : []);

try {
  console.log("\n · Preparación: migraciones + semilla real + datos sintéticos");
  const s = await correr("prisma/seed.ts", []);
  check("la semilla real se ejecuta", s.codigo === 0, s.salida.slice(-300));
  const sembrados = await n(`select count(*)::int n from ejercicios`);
  check("la semilla dejó ejercicios en el banco", sembrados > 5, String(sembrados));

  const [{ id: e1 }, { id: e2 }] = await q(`select id from ejercicios order by id limit 2`);
  const docente = (await q(`select id from usuarios where rol = 'DOCENTE' limit 1`))[0].id;
  await db.exec(`
    INSERT INTO ejercicios (id, nivel, enunciado, "respuestaCorrecta", motor, ambito, "autorId", estado, "actualizadoEn")
      VALUES ('ej-docente-1', 'BASICO', '2x = 10', '5', 'ECUACIONES_LINEALES', 'DOCENTE', '${docente}', 'PUBLICADO', now());
    INSERT INTO ejercicio_versiones (id, "ejercicioId", version, enunciado, "respuestaCorrecta") VALUES ('ver-1', '${e1}', 1, 'antes', '1');
    INSERT INTO usuarios (id, email, "passwordHash", nombre, rol, "actualizadoEn") VALUES ('alumno-t18', 'a.t18@ejemplo.invalid', 'x', 'A', 'ESTUDIANTE', now());
    INSERT INTO perfiles_estudiante (id, "usuarioId", "actualizadoEn") VALUES ('perfil-t18', 'alumno-t18', now());
    INSERT INTO registros_progreso (id, "perfilId", "ejercicioId", tema, acierto) VALUES ('prog-1', 'perfil-t18', '${e2}', 'ECUACIONES_LINEALES', true);
    INSERT INTO paquetes_curriculares (id, sha256, estado, "codigoPaquete", "capituloId", "origenCapitulo", "competenciaId", version, vigente, tema, "versionContrato", "marcoCurricular", etapa, grado, rama, competencia, capacidades, desempeno)
      VALUES ('paq-1', '${"a".repeat(64)}', 'IMPORTADO', 'COD', 'SINT-CAP-07', 'CATALOGO', 'COMP', 1, true, 'Tema', '2.2', 'CNEB', 'SECUNDARIA', 1, 'Álgebra', 'C', ARRAY['c'], 'd');
    INSERT INTO ejercicios (id, nivel, enunciado, "respuestaCorrecta", motor, ambito, estado, "paqueteId", "actualizadoEn")
      VALUES ('ej-importado-1', 'BASICO', '3x = 9', '3', 'ECUACIONES_LINEALES', 'MAESTRO', 'BORRADOR', 'paq-1', now());
    INSERT INTO ejercicios (id, nivel, enunciado, "respuestaCorrecta", motor, ambito, estado, metadatos, "actualizadoEn")
      VALUES ('ej-marcado-1', 'BASICO', '4x = 8', '2', 'ECUACIONES_LINEALES', 'MAESTRO', 'BORRADOR', '{"ingesta": {"paquete": "x"}}', now());
  `);
  const fotoInicial = { ejercicios: await foto("ejercicios"), versiones: await foto("ejercicio_versiones"), progreso: await foto("registros_progreso") };
  const antiguos = fotoInicial.ejercicios.length - 2;

  console.log("\n · Simulación");
  const sim = await limpiar("--respaldos", RESPALDOS);
  check("simular: termina bien y cuenta todos los antiguos (no los importados)", sim.codigo === 0 && sim.salida.includes(`Ejercicios antiguos elegidos: ${antiguos}`), sim.salida.slice(0, 600));
  check("simular: informa las tablas relacionadas (versiones en cascada, progreso sin vínculo)",
    /ejercicio_versiones\.ejercicioId: 1 — se borran/.test(sim.salida) && /registros_progreso\.ejercicioId: 1 — quedan sin vínculo/.test(sim.salida), sim.salida);
  check("simular: no escribe nada (ni filas ni respaldo)", JSON.stringify(await foto("ejercicios")) === JSON.stringify(fotoInicial.ejercicios) && respaldos().length === 0);
  check("simular: la salida no muestra la contraseña de la URL", !sim.salida.includes("local@"));
  const simDoc = await limpiar("--alcance", "docentes", "--respaldos", RESPALDOS);
  check("simular --alcance docentes: sólo 1", simDoc.salida.includes("Ejercicios antiguos elegidos: 1"), simDoc.salida.slice(0, 300));

  console.log("\n · Confirmación de la base");
  const sinBase = await limpiar("--ejecutar", "--respaldos", RESPALDOS);
  check("--ejecutar sin --base → error y nada borrado", sinBase.codigo !== 0 && /--base postgres/.test(sinBase.salida) && (await n(`select count(*)::int n from ejercicios`)) === fotoInicial.ejercicios.length);
  const otraBase = await limpiar("--ejecutar", "--base", "produccion", "--respaldos", RESPALDOS);
  check("--ejecutar con otra base → error y nada borrado", otraBase.codigo !== 0 && (await n(`select count(*)::int n from ejercicios`)) === fotoInicial.ejercicios.length);

  console.log("\n · Sin respaldo no hay borrado");
  const comoArchivo = path.join(TMP, "no-es-carpeta");
  writeFileSync(comoArchivo, "x");
  const sinDisco = await limpiar("--ejecutar", "--base", "postgres", "--respaldos", comoArchivo);
  check("si el respaldo no se puede escribir → error y NADA borrado", sinDisco.codigo !== 0 && (await n(`select count(*)::int n from ejercicios`)) === fotoInicial.ejercicios.length, sinDisco.salida.slice(-300));

  console.log("\n · Una clave RESTRICT detiene el borrado");
  await db.exec(`CREATE TABLE t18_bloqueo (id text primary key, "ejercicioId" text REFERENCES ejercicios(id) ON DELETE RESTRICT); INSERT INTO t18_bloqueo VALUES ('b1', '${e1}');`);
  const simBloq = await limpiar("--respaldos", RESPALDOS);
  check("simular avisa del bloqueo", /se detendría: t18_bloqueo\.ejercicioId/.test(simBloq.salida), simBloq.salida.slice(-300));
  const bloq = await limpiar("--ejecutar", "--base", "postgres", "--respaldos", RESPALDOS);
  check("ejecutar con RESTRICT → error, nada borrado y sin respaldo", bloq.codigo !== 0 && /lo impide/.test(bloq.salida) && (await n(`select count(*)::int n from ejercicios`)) === fotoInicial.ejercicios.length && respaldos().length === 0, bloq.salida.slice(-300));
  await db.exec(`DROP TABLE t18_bloqueo`);

  console.log("\n · Borrado por alcance y total");
  const doc = await limpiar("--ejecutar", "--base", "postgres", "--alcance", "docentes", "--respaldos", RESPALDOS);
  check("--alcance docentes borra sólo el ejercicio del docente", doc.codigo === 0 && (await n(`select count(*)::int n from ejercicios where id = 'ej-docente-1'`)) === 0
    && (await n(`select count(*)::int n from ejercicios`)) === fotoInicial.ejercicios.length - 1, doc.salida.slice(-300));
  check("…y deja un respaldo", respaldos().length === 1);
  const todo = await limpiar("--ejecutar", "--base", "postgres", "--respaldos", RESPALDOS);
  check("borrado total: termina bien", todo.codigo === 0, todo.salida.slice(-400));
  const quedan = (await q(`select id from ejercicios order by id`)).map((r) => r.id);
  check("quedan SÓLO los importados (paqueteId y marca ingesta)", JSON.stringify(quedan) === JSON.stringify(["ej-importado-1", "ej-marcado-1"]), quedan.join(","));
  check("las versiones de los borrados se fueron en cascada", (await n(`select count(*)::int n from ejercicio_versiones`)) === 0);
  check("el progreso del alumno se conserva, sin vínculo", (await q(`select "ejercicioId" e from registros_progreso where id = 'prog-1'`))[0]?.e === null);
  check("2 respaldos, cada uno con sus filas completas", respaldos().length === 2
    && respaldos().map((f) => JSON.parse(readFileSync(path.join(RESPALDOS, f), "utf8"))).reduce((s, r) => s + r.ejercicios.length, 0) === antiguos);
  const audit = await q(`select "datosNuevos" d from logs_auditoria where accion = 'EJERCICIOS_ANTIGUOS_ELIMINADOS' order by "creadoEn"`);
  check("auditoría: 2 registros con conteo, respaldo y sha256, sin contenido",
    audit.length === 2 && audit.every((a) => typeof a.d.sha256 === "string" && a.d.respaldo && !JSON.stringify(a.d).includes("enunciado")), JSON.stringify(audit));
  const otra = await limpiar("--respaldos", RESPALDOS);
  check("una segunda simulación ya no encuentra nada", otra.salida.includes("No hay ejercicios antiguos"));

  console.log("\n · La semilla de despliegue no recrea el banco");
  const dep = await correr("prisma/seed.ts", ["--despliegue"]);
  check("seed --despliegue en una base en uso: 0 ejercicios antiguos de vuelta", dep.codigo === 0 && (await n(`select count(*)::int n from ejercicios`)) === 2, dep.salida.slice(-300));

  console.log("\n · Restauración");
  const malBase = await limpiar("--restaurar", path.join(RESPALDOS, respaldos()[0]), "--base", "otra");
  check("restaurar con otra base → se niega", malBase.codigo !== 0);
  for (const f of respaldos()) {
    const r = await limpiar("--restaurar", path.join(RESPALDOS, f), "--base", "postgres");
    check(`restaurar ${f.slice(0, 40)}…: termina bien`, r.codigo === 0, r.salida.slice(-300));
  }
  check("ejercicios: IDÉNTICOS a antes (todas las columnas)", JSON.stringify(await foto("ejercicios")) === JSON.stringify(fotoInicial.ejercicios));
  check("versiones restauradas", JSON.stringify(await foto("ejercicio_versiones")) === JSON.stringify(fotoInicial.versiones));
  check("vínculo del progreso restaurado", JSON.stringify(await foto("registros_progreso")) === JSON.stringify(fotoInicial.progreso));
  const r2 = await limpiar("--restaurar", path.join(RESPALDOS, respaldos()[0]), "--base", "postgres");
  check("restaurar dos veces no duplica (lo dice y no falla)", r2.codigo === 0 && /no se restauraron/.test(r2.salida) && JSON.stringify(await foto("ejercicios")) === JSON.stringify(fotoInicial.ejercicios), r2.salida.slice(-300));

  console.log("\n · Estático");
  const gi = readFileSync(path.join(RAIZ, ".gitignore"), "utf8");
  check(".gitignore excluye /respaldos/", /^\/respaldos\/\r?$/m.test(gi));
  const src = readFileSync(path.join(RAIZ, "scripts", "limpiar-ejercicios-antiguos.ts"), "utf8");
  check("el script no imprime la URL completa", !/console\.(log|error)\([^)]*\burl\b/.test(src));
} finally {
  await servidor.stop();
  await db.close();
  rmSync(TMP, { recursive: true, force: true });
}

console.log(`\nT18 · limpieza de ejercicios antiguos (PGlite): ${ok} correctas, ${fallos.length} fallidas`);
process.exit(fallos.length ? 1 : 0);
