// ¿CORRIGE BIEN UNA RESPUESTA CON INTERVALOS?
//
// Cap. «Intervalos» del libro (T32). El corrector heredado comparaba texto:
// «]-2; 7]» no era «⟨-2; 7]» y «x>=2» no era «x \ge 2», así que un alumno con la
// respuesta correcta salía con error. Ahora la respuesta se lee como conjunto.
// También se comprueba que nada cambia para números, pares y expresiones, y
// que el validador del docente acepta los intervalos del libro.
//
//   node --experimental-strip-types qa/intervalos.mjs

import { compararRespuesta } from "../lib/matematicas/equivalencia.ts";
import { leerConjunto, pareceIntervalo } from "../lib/matematicas/intervalos.ts";
import { delimitadorSinCerrar } from "../lib/docente/validador.ts";
import { huecosDe } from "../lib/docente/parametros.ts";

let ok = 0;
const fallos = [];
function check(nombre, condicion) {
  if (condicion) {
    ok++;
    console.log(`   ✓ ${nombre}`);
  } else {
    fallos.push(nombre);
    console.log(`   ✗ ${nombre}`);
  }
}
const acepta = (dada, esperada) => compararRespuesta(dada, esperada).correcto;

console.log("\n1. La misma respuesta en cualquier notación");
for (const dada of ["⟨-2; 7]", "]-2; 7]", "(-2; 7]", "(-2, 7]", "<-2; 7]", "x ∈ ⟨-2; 7]", "x \\in \\left]-2; 7\\right]",
  "-2 < x <= 7", "-2 < x \\le 7", "\\langle -2; 7]", " ]-2;7] "]) {
  check(`«${dada}» = ⟨-2; 7]`, acepta(dada, "\\langle -2; 7]"));
}
check("[3; +∞⟩ = [3, inf)", acepta("[3, inf)", "[3; +\\infty\\rangle"));
check("[3; +∞⟩ = x >= 3", acepta("x >= 3", "[3; +\\infty\\rangle"));
check("[3; +∞⟩ = 3 <= x", acepta("3 <= x", "[3; +\\infty\\rangle"));
check("unión con ∪", acepta("⟨-5; -2⟩ ∪ ⟨0; 6]", "\\langle -5; -2\\rangle \\cup \\langle 0; 6]"));
check("unión con U y en otro orden", acepta("(0, 6] U (-5, -2)", "\\langle -5; -2\\rangle \\cup \\langle 0; 6]"));
check("fracción como extremo", acepta("(1/2; 4]", "\\langle \\frac{1}{2}; 4]"));
check("x>=2 = x \\ge 2 (desigualdades de capítulos anteriores)", acepta("x>=2", "x \\ge 2"));
check("3 < x = x > 3", acepta("3 < x", "x > 3"));
check("intervalos que se tocan se unen", acepta("[1; 3] ∪ ⟨3; 5]", "[1; 5]"));

console.log("\n2. Una respuesta distinta sigue siendo incorrecta");
for (const dada of ["[-2; 7]", "⟨-2; 7⟩", "⟨-2; 8]", "⟨-3; 7]", "-2 <= x <= 7", "x > -2", "7"]) {
  check(`«${dada}» ≠ ⟨-2; 7]`, !acepta(dada, "\\langle -2; 7]"));
}
check("x > 4 ≠ x > 3", !acepta("x > 4", "x > 3"));
check("unión incompleta ≠", !acepta("⟨-5; -2⟩", "\\langle -5; -2\\rangle \\cup \\langle 0; 6]"));
check("[3; ∞] no es un intervalo válido", leerConjunto("[3; ∞]") === null);

console.log("\n3. Nada cambia para lo que no es un intervalo");
check("8 = 8", acepta("8", "8"));
check("8 ≠ 9", !acepta("9", "8"));
check("par (2; 3) no se lee como intervalo", !pareceIntervalo("(2; 3)"));
check("par (2; 3) = (2; 3)", acepta("(2; 3)", "(2; 3)"));
check("expresión equivalente", acepta("x^2 + 2x", "2x + x^2"));
check("x = 5 no es un intervalo", !pareceIntervalo("x = 5"));

console.log("\n4. El validador del docente acepta los intervalos del libro");
check("«[-2; 2\\rangle» no es un corchete sin cerrar", delimitadorSinCerrar("A = [-2; 2\\rangle;\\ A \\cap B") === null);
check("«]-5; 0]» tampoco", delimitadorSinCerrar("A = \\left]-5; 0\\right]") === null);
check("plantilla «\\langle {a}; {b}\\rangle»", delimitadorSinCerrar("x \\in \\langle {a}; {b}\\rangle") === null);
check("un corchete de verdad sin cerrar se sigue avisando", delimitadorSinCerrar("2[x + 1") !== null);
check("\\mathbb{Z} no es un hueco", JSON.stringify(huecosDe("x \\in \\langle {a}; {b}\\rangle;\\ \\max_{\\mathbb{Z}}(x)")) === '["a","b"]');

console.log(`\n${ok} comprobaciones correctas, ${fallos.length} fallos`);
if (fallos.length) {
  console.log(fallos.map((f) => `  - ${f}`).join("\n"));
  process.exit(1);
}
