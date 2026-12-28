// Ruta relativa y con extensión, no el alias "@/": este módulo lo importan
// Next.js y los scripts de qa/, que se ejecutan con Node a secas.
import { analizar, escribir } from "./expresiones.ts";

/**
 * LATEX → NOTACIÓN DEL MOTOR (T19).
 *
 * Los capítulos extraídos de los libros escriben los enunciados en LaTeX:
 * `\frac{x}{3} = 5`, `x^{2} - 9`, `\sqrt{16} + 1`. El alumno los ve compuestos
 * con KaTeX, y así se guardan. Pero el motor determinista que verifica y
 * CALIFICA sólo lee notación plana (`x/3 = 5`), y el validador de la app
 * tomaba las llaves de `\frac{x}{3}` por huecos de plantilla. Resultado: el
 * importador rechazaba el capítulo entero (T18 §4).
 *
 * Esta función es la única traducción. La usan el validador, el corrector de
 * la práctica y los pasos del motor, de modo que lo que se VERIFICA al importar
 * y lo que se CALIFICA al alumno salen del mismo texto.
 *
 * Reglas de seguridad:
 *  · Un texto sin marcas de LaTeX se devuelve TAL CUAL: los ejercicios que ya
 *    existen no cambian de comportamiento.
 *  · Sólo se traducen las llaves que son argumento de un comando (`\frac`,
 *    `\sqrt`) o de un exponente o subíndice. Una llave suelta, `{a}`, es un
 *    hueco de plantilla en esta app y se deja donde está, para que el
 *    validador la siga viendo.
 *  · Si queda un comando que no se conoce (`\int`, `\sum`…), se deja escrito:
 *    el motor no lo leerá y el ejercicio quedará sin verificar, que es la
 *    respuesta honesta. Nunca se inventa una lectura.
 */
export function latexAMotor(texto: string): string {
  const original = String(texto ?? "");
  if (!pareceLatex(original)) return original;

  let s = original
    // Delimitadores de fórmula: $…$, $$…$$, \(…\), \[…\].
    .replace(/\$\$?/g, " ")
    .replace(/\\[()[\]]/g, " ")
    // Paréntesis escalables y espaciado tipográfico.
    .replace(/\\left\s*|\\right\s*/g, "")
    // Sistema de ecuaciones (T29): `\begin{cases} x + y = 6 \\ x - y = 2 \end{cases}`
    // son filas, no huecos: `{cases}` es el nombre del entorno. Queda
    // «x + y = 6 ; x - y = 2», que el motor no resuelve (sin verificar, que es
    // lo honesto) y que el validador ya no confunde con una plantilla.
    .replace(/\\begin\s*\{(?:cases|array|aligned)\}(?:\s*\{[a-z|]*\})?/g, " ")
    .replace(/\\end\s*\{(?:cases|array|aligned)\}/g, " ")
    .replace(/\\\\/g, " ; ")
    .replace(/&/g, " ")
    .replace(/\\[,;!:> ]|\\quad|\\qquad/g, " ")
    // Operadores.
    .replace(/\\cdot|\\times|\\ast/g, "*")
    .replace(/\\div/g, "/")
    .replace(/\\(?:operatorname|mathrm|text)\s*\{\s*([A-Za-z]+)\s*\}/g, "$1")
    // Notación de Leibniz: `\frac{d}{dx}` NO es una fracción. Leída como tal,
    // "\frac{d}{dx} x^{3}" se convertía en d/(d·x)·x³ y el motor respondía 2x.
    // Se reescribe como la orden que entiende el motor, con dos puntos para que
    // la forma canónica sólo toque lo que va detrás.
    .replace(/\\[dt]?frac\s*\{\s*d\s*\}\s*\{\s*d\s*[a-z]\s*\}/g, " Deriva: ");

  // De dentro hacia fuera: sólo se reescriben los grupos SIN llaves dentro, y
  // se repite hasta que no quede ninguno. Así `\frac{\frac{1}{2}}{3}` se
  // resuelve en dos vueltas sin un analizador de llaves aparte.
  for (let vuelta = 0; vuelta < 20; vuelta++) {
    const antes = s;
    s = s
      .replace(/\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}/g, "(($1)/($2))")
      .replace(/\\sqrt\s*\[([^\][{}]*)\]\s*\{([^{}]*)\}/g, "(($2)^(1/($1)))")
      .replace(/\\sqrt\s*\{([^{}]*)\}/g, "sqrt($1)")
      .replace(/\^\s*\{([^{}]*)\}/g, "^($1)")
      .replace(/_\s*\{([^{}]*)\}/g, "_($1)");
    if (s === antes) break;
  }

  s = s.replace(/\s+/g, " ").trim();
  return canonica(s);
}

/**
 * LaTeX SIN `$…$` → partes para componer (T19).
 *
 * El contrato v2.2 define `enunciado_katex` como una fórmula KaTeX, sin
 * delimitadores: `\frac{x}{3} = 5`. El componente de texto matemático sólo
 * componía lo que venía entre `$…$`, y lo demás lo detectaba como notación
 * plana, así que el alumno veía `\frac{x}{3} = 5` tal cual, con barras.
 *
 * Si el texto lleva marcas inequívocas de LaTeX y ningún `$`, se compone como
 * UNA fórmula. Las palabras del principio ("Resuelve:") se quedan como prosa.
 * Devuelve null si el texto no es de este tipo: entonces manda el camino de
 * siempre, y nada de lo que ya se mostraba cambia.
 */
export function separarLatexSinDelimitar(texto: string): Array<{ tipo: "texto" | "linea"; contenido: string }> | null {
  const t = String(texto ?? "");
  if (t.includes("$") || !pareceLatex(t)) return null;
  const m = t.match(/^((?:[A-Za-zÁÉÍÓÚÜÑáéíóúüñ¿¡]{2,}[,.;:!?]?\s+)*)([\s\S]+)$/);
  const prosa = m?.[1] ?? "";
  const formula = (m?.[2] ?? t).trim();
  if (!formula) return null;
  return [...(prosa ? [{ tipo: "texto" as const, contenido: prosa }] : []), { tipo: "linea" as const, contenido: formula }];
}

/** ¿Lleva el texto alguna marca inequívoca de LaTeX? */
export function pareceLatex(texto: string): boolean {
  return /\\[a-zA-Z()[\],;!:]|\$|[\^_]\s*\{/.test(String(texto ?? ""));
}

/**
 * Los paréntesis que deja la traducción son correctos pero estorban a los
 * solvers heredados, que leen con expresiones regulares: `((x)/(3)) = 5` no lo
 * reconocen y `x/3 = 5` sí. Cada miembro que el analizador entiende se reescribe
 * en su forma canónica (`x/3`, `(x + 1)/2`, `1/2 + 1/4`). Lo que no entiende
 * —un rótulo, palabras— se deja como está.
 */
function canonica(s: string): string {
  return s
    .split("=")
    .map((miembro) => {
      const limpio = miembro.trim();
      const arbol = analizar(limpio);
      if (arbol) return escribir(arbol);
      // "Resuelve: ((x)/(3))" → el rótulo se conserva y se reescribe lo de después.
      const dosPuntos = limpio.lastIndexOf(":");
      if (dosPuntos >= 0) {
        const cola = analizar(limpio.slice(dosPuntos + 1).trim());
        if (cola) return `${limpio.slice(0, dosPuntos + 1)} ${escribir(cola)}`;
      }
      return limpio;
    })
    .join(" = ");
}
