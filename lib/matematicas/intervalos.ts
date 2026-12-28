/**
 * INTERVALOS Y DESIGUALDADES COMO CONJUNTOS (cap. «Intervalos» del libro).
 *
 * El corrector heredado compara texto: «]-2; 7]» no era «⟨-2; 7]», y ni siquiera
 * «x>=2» era «x \ge 2». Aquí cada respuesta se lee como un conjunto de números
 * reales y se comparan los conjuntos.
 *
 * Notaciones admitidas (la peruana del libro y las habituales):
 *   ⟨-2; 7]   \langle -2; 7]   ]-2; 7]   (-2; 7]   (-2, 7]   <-2; 7]
 *   [3; +∞⟩   [3; +\infty\rangle   [3, inf)
 *   ⟨-5; -2⟩ ∪ ⟨0; 6]   (también «U» o «u» entre intervalos)
 *   -2 < x \le 7   x >= 3   3 < x   x ∈ ⟨-2; 7]   ∅   ℝ
 *
 * Funciones puras. `null` = «esto no es un conjunto que sepa leer»: quien llama
 * sigue con el corrector de siempre.
 */

/** Un tramo de la recta: de `a` a `b` (pueden ser ±Infinity). */
export interface Tramo {
  a: number;
  b: number;
  aAbierto: boolean;
  bAbierto: boolean;
}

/** Un conjunto: tramos disjuntos y ordenados (un punto aislado es [p; p]). */
export type Conjunto = Tramo[];

const EPS = 1e-9;

function preparar(texto: string): string {
  return String(texto ?? "")
    .replace(/\$/g, "")
    .replace(/\\(?:left|right)\s*\./g, "")
    .replace(/\\(?:left|right|big|Big|bigl|bigr)(?![a-zA-Z])/g, "")
    .replace(/\\langle|〈|⟨/g, "⟨")
    .replace(/\\rangle|〉|⟩/g, "⟩")
    .replace(/\\infty|∞|\binfinito\b|\binf\b/gi, "∞")
    .replace(/\\cup|∪/g, "∪")
    .replace(/\\(?:emptyset|varnothing)|∅|\{\s*\}/g, "∅")
    .replace(/\\mathbb\s*\{\s*R\s*\}|ℝ/g, "ℝ")
    .replace(/\\leq?(?![a-zA-Z])|≤|=<|<=/g, "≤")
    .replace(/\\geq?(?![a-zA-Z])|≥|=>|>=/g, "≥")
    .replace(/\\lt(?![a-zA-Z])/g, "<")
    .replace(/\\gt(?![a-zA-Z])/g, ">")
    .replace(/\\in(?![a-zA-Z])|∈/g, "∈")
    .replace(/\\dfrac|\\tfrac/g, "\\frac")
    .replace(/\\[,;:! ]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Un extremo: entero, decimal, fracción (a/b, \frac{a}{b}) o ±∞. */
function numero(texto: string): number | null {
  let t = texto.replace(/\s+/g, "");
  let signo = 1;
  while (t.startsWith("+") || t.startsWith("-")) {
    if (t[0] === "-") signo = -signo;
    t = t.slice(1);
  }
  t = t.replace(/^\((.*)\)$/, "$1");
  if (t.startsWith("-")) {
    signo = -signo;
    t = t.slice(1);
  }
  if (t === "∞") return signo * Infinity;
  let m = t.match(/^\\frac\{(\d+(?:\.\d+)?)\}\{(\d+(?:\.\d+)?)\}$/);
  if (m) return Number(m[2]) === 0 ? null : (signo * Number(m[1])) / Number(m[2]);
  m = t.match(/^(\d+(?:\.\d+)?)\/(\d+(?:\.\d+)?)$/);
  if (m) return Number(m[2]) === 0 ? null : (signo * Number(m[1])) / Number(m[2]);
  m = t.match(/^\d+(?:\.\d+)?$/);
  return m ? signo * Number(t) : null;
}

const ABRE = "⟨([<]";
const CIERRA = "⟩)][>";

/** «⟨-2; 7]», «]-2; 7]», «(-2, 7]»… — un solo intervalo literal. */
function intervaloLiteral(texto: string): Tramo | null {
  const t = texto.trim();
  if (t.length < 5) return null;
  const abre = t[0];
  const cierra = t[t.length - 1];
  if (!ABRE.includes(abre) || !CIERRA.includes(cierra)) return null;
  const interior = t.slice(1, -1);
  const partes = interior.includes(";") ? interior.split(";") : interior.split(",");
  if (partes.length !== 2) return null;
  const a = numero(partes[0]);
  const b = numero(partes[1]);
  if (a === null || b === null || !(a < b)) return null;
  const aAbierto = abre !== "[";
  const bAbierto = cierra !== "]";
  if ((a === -Infinity && !aAbierto) || (b === Infinity && !bAbierto)) return null;
  if (a === Infinity || b === -Infinity) return null;
  return { a, b, aAbierto, bAbierto };
}

/** «-2 < x ≤ 7», «x ≥ 3», «3 < x»: una desigualdad en UNA letra. */
function desigualdad(texto: string): Tramo | null {
  const partes = texto.split(/(<|>|≤|≥)/).map((p) => p.trim());
  if (partes.length !== 3 && partes.length !== 5) return null;
  const valores = partes.filter((_, i) => i % 2 === 0);
  const ops = partes.filter((_, i) => i % 2 === 1);
  const letras = valores.filter((v) => /^[a-z]$/.test(v));
  if (letras.length !== 1) return null;
  const k = valores.findIndex((v) => /^[a-z]$/.test(v));
  if (valores.length === 3 && k !== 1) return null;
  let tramo: Tramo = { a: -Infinity, b: Infinity, aAbierto: true, bAbierto: true };
  for (let i = 0; i < ops.length; i++) {
    const izq = valores[i];
    const der = valores[i + 1];
    const op = ops[i];
    const estricto = op === "<" || op === ">";
    // Se reescribe como «letra op número» o «número op letra».
    if (i === k) {
      // letra op número
      const n = numero(der);
      if (n === null || !Number.isFinite(n)) return null;
      tramo = op === "<" || op === "≤" ? acotar(tramo, null, n, estricto) : acotar(tramo, n, null, estricto);
    } else if (i + 1 === k) {
      const n = numero(izq);
      if (n === null || !Number.isFinite(n)) return null;
      tramo = op === "<" || op === "≤" ? acotar(tramo, n, null, estricto) : acotar(tramo, null, n, estricto);
    } else {
      return null;
    }
    if (!tramo) return null;
  }
  if (valores.length === 3 && (ops[0] === "<" || ops[0] === "≤") !== (ops[1] === "<" || ops[1] === "≤")) return null;
  return tramo.a < tramo.b ? tramo : null;
}

function acotar(t: Tramo, desde: number | null, hasta: number | null, estricto: boolean): Tramo {
  const r = { ...t };
  if (desde !== null) {
    r.a = desde;
    r.aAbierto = estricto;
  }
  if (hasta !== null) {
    r.b = hasta;
    r.bAbierto = estricto;
  }
  return r;
}

/** Une y ordena: dos tramos que se tocan con un extremo incluido son uno. */
function normalizarConjunto(tramos: Tramo[]): Conjunto {
  const orden = [...tramos].sort((x, y) => x.a - y.a || Number(x.aAbierto) - Number(y.aAbierto));
  const salida: Tramo[] = [];
  for (const t of orden) {
    const u = salida[salida.length - 1];
    if (u && (t.a < u.b - EPS || (Math.abs(t.a - u.b) <= EPS && !(t.aAbierto && u.bAbierto)))) {
      if (t.b > u.b + EPS || (Math.abs(t.b - u.b) <= EPS && !t.bAbierto)) {
        u.bAbierto = Math.abs(t.b - u.b) <= EPS ? u.bAbierto && t.bAbierto : t.bAbierto;
        u.b = Math.max(u.b, t.b);
      }
    } else {
      salida.push({ ...t });
    }
  }
  return salida;
}

/** ¿El texto lleva una marca inequívoca de intervalo (y no es un par «(2; 3)»)? */
export function pareceIntervalo(texto: string): boolean {
  const t = preparar(texto);
  if (/[⟨⟩∪∞ℝ∅]/.test(t)) return true;
  if (/^\][^\]]*$|\[\s*$/.test(t) || /^\]|\[$/.test(t.replace(/\s/g, ""))) return true;
  if (/^\[.*;.*[\]⟩)]$/.test(t.replace(/\s/g, "")) || /^[⟨(].*;.*\]$/.test(t.replace(/\s/g, ""))) return true;
  return /(<|>|≤|≥)/.test(t) && !/=/.test(t.replace(/[≤≥]/g, ""));
}

/** Lee la respuesta como conjunto; `null` si no es un intervalo, unión o desigualdad. */
export function leerConjunto(texto: string): Conjunto | null {
  let t = preparar(texto);
  if (!t) return null;
  // «x ∈ ⟨…]», «A ∪ B = ⟨…]»: se queda con lo de la derecha.
  if (t.includes("=")) t = t.slice(t.lastIndexOf("=") + 1).trim();
  if (t.includes("∈")) t = t.slice(t.indexOf("∈") + 1).trim();
  if (t === "∅") return [];
  if (t === "ℝ") return [{ a: -Infinity, b: Infinity, aAbierto: true, bAbierto: true }];
  const piezas = t.split(/∪|\s[Uu]\s/).map((p) => p.trim());
  const tramos: Tramo[] = [];
  for (const p of piezas) {
    const tramo = intervaloLiteral(p) ?? (piezas.length === 1 ? desigualdad(p) : null);
    if (!tramo) return null;
    tramos.push(tramo);
  }
  return normalizarConjunto(tramos);
}

function igualNumero(x: number, y: number): boolean {
  if (!Number.isFinite(x) || !Number.isFinite(y)) return x === y;
  return Math.abs(x - y) <= EPS * Math.max(1, Math.abs(x), Math.abs(y));
}

export function conjuntosIguales(x: Conjunto, y: Conjunto): boolean {
  if (x.length !== y.length) return false;
  return x.every((t, i) => {
    const u = y[i];
    return (
      igualNumero(t.a, u.a) &&
      igualNumero(t.b, u.b) &&
      (t.a === -Infinity || t.aAbierto === u.aAbierto) &&
      (t.b === Infinity || t.bAbierto === u.bAbierto)
    );
  });
}

/**
 * `true`/`false` si la referencia es un intervalo (o desigualdad) y la respuesta
 * se deja leer como conjunto; `null` si no aplica (lo decide otro corrector).
 */
export function compararConjuntos(dada: string, esperada: string): boolean | null {
  if (!pareceIntervalo(esperada)) return null;
  const referencia = leerConjunto(esperada);
  if (!referencia) return null;
  const respuesta = leerConjunto(dada);
  if (!respuesta) return null;
  return conjuntosIguales(respuesta, referencia);
}
