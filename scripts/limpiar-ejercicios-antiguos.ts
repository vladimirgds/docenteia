/**
 * LIMPIEZA DE LOS EJERCICIOS ANTIGUOS DEL BANCO, CON RESPALDO PREVIO (T18).
 *
 * Pedido del cliente (14-12-2026): borrar los ejercicios anteriores del banco
 * para quedarse sólo con los que se carguen desde los libros («Importar
 * Paquete JSON»).
 *
 * «Antiguo» = cualquier ejercicio que NO vino de un paquete curricular:
 * sin `paqueteId`, sin la marca `ingesta` del importador y fuera de
 * `paquete_curricular_ejercicios`. Lo importado nunca se toca.
 *
 * TRES MODOS (la base es la de DIRECT_URL, o DATABASE_URL si falta):
 *
 *   1. Simulación (por defecto; no escribe nada):
 *        node --experimental-strip-types scripts/limpiar-ejercicios-antiguos.ts
 *
 *   2. Borrado, con respaldo previo:
 *        node --experimental-strip-types scripts/limpiar-ejercicios-antiguos.ts --ejecutar --base <nombre_de_la_base>
 *
 *   3. Restauración desde un respaldo:
 *        node --experimental-strip-types scripts/limpiar-ejercicios-antiguos.ts --restaurar respaldos/<archivo>.json --base <nombre_de_la_base>
 *
 * Opciones:
 *   --alcance todos|maestro|docentes   (por defecto `todos`)
 *        maestro  = catálogo maestro (semilla, admin, catálogos de colegio)
 *        docentes = bancos privados de los docentes
 *   --respaldos <carpeta>               (por defecto `respaldos/`, ignorada por git)
 *
 * Garantías:
 *   · `--base` debe coincidir con el nombre de la base de la URL: así no se
 *     borra en una base equivocada por tener otra variable cargada.
 *   · Todo ocurre en UNA transacción (REPEATABLE READ): se eligen los ids, se
 *     escribe el respaldo en disco, se relee y se comprueba, y sólo entonces se
 *     borra. Si algo falla (disco, conteos, base), no se borra nada.
 *   · El respaldo guarda las filas COMPLETAS de `ejercicios` y de las tablas
 *     que se borran en cascada con ellas (p. ej. `ejercicio_versiones`), y los
 *     vínculos que el borrado deja en NULL (progreso, tutorías, diagnóstico),
 *     para poder deshacerlo con `--restaurar`. Las claves foráneas se leen de
 *     la propia base, no de una lista escrita a mano.
 *   · Si alguna tabla impide el borrado (RESTRICT / NO ACTION con filas), se
 *     detiene sin borrar y lo dice.
 *   · Las tareas ya asignadas siguen funcionando: el alumno resuelve y se le
 *     corrige con la copia congelada al asignar (`tarea_ejercicios`).
 *   · Queda un registro en la auditoría (sólo conteos y el nombre/sha256 del
 *     respaldo; nunca el contenido).
 *   · La semilla de cada despliegue NO vuelve a crear el banco en una base en
 *     uso (sólo siembra en una instalación nueva, sin usuarios).
 *
 * El respaldo contiene enunciados y respuestas: guárdalo como un dato privado
 * y no lo subas al repositorio.
 */
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import path from "node:path";

import { PrismaClient, Prisma } from "@prisma/client";

import { esEjercicioImportado } from "../lib/ingesta/semilla.ts";

const FORMATO = "limpieza-ejercicios/1";
const ACCION_BORRADO = "EJERCICIOS_ANTIGUOS_ELIMINADOS";
const ACCION_RESTAURADO = "EJERCICIOS_ANTIGUOS_RESTAURADOS";

type Alcance = "todos" | "maestro" | "docentes";

interface Argumentos {
  modo: "simular" | "ejecutar" | "restaurar";
  alcance: Alcance;
  base: string | null;
  archivo: string | null;
  respaldos: string;
}

function leerArgumentos(argv: string[]): Argumentos {
  const a: Argumentos = { modo: "simular", alcance: "todos", base: null, archivo: null, respaldos: "respaldos" };
  for (let i = 0; i < argv.length; i++) {
    const x = argv[i];
    const valor = () => {
      const v = argv[++i];
      if (!v || v.startsWith("--")) throw new Error(`Falta el valor de ${x}.`);
      return v;
    };
    if (x === "--ejecutar") a.modo = "ejecutar";
    else if (x === "--restaurar") {
      a.modo = "restaurar";
      a.archivo = valor();
    } else if (x === "--base") a.base = valor();
    else if (x === "--respaldos") a.respaldos = valor();
    else if (x === "--alcance") {
      const v = valor();
      if (v !== "todos" && v !== "maestro" && v !== "docentes") throw new Error("--alcance debe ser todos, maestro o docentes.");
      a.alcance = v;
    } else throw new Error(`Opción desconocida: ${x}`);
  }
  return a;
}

/** Host y base de la URL, SIN usuario ni contraseña (lo único que se imprime). */
function describirUrl(url: string): { host: string; base: string } {
  const u = new URL(url);
  return { host: `${u.hostname}${u.port ? `:${u.port}` : ""}`, base: decodeURIComponent(u.pathname.replace(/^\//, "")) };
}

const comillas = (id: string) => `"${id.replace(/"/g, '""')}"`;

interface ClaveForanea {
  tabla: string; // tal como la imprime regclass (ya citada si hace falta)
  columna: string;
  /** c = CASCADE, n = SET NULL, r = RESTRICT, a = NO ACTION, d = SET DEFAULT */
  accion: string;
}

type Cliente = Prisma.TransactionClient | PrismaClient;

async function clavesForaneas(db: Cliente): Promise<ClaveForanea[]> {
  return db.$queryRawUnsafe<ClaveForanea[]>(`
    SELECT c.conrelid::regclass::text AS tabla, a.attname AS columna, c.confdeltype::text AS accion
    FROM pg_constraint c
    JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
    WHERE c.contype = 'f' AND c.confrelid = 'ejercicios'::regclass AND array_length(c.conkey, 1) = 1
    ORDER BY 1, 2`);
}

interface Candidato {
  id: string;
  ambito: string;
  estado: string;
  institucionId: string | null;
  paqueteId: string | null;
  metadatos: unknown;
  informeValidacion: unknown;
}

async function elegir(db: Cliente, alcance: Alcance): Promise<Candidato[]> {
  const filas = await db.$queryRawUnsafe<Candidato[]>(`
    SELECT e.id, e.ambito::text AS ambito, e.estado::text AS estado, e."institucionId", e."paqueteId", e.metadatos, e."informeValidacion"
    FROM ejercicios e
    WHERE e."paqueteId" IS NULL
      AND NOT EXISTS (SELECT 1 FROM paquete_curricular_ejercicios m WHERE m."ejercicioId" = e.id)
    ORDER BY e.id`);
  return filas
    .filter((f) => !esEjercicioImportado(f))
    .filter((f) => alcance === "todos" || (alcance === "maestro" ? f.ambito === "MAESTRO" : f.ambito === "DOCENTE"));
}

const contar = <T,>(lista: T[], clave: (x: T) => string) =>
  lista.reduce<Record<string, number>>((m, x) => ((m[clave(x)] = (m[clave(x)] ?? 0) + 1), m), {});

async function informe(db: Cliente, ids: string[], fks: ClaveForanea[]) {
  const porTabla: Array<ClaveForanea & { filas: number }> = [];
  for (const fk of fks) {
    const [{ n }] = await db.$queryRawUnsafe<Array<{ n: number }>>(
      `SELECT count(*)::int AS n FROM ${fk.tabla} WHERE ${comillas(fk.columna)} = ANY($1::text[])`,
      ids,
    );
    porTabla.push({ ...fk, filas: n });
  }
  const [{ n: enTareas }] = await db.$queryRawUnsafe<Array<{ n: number }>>(
    `SELECT count(DISTINCT "tareaId")::int AS n FROM tarea_ejercicios WHERE "ejercicioId" = ANY($1::text[])`,
    ids,
  );
  return { porTabla, enTareas };
}

const ACCIONES: Record<string, string> = { c: "se borran con el ejercicio (van al respaldo)", n: "quedan sin vínculo (van al respaldo)", r: "IMPIDEN el borrado", a: "IMPIDEN el borrado", d: "vuelven a su valor por defecto" };

function imprimirInforme(candidatos: Candidato[], inf: Awaited<ReturnType<typeof informe>>) {
  console.log(`\nEjercicios antiguos elegidos: ${candidatos.length}`);
  console.log(`  por ámbito: ${JSON.stringify(contar(candidatos, (c) => c.ambito))}`);
  console.log(`  por estado: ${JSON.stringify(contar(candidatos, (c) => c.estado))}`);
  console.log(`  de un colegio: ${candidatos.filter((c) => c.institucionId).length} · de toda la plataforma: ${candidatos.filter((c) => !c.institucionId).length}`);
  console.log(`Filas relacionadas:`);
  for (const t of inf.porTabla) console.log(`  ${t.tabla}.${t.columna}: ${t.filas} — ${ACCIONES[t.accion] ?? t.accion}`);
  console.log(`  tareas asignadas que los usan: ${inf.enTareas} (siguen funcionando con su copia congelada)`);
}

function bloqueos(inf: Awaited<ReturnType<typeof informe>>) {
  return inf.porTabla.filter((t) => (t.accion === "r" || t.accion === "a" || t.accion === "d") && t.filas > 0);
}

async function filasJson(db: Cliente, sql: string, ids: string[]): Promise<unknown[]> {
  const r = await db.$queryRawUnsafe<Array<{ f: unknown }>>(sql, ids);
  return r.map((x) => x.f);
}

const sha256 = (s: string | Buffer) => createHash("sha256").update(s).digest("hex");

async function ejecutar(prisma: PrismaClient, a: Argumentos, base: string) {
  const resultado = await prisma.$transaction(
    async (tx) => {
      const candidatos = await elegir(tx, a.alcance);
      const ids = candidatos.map((c) => c.id);
      if (ids.length === 0) return null;
      const fks = await clavesForaneas(tx);
      const inf = await informe(tx, ids, fks);
      imprimirInforme(candidatos, inf);
      const bloqueadas = bloqueos(inf);
      if (bloqueadas.length > 0) {
        throw new Error(`No se borra nada: ${bloqueadas.map((b) => `${b.tabla}.${b.columna}`).join(", ")} lo impide.`);
      }
      // Las tablas en cascada no pueden tener a su vez dependientes (se perderían sin respaldo).
      for (const fk of fks.filter((f) => f.accion === "c")) {
        const [{ n }] = await tx.$queryRawUnsafe<Array<{ n: number }>>(
          `SELECT count(*)::int AS n FROM pg_constraint WHERE contype = 'f' AND confrelid = $1::regclass`,
          fk.tabla,
        );
        if (n > 0) throw new Error(`No se borra nada: ${fk.tabla} (en cascada) tiene a su vez tablas dependientes; el respaldo no las cubriría.`);
      }

      // 1. RESPALDO
      const ejercicios = await filasJson(tx, `SELECT row_to_json(e) AS f FROM ejercicios e WHERE e.id = ANY($1::text[]) ORDER BY e.id`, ids);
      const cascada: Record<string, unknown[]> = {};
      const vinculos: Record<string, Array<[string, string]>> = {};
      for (const fk of fks) {
        if (fk.accion === "c") {
          cascada[`${fk.tabla}|${fk.columna}`] = await filasJson(
            tx,
            `SELECT row_to_json(t) AS f FROM ${fk.tabla} t WHERE t.${comillas(fk.columna)} = ANY($1::text[])`,
            ids,
          );
        } else if (fk.accion === "n") {
          const filas = await tx.$queryRawUnsafe<Array<{ id: string; e: string }>>(
            `SELECT t.id::text AS id, t.${comillas(fk.columna)} AS e FROM ${fk.tabla} t WHERE t.${comillas(fk.columna)} = ANY($1::text[])`,
            ids,
          );
          vinculos[`${fk.tabla}|${fk.columna}`] = filas.map((f) => [f.id, f.e]);
        }
      }
      const respaldo = {
        formato: FORMATO,
        creadoEn: new Date().toISOString(),
        base,
        alcance: a.alcance,
        cantidad: ejercicios.length,
        ejercicios,
        cascada,
        vinculos,
      };
      if (ejercicios.length !== ids.length) throw new Error("El respaldo no tiene todas las filas elegidas.");
      mkdirSync(a.respaldos, { recursive: true });
      const nombre = `ejercicios-antiguos-${base}-${respaldo.creadoEn.replace(/[:.]/g, "-")}.json`;
      const destino = path.join(a.respaldos, nombre);
      const texto = JSON.stringify(respaldo);
      writeFileSync(`${destino}.parcial`, texto, { encoding: "utf8", flag: "wx" });
      renameSync(`${destino}.parcial`, destino);
      // Releer y comprobar ANTES de borrar.
      const leido = readFileSync(destino);
      const huella = sha256(leido);
      const copia = JSON.parse(leido.toString("utf8"));
      if (huella !== sha256(texto) || copia.ejercicios?.length !== ids.length) throw new Error("El respaldo escrito no coincide; no se borra nada.");
      console.log(`\nRespaldo: ${destino} (${(leido.length / 1024).toFixed(1)} KB, sha256 ${huella})`);

      // 2. BORRADO
      const borrados = await tx.$executeRawUnsafe(`DELETE FROM ejercicios WHERE id = ANY($1::text[])`, ids);
      if (borrados !== ids.length) throw new Error(`Se iban a borrar ${ids.length} y la base dice ${borrados}; se deshace todo.`);

      // 3. AUDITORÍA (sólo metadatos)
      await tx.logAuditoria.create({
        data: {
          usuarioId: null,
          accion: ACCION_BORRADO,
          entidad: "Ejercicio",
          entidadId: "lote",
          datosNuevos: {
            cantidad: borrados,
            alcance: a.alcance,
            porAmbito: contar(candidatos, (c) => c.ambito),
            respaldo: nombre,
            sha256: huella,
            relacionadas: Object.fromEntries(inf.porTabla.map((t) => [`${t.tabla}.${t.columna}`, t.filas])),
          },
        },
      });
      return { borrados, destino };
    },
    { isolationLevel: Prisma.TransactionIsolationLevel.RepeatableRead, maxWait: 20_000, timeout: 600_000 },
  );
  if (!resultado) {
    console.log("\nNo hay ejercicios antiguos que borrar.");
    return;
  }
  console.log(`\n✓ Borrados ${resultado.borrados} ejercicios. Para deshacerlo:\n  node --experimental-strip-types scripts/limpiar-ejercicios-antiguos.ts --restaurar ${resultado.destino} --base ${base}`);
}

async function restaurar(prisma: PrismaClient, a: Argumentos, base: string) {
  const bruto = readFileSync(a.archivo as string);
  const r = JSON.parse(bruto.toString("utf8"));
  if (r.formato !== FORMATO) throw new Error(`El archivo no es un respaldo de esta herramienta (${String(r.formato)}).`);
  if (r.base !== base) throw new Error(`El respaldo es de la base «${r.base}», no de «${base}».`);
  const resultado = await prisma.$transaction(
    async (tx) => {
      const insertados = await tx.$executeRawUnsafe(
        `INSERT INTO ejercicios SELECT * FROM json_populate_recordset(NULL::ejercicios, $1::json) ON CONFLICT DO NOTHING`,
        JSON.stringify(r.ejercicios),
      );
      let cascada = 0;
      for (const [clave, filas] of Object.entries(r.cascada as Record<string, unknown[]>)) {
        const [tabla, columna] = clave.split("|");
        cascada += await tx.$executeRawUnsafe(
          `INSERT INTO ${tabla} SELECT * FROM json_populate_recordset(NULL::${tabla}, $1::json) x
           WHERE EXISTS (SELECT 1 FROM ejercicios e WHERE e.id = x.${comillas(columna)}) ON CONFLICT DO NOTHING`,
          JSON.stringify(filas),
        );
      }
      let vinculos = 0;
      for (const [clave, pares] of Object.entries(r.vinculos as Record<string, Array<[string, string]>>)) {
        const [tabla, columna] = clave.split("|");
        if (pares.length === 0) continue;
        vinculos += await tx.$executeRawUnsafe(
          `UPDATE ${tabla} t SET ${comillas(columna)} = v.e
           FROM unnest($1::text[], $2::text[]) AS v(id, e)
           WHERE t.id::text = v.id AND t.${comillas(columna)} IS NULL AND EXISTS (SELECT 1 FROM ejercicios x WHERE x.id = v.e)`,
          pares.map((p) => p[0]),
          pares.map((p) => p[1]),
        );
      }
      await tx.logAuditoria.create({
        data: {
          usuarioId: null,
          accion: ACCION_RESTAURADO,
          entidad: "Ejercicio",
          entidadId: "lote",
          datosNuevos: { respaldo: path.basename(a.archivo as string), sha256: sha256(bruto), ejercicios: insertados, enCascada: cascada, vinculos },
        },
      });
      return { insertados, cascada, vinculos };
    },
    { maxWait: 20_000, timeout: 600_000 },
  );
  const omitidos = r.ejercicios.length - resultado.insertados;
  console.log(`✓ Restaurados ${resultado.insertados} de ${r.ejercicios.length} ejercicios, ${resultado.cascada} filas en cascada y ${resultado.vinculos} vínculos.`);
  if (omitidos > 0) console.log(`  ${omitidos} no se restauraron porque ya existe uno igual (mismo id o mismo enunciado en el catálogo maestro).`);
}

async function main() {
  const a = leerArgumentos(process.argv.slice(2));
  const url = process.env.DIRECT_URL?.trim() || process.env.DATABASE_URL?.trim();
  if (!url) throw new Error("Falta DIRECT_URL o DATABASE_URL.");
  const { host, base } = describirUrl(url);
  console.log(`Base: «${base}» en ${host} · modo: ${a.modo}${a.modo !== "restaurar" ? ` · alcance: ${a.alcance}` : ""}`);
  if (a.modo !== "simular" && a.base !== base) {
    throw new Error(`Para escribir hay que confirmar la base con --base ${base} (se recibió ${a.base ?? "nada"}).`);
  }
  const prisma = new PrismaClient({ datasources: { db: { url } } });
  try {
    if (a.modo === "simular") {
      const candidatos = await elegir(prisma, a.alcance);
      if (candidatos.length === 0) {
        console.log("\nNo hay ejercicios antiguos que borrar.");
        return;
      }
      const inf = await informe(prisma, candidatos.map((c) => c.id), await clavesForaneas(prisma));
      imprimirInforme(candidatos, inf);
      const b = bloqueos(inf);
      if (b.length > 0) console.log(`\n⚠ El borrado se detendría: ${b.map((x) => `${x.tabla}.${x.columna}`).join(", ")}.`);
      console.log(`\nSIMULACIÓN: no se borró nada. Para borrar (con respaldo previo):\n  node --experimental-strip-types scripts/limpiar-ejercicios-antiguos.ts --ejecutar --base ${base}${a.alcance !== "todos" ? ` --alcance ${a.alcance}` : ""}`);
    } else if (a.modo === "ejecutar") {
      await ejecutar(prisma, a, base);
    } else {
      await restaurar(prisma, a, base);
    }
  } finally {
    await prisma.$disconnect();
  }
}

main().catch((e) => {
  // Sólo el mensaje: nunca la URL ni la traza.
  console.error(`✗ ${e instanceof Error ? e.message : String(e)}`);
  process.exit(1);
});
