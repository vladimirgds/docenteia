// T19 — El motor lee los enunciados en LaTeX de los libros.
//
// Hasta T19 el importador rechazaba el capítulo entero si un ejercicio traía
// `\frac{x}{3} = 5`, `x^{2}` o `\sqrt{16}` (T18 §4): el validador tomaba las
// llaves por huecos de plantilla y el motor no entendía `\frac`. Ahora una
// única traducción (lib/matematicas/latex-motor.ts) la usan el validador, el
// corrector de la práctica y los pasos del motor.
//
//   node --experimental-strip-types --no-warnings qa/t19-latex-motor.mjs
//
// Sin base de datos ni servidor.

import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { latexAMotor, pareceLatex, separarLatexSinDelimitar } from "../lib/matematicas/latex-motor.ts";
import { resolverConDetalle, resolverEjercicio } from "../lib/leccion/correccion.ts";
import { validarEjercicio } from "../lib/docente/validador.ts";
import { pasosDeterministas } from "../lib/docente/ejercicios.ts";
import { mapearPaquete } from "../lib/ingesta/mapeo.ts";
import { PAQUETES_DEMOSTRACION } from "../lib/revision/demostracion.ts";
import { bancoDeEjercicios } from "../src/lsgPrompt.js";

let ok = 0;
const fallos = [];
function check(nombre, condicion, detalle = "") {
  if (condicion) {
    ok++;
    console.log(`  ✓ ${nombre}`);
  } else {
    fallos.push(nombre);
    console.log(`  ✗ ${nombre}${detalle ? ` — ${JSON.stringify(detalle)}` : ""}`);
  }
}
const r = String.raw;

console.log("\n · A. Traducción LaTeX → notación del motor");
for (const [latex, plano] of [
  [r`\frac{x}{3} = 5`, "x/3 = 5"],
  [r`\frac{x+1}{2} = 4`, "(x + 1)/2 = 4"],
  [r`$\frac{x}{4} - 2 = 1$`, "x/4 - 2 = 1"],
  [r`\frac{1}{2} + \frac{1}{4}`, "1/2 + 1/4"],
  [r`\sqrt{16} + 1`, "sqrt(16) + 1"],
  [r`2\left(x+1\right) = 10`, "2(x + 1) = 10"],
  [r`Resuelve: \frac{x}{3} = 5`, "Resuelve: x/3 = 5"],
  [r`\frac{d}{dx} x^{3}`, "Deriva: x³"],
]) {
  check(`${latex} → ${plano}`, latexAMotor(latex) === plano, latexAMotor(latex));
}
check("un comando desconocido (\\int) se deja escrito: no se inventa una lectura", latexAMotor(r`\int x dx`).includes(r`\int`));
check("la llave suelta {a} (hueco de plantilla) sobrevive a la traducción", latexAMotor(r`\frac{{a}}{3} = 5`).includes("{a}"), latexAMotor(r`\frac{{a}}{3} = 5`));

console.log("\n · B. El motor califica el LaTeX con la respuesta correcta");
for (const [enunciado, tema, respuesta] of [
  [r`\frac{x}{3} = 5`, "ecuaciones_lineales", "15"],
  [r`\frac{x+1}{2} = 4`, "ecuaciones_lineales", "7"],
  [r`\frac{2x-1}{3} = x - 3`, "ecuaciones_lineales", "8"],
  [r`\frac{3}{4}x = 6`, "ecuaciones_lineales", "8"],
  [r`2\left(x+1\right) = 10`, "ecuaciones_lineales", "4"],
  [r`\frac{1}{2} + \frac{1}{4}`, "fracciones", "3/4"],
  [r`\frac{1}{2} + \frac{1}{4}`, "aritmetica", "3/4"],
  [r`2^{3} + 1`, "aritmetica", "9"],
  [r`\sqrt{16} + 1`, "aritmetica", "5"],
  [r`\sqrt[3]{27}`, "aritmetica", "3"],
  [r`3 \cdot 4`, "aritmetica", "12"],
  [r`x^{2} - 9`, "factorizacion", "(x - 3)(x + 3)"],
  [r`x^{3} + 2x`, "derivadas", "3x² + 2"],
  [r`\frac{d}{dx} x^{3}`, "derivadas", "3x²"],
]) {
  const calculada = resolverEjercicio(enunciado, tema);
  check(`${tema}: ${enunciado} → ${respuesta}`, calculada === respuesta, calculada);
}
check("derivadas con detalle: \\frac{d}{dx} x^{3} cita la regla de la potencia",
  resolverConDetalle(r`\frac{d}{dx} x^{3}`, "derivadas").reglas.includes("regla de la potencia"));
check("lo que el motor no sabe leer sigue sin respuesta (null), nunca un número inventado", resolverEjercicio(r`\int x dx`, "aritmetica") === null);
check("una ecuación que no es lineal no la resuelve el lineal general", resolverEjercicio("x^2 = 9", "ecuaciones_lineales") === null);

console.log("\n · C. Sin LaTeX, nada cambia");
const banco = bancoDeEjercicios();
const tocados = banco.filter((e) => latexAMotor(e.enunciado) !== e.enunciado);
check(`los ${banco.length} enunciados del banco sembrado pasan intactos por la traducción`, banco.length > 100 && tocados.length === 0, tocados.slice(0, 3).map((e) => e.enunciado));
check("ninguno parece LaTeX", banco.every((e) => !pareceLatex(e.enunciado)));
for (const [e, tema, resp] of [["2x + 4 = 10", "ecuaciones_lineales", "3"], ["Ejercicio 1: 5x", "derivadas", "5"], ["3(2)+1", "aritmetica", "7"], ["1/2 + 1/4", "fracciones", "3/4"]]) {
  check(`texto plano de siempre: ${e} → ${resp}`, resolverEjercicio(e, tema) === resp, resolverEjercicio(e, tema));
}

console.log("\n · D. El validador de la app");
const valido = validarEjercicio({ enunciado: r`\frac{x}{3} = 5`, respuestaCorrecta: "15", motor: "ECUACIONES_LINEALES", pistas: ["p1", "p2", "p3"] });
check("\\frac{x}{3} = 5 con respuesta 15 → válido y VERIFICADO por el motor", valido.valido && valido.verificado, valido.errores);
const malo = validarEjercicio({ enunciado: r`\frac{x}{3} = 5`, respuestaCorrecta: "14", motor: "ECUACIONES_LINEALES", pistas: ["p1", "p2", "p3"] });
check("…con respuesta 14 → bloqueado: el motor calcula 15", !malo.valido && malo.errores.some((e) => e.includes("15")), malo.errores);
const hueco = validarEjercicio({ enunciado: r`\frac{{a}}{3} = 5`, respuestaCorrecta: "15", motor: null, pistas: ["p1", "p2", "p3"] });
check("un hueco {a} dentro de un \\frac sin marcar plantilla sigue siendo un error", !hueco.valido && hueco.errores.some((e) => e.includes("{a}")), hueco.errores);
check("los pasos del motor también salen del texto traducido", pasosDeterministas(r`\frac{x}{3} = 5`, "ECUACIONES_LINEALES").length > 0);

console.log("\n · E. El capítulo de demostración ya no se rechaza");
const demo = PAQUETES_DEMOSTRACION.find((p) => p.id === "demo-ecuaciones").paquete;
check("el capítulo de demostración trae un ejercicio con \\frac", demo.ejercicios.some((e) => String(e.enunciado_katex).includes(r`\frac`)));
const mapeo = mapearPaquete({
  paquete: demo,
  identificacion: { codigoPaquete: demo.metadata_catalogo.codigo_paquete, sha256: "0".repeat(64) },
  motor: "ECUACIONES_LINEALES",
});
check("el mapeo a la app no da ningún error (antes: ejercicio_no_valido_app)", mapeo.ok === true, mapeo.ok ? "" : mapeo.errores.map((e) => `${e.codigo} ${e.ruta}`));
const planLatex = mapeo.ok ? mapeo.plan.ejercicios.find((e) => e.enunciado === r`\frac{x}{3} = 5`) : null;
check("…con sus 4 ejercicios; el de LaTeX se guarda en LaTeX, respuesta 15, verificado",
  mapeo.ok && mapeo.plan.ejercicios.length === 4 && planLatex?.respuestaCorrecta === "15" && planLatex?.informeValidacion?.verificado === true,
  mapeo.ok ? { n: mapeo.plan.ejercicios.length, r: planLatex?.respuestaCorrecta } : "");

console.log("\n · F. El alumno ve la fórmula compuesta, no las barras");
const partes = separarLatexSinDelimitar(r`\frac{x}{3} = 5`);
check("\\frac{x}{3} = 5 (sin $) → una fórmula para KaTeX", partes?.length === 1 && partes[0].tipo === "linea" && partes[0].contenido === r`\frac{x}{3} = 5`, partes);
const conProsa = separarLatexSinDelimitar(r`Resuelve: \frac{x+1}{2} = 4`);
check("«Resuelve: …» → la palabra queda como prosa y el resto es fórmula",
  conProsa?.length === 2 && conProsa[0].tipo === "texto" && conProsa[0].contenido === "Resuelve: " && conProsa[1].contenido === r`\frac{x+1}{2} = 4`, conProsa);
check("con $…$ no interviene: manda el camino de siempre", separarLatexSinDelimitar(r`$\frac{1}{2}$ de 10`) === null);
check("ni con texto plano ni con plantillas ({a}x = {b})", separarLatexSinDelimitar("2x - 3 = 11") === null && separarLatexSinDelimitar("{a}x = {b}") === null);
check(`ningún enunciado del banco sembrado cambia de presentación`, banco.every((e) => separarLatexSinDelimitar(e.enunciado) === null));
const raiz = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const componente = readFileSync(path.join(raiz, "components/math.tsx"), "utf8");
check("TextoMatematico usa esta separación antes de la detección en notación plana",
  componente.indexOf("separarLatexSinDelimitar(texto)") > componente.indexOf("separarFormulas(texto)") && componente.indexOf("separarLatexSinDelimitar(texto)") < componente.indexOf("separarProsaYMatematicas(texto)"));
const gestor = readFileSync(path.join(raiz, "components/docente/gestor-ejercicios.tsx"), "utf8");
check("la tabla «Banco de ejercicios» muestra el enunciado compuesto (TextoMatematico)", /<TextoMatematico texto=\{e\.enunciado\} \/>/.test(gestor));

console.log(`\n ${ok} comprobaciones superadas · ${fallos.length} fallidas\n`);
process.exit(fallos.length === 0 ? 0 : 1);
