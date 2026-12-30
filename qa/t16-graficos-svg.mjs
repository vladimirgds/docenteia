// T16 — el generador vectorial (Python, ingesta/graficos) produce SVG que la
// APP acepta: se pasan por `comprobarSvg` (lib/ingesta/svg.ts), la lista blanca
// estricta del importador, que es más exigente que la del contrato
// (p. ej. «menos de 5 KB» estricto y sin `role`/`aria-*`).
//
//     node --experimental-strip-types --no-warnings qa/t16-graficos-svg.mjs
//
// Sin red ni base de datos. Necesita el entorno de Python del proyecto (.venv).

import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { comprobarSvg, MAX_BYTES_SVG } from "../lib/ingesta/svg.ts";

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const PYTHON =
  process.env.INGESTA_PYTHON ||
  [path.join(RAIZ, ".venv", "Scripts", "python.exe"), path.join(RAIZ, ".venv", "bin", "python")].find((r) => existsSync(r));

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

if (!PYTHON) {
  console.error("No se encontró el Python del proyecto (.venv). Ver ingesta/requirements.txt.");
  process.exit(1);
}

// Se reutilizan los ejemplos, los peores casos y el generador aleatorio de las
// pruebas de Python, recogiendo cada SVG que esas pruebas comprueban.
const programa = String.raw`
import json, random, sys, xml.etree.ElementTree as ET
sys.path[:0] = [sys.argv[1], sys.argv[1] + "/tests"]
import test_graficos_t16 as t
from graficos import EspecificacionNoValida, generar
grupos = {"ejemplos": [generar(s) for s in t.EJEMPLOS.values()], "peores": [], "aleatorias": []}
t._cumple = lambda svg: (grupos["peores"].append(svg), ET.fromstring(svg))[1]
for nombre in sorted(dir(t)):
    if nombre.startswith("test_peor_caso"):
        getattr(t, nombre)()
r = random.Random(20261213)
for _ in range(1000):
    try:
        grupos["aleatorias"].append(generar(t._aleatoria(r)))
    except EspecificacionNoValida:
        pass
sys.stdout.write(json.dumps(grupos))
`;

const r = spawnSync(PYTHON, ["-I", "-c", programa, path.join(RAIZ, "ingesta")], { encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });
if (r.status !== 0) {
  console.error(r.stderr);
  process.exit(1);
}
const grupos = JSON.parse(r.stdout);

console.log("\nLos SVG del generador pasan la lista blanca de la app (comprobarSvg)");
for (const [grupo, svgs] of Object.entries(grupos)) {
  const rechazados = svgs.map((s) => comprobarSvg(s)).filter((x) => !x.ok);
  const mayor = Math.max(...svgs.map((s) => Buffer.byteLength(s, "utf8")));
  check(`${grupo}: ${svgs.length} SVG, todos admitidos`, svgs.length > 0 && rechazados.length === 0, rechazados[0]?.motivo ?? "");
  check(`${grupo}: el mayor (${mayor} B) queda por debajo de ${MAX_BYTES_SVG} B`, mayor < MAX_BYTES_SVG);
}
check("las aleatorias son una muestra grande (≥ 400)", grupos.aleatorias.length >= 400, String(grupos.aleatorias.length));

console.log("\nLa comprobación de la app sigue siendo estricta (control)");
const base = grupos.ejemplos[0];
check("un `role` añadido se rechaza", !comprobarSvg(base.replace("<svg ", '<svg role="img" ')).ok);
check("un <script> añadido se rechaza", !comprobarSvg(base.replace("</svg>", "<script>alert(1)</script></svg>")).ok);
check("un evento añadido se rechaza", !comprobarSvg(base.replace("<title>", '<g onclick="x"></g><title>')).ok);

console.log(`\n${ok} comprobaciones correctas, ${fallos.length} fallos`);
if (fallos.length) {
  for (const f of fallos) console.log(`  - ${f}`);
  process.exit(1);
}
