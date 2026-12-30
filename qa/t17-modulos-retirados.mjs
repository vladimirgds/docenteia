// T17 — Módulos del docente RETIRADOS (pedido del cliente, 14-12-2026):
// Banco («Mis bancos»), Procedimientos, Métodos y Habilidades. Se OCULTAN, no
// se borran (lib/docente/modulos-retirados.ts).
//
//   node --experimental-strip-types --no-warnings qa/t17-modulos-retirados.mjs
//
// Sin base de datos ni servidor: reglas puras + lectura del código.

import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { esRutaRetirada, FICHAS_METODO_RETIRADAS, MODULOS_RETIRADOS } from "../lib/docente/modulos-retirados.ts";
import { zonaDe } from "../lib/rbac.ts";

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
const leer = (f) => readFileSync(path.join(RAIZ, f), "utf8").replace(/\r\n/g, "\n");

console.log("\n · A. Qué rutas se retiran");
check("exactamente los cuatro módulos pedidos", JSON.stringify(MODULOS_RETIRADOS) === JSON.stringify(["/docente/bancos", "/docente/procedimientos", "/docente/metodos", "/docente/habilidades"]));
for (const r of ["/docente/bancos", "/docente/procedimientos", "/docente/procedimientos/abc/previa", "/docente/metodos", "/docente/habilidades"]) {
  check(`retirada: ${r}`, esRutaRetirada(r));
}
for (const r of ["/docente", "/docente/ejercicios", "/docente/curriculo", "/docente/crear-tema", "/docente/aulas", "/docente/asignar-tarea", "/docente/tutoria", "/docente/bancosx", "/docente/metodos-nuevos",
  "/estudiante/pizarra", "/estudiante/pizarra/abc", "/estudiante/leccion", "/admin/ejercicios", "/admin/revision", "/gestor"]) {
  check(`NO retirada: ${r}`, !esRutaRetirada(r));
}
check("la ficha de método de las tareas se oculta con Métodos", FICHAS_METODO_RETIRADAS === true);

console.log("\n · B. Middleware: redirige SÓLO páginas, después de la autorización");
{
  const mw = leer("middleware.ts");
  const autorizacion = mw.indexOf("if (!puedeAcceder(usuario.rol, pathname))");
  const retiro = mw.indexOf("if (esRutaRetirada(pathname))");
  check("el redirect existe y va a /docente", retiro > 0 && /esRutaRetirada\(pathname\)\) \{\n\s+return NextResponse\.redirect\(new URL\("\/docente", req\.nextUrl\)\)/.test(mw));
  check("está DESPUÉS de exigir sesión y rol (no abre nada a quien no podía entrar)", autorizacion > 0 && retiro > autorizacion);
  check("las rutas /api no son una zona: el middleware las deja pasar antes de llegar al retiro (la pizarra del alumno y el tutor siguen)",
    zonaDe("/api/docente/procedimientos") === undefined && zonaDe("/api/estudiante/procedimientos") === undefined && zonaDe("/api/docente/habilidades") === undefined);
  check("el módulo no importa nada (corre en el edge)", !/^import /m.test(leer("lib/docente/modulos-retirados.ts")));
}

console.log("\n · C. Interfaz");
{
  const nav = leer("components/docente/navegacion.tsx");
  check("el menú del docente filtra los módulos retirados", /\]\.filter\(\(s\) => !esRutaRetirada\(s\.href\)\)/.test(nav));
  check("…y conserva Ejercicios, Aulas, Asignar tarea y Tutoría", ["/docente/ejercicios", "/docente/aulas", "/docente/asignar-tarea", "/docente/tutoria"].every((r) => nav.includes(`href: "${r}"`)));
  const form = leer("components/docente/formulario-tarea.tsx");
  check("el formulario de tareas no pide fichas de método", /if \(!usaBanco \|\| FICHAS_METODO_RETIRADAS\) \{/.test(form) && /\{!FICHAS_METODO_RETIRADAS && \(/.test(form));
  // Ningún otro enlace de la app a las pantallas retiradas (salvo dentro de ellas mismas).
  const enlaces = [];
  const recorrer = (dir) => {
    for (const e of readdirSync(path.join(RAIZ, dir), { withFileTypes: true })) {
      const p = path.join(dir, e.name).replace(/\\/g, "/");
      if (e.isDirectory()) {
        if (!MODULOS_RETIRADOS.some((m) => `/${p}`.startsWith(`/app${m}`))) recorrer(p);
      } else if (/\.tsx?$/.test(e.name)) {
        const s = leer(p);
        for (const m of MODULOS_RETIRADOS) {
          if (new RegExp(`["\`]${m}(?:[/"\`?$])`).test(s) && !p.startsWith("components/docente/gestor-") && p !== "components/docente/navegacion.tsx" && p !== "lib/docente/modulos-retirados.ts") enlaces.push(`${p} → ${m}`);
        }
      }
    }
  };
  recorrer("app");
  recorrer("components");
  check("ninguna otra pantalla enlaza a un módulo retirado", enlaces.length === 0, enlaces.join(", "));
}

console.log("\n · D. Nada se borra");
{
  const migraciones = readdirSync(path.join(RAIZ, "prisma", "migrations")).filter((d) => /^\d/.test(d));
  const borran = migraciones.filter((m) => /DROP TABLE "(procedimientos|habilidades|fichas_metodo|bancos)|DELETE FROM "(procedimientos|habilidades|fichas_metodo)/i.test(leer(`prisma/migrations/${m}/migration.sql`).replace(/--.*$/gm, "")));
  check("ninguna migración borra tablas ni registros de esos módulos (sin contar comentarios de reversión)", borran.length === 0, borran.join(", "));
}

console.log(`\nT17 · módulos retirados: ${ok} correctas, ${fallos.length} fallidas`);
process.exit(fallos.length ? 1 : 0);
