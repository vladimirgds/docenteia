/**
 * T6 → T18 — ¿El adaptador Prisma del importador encaja con el esquema REAL?
 *
 * Hasta T18 el bloque A era un borrador (`ingesta/bd_t5/`) y esta prueba
 * generaba un cliente aparte a partir de él. El cliente lo aprobó el
 * 14-12-2026 y ya está en `prisma/schema.prisma` y en la migración
 * `20261215100000_paquetes_curriculares`. Ahora se comprueba, sin base de datos:
 *
 *   1. el esquema declara los modelos y columnas del bloque A;
 *   2. la migración existe, es la última, y su SQL es EXACTAMENTE el del
 *      borrador revisado (sólo cambia la cabecera de comentarios);
 *   3. con `tsc`, que el cliente generado de la app es asignable a
 *      `ClientePrismaImportacion` (lib/ingesta/almacen-prisma.ts) y que, sin
 *      `paqueteCurricular`, no lo sería (control negativo: la comprobación no
 *      es trivial);
 *   4. que `lib/ingesta/admin-servidor.ts` usa `crearAlmacenPrisma(prisma)`
 *      sin `as any`.
 *
 *   node qa/ingesta-tipos-prisma.mjs   (antes: `npx prisma generate`)
 */

import { spawnSync } from "node:child_process";
import { mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SALIDA = path.join(RAIZ, "node_modules", ".cache", "ingesta-t18-tipos");
const MIGRACION = "20261215100000_paquetes_curriculares";
const barra = (p) => p.split(path.sep).join("/");
const leer = (...p) => readFileSync(path.join(RAIZ, ...p), "utf8").replace(/\r\n/g, "\n");

let ok = 0;
let fallos = 0;
function check(nombre, condicion, detalle = "") {
  if (condicion) {
    ok++;
    console.log(`  ✓ ${nombre}`);
  } else {
    fallos++;
    console.log(`  ✗ ${nombre}${detalle ? `\n${detalle}` : ""}`);
  }
}

// 1. Esquema
const esquema = leer("prisma", "schema.prisma");
check("schema.prisma declara PaqueteCurricular (vigente, version) y PaqueteEjercicio",
  /model PaqueteCurricular \{[\s\S]*vigente[\s\S]*version[\s\S]*\n\}/.test(esquema) && /model PaqueteEjercicio \{/.test(esquema));
const bloque = (m) => esquema.split(`model ${m} {`)[1]?.split("\n}")[0] ?? "";
check("NodoConocimiento, Ejercicio y Procedimiento tienen paqueteId (y capacidadCneb donde toca)",
  /paqueteId\s+String\?/.test(bloque("NodoConocimiento")) && /paqueteId\s+String\?/.test(bloque("Ejercicio")) && /capacidadCneb\s+String\?/.test(bloque("Ejercicio"))
  && /paqueteId\s+String\?/.test(bloque("Procedimiento")) && /capacidadCneb\s+String\?/.test(bloque("Procedimiento")));

// 2. Migración
const migraciones = readdirSync(path.join(RAIZ, "prisma", "migrations")).filter((d) => /^\d/.test(d)).sort();
check(`la migración ${MIGRACION} existe y es la última`, migraciones.at(-1) === MIGRACION, migraciones.slice(-3).join(", "));
const cuerpo = (sql) => sql.slice(sql.indexOf("-- CreateEnum"));
const migracion = leer("prisma", "migrations", MIGRACION, "migration.sql");
const borrador = leer("ingesta", "bd_t5", "A_paquetes_curriculares.sql");
check("su SQL es idéntico al del borrador revisado (sólo cambia la cabecera)", migracion.includes("-- CreateEnum") && cuerpo(migracion) === cuerpo(borrador));
check("la cabecera ya no dice «NO APLICADO» y documenta la reversión", !/NO APLICADO|NO ESTÁ EN prisma\/migrations/.test(migracion) && /Reversión/.test(migracion));

// 3. Tipos
rmSync(SALIDA, { recursive: true, force: true });
mkdirSync(SALIDA, { recursive: true });
const relativo = (destino) => {
  const r = barra(path.relative(SALIDA, destino));
  return r.startsWith(".") ? r : `./${r}`;
};
writeFileSync(
  path.join(SALIDA, "verificar.ts"),
  [
    `import type { PrismaClient } from "@prisma/client";`,
    `import type { ClientePrismaImportacion } from "${relativo(path.join(RAIZ, "lib", "ingesta", "almacen-prisma.ts"))}";`,
    `declare const actual: PrismaClient;`,
    `declare const sinPaquetes: Omit<PrismaClient, "paqueteCurricular">;`,
    `export const conMigracion: ClientePrismaImportacion = actual;`,
    `// @ts-expect-error — sin el modelo del bloque A no encajaría.`,
    `export const sinMigrar: ClientePrismaImportacion = sinPaquetes;`,
    ``,
  ].join("\n"),
  "utf8",
);
writeFileSync(
  path.join(SALIDA, "tsconfig.json"),
  JSON.stringify({ extends: relativo(path.join(RAIZ, "tsconfig.json")), compilerOptions: { noEmit: true, incremental: false, plugins: [] }, files: ["verificar.ts"], include: [] }, null, 2),
  "utf8",
);
const tsc = spawnSync(process.execPath, [path.join(RAIZ, "node_modules", "typescript", "bin", "tsc"), "-p", path.join(SALIDA, "tsconfig.json")], { cwd: RAIZ, encoding: "utf8" });
check("el cliente generado de la app encaja en ClientePrismaImportacion; sin paqueteCurricular, no", tsc.status === 0, `${tsc.stdout ?? ""}${tsc.stderr ?? ""}`);
rmSync(SALIDA, { recursive: true, force: true });

// 4. Cableado
const servidor = leer("lib", "ingesta", "admin-servidor.ts");
const sinComentarios = servidor.replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "");
check("admin-servidor usa crearAlmacenPrisma(prisma), sin `as any`",
  /const ALMACEN: AlmacenImportacion = crearAlmacenPrisma\(prisma\);/.test(sinComentarios) && !/as any|as unknown as/.test(sinComentarios));

console.log(`\nTipos Prisma del importador: ${ok} correctas, ${fallos} fallidas`);
process.exit(fallos === 0 ? 0 : 1);
