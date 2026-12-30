/**
 * Colores de marca del colegio (bloque C, IC §D «Smart Auto-Branding»).
 *
 * Todo es código puro, sin dependencias: se usa igual en el navegador (al
 * sacar la paleta del logo) y en el servidor (al validar lo que se guarda y
 * al escribir las variables CSS). Ningún color llega a una hoja de estilos
 * sin pasar por `normalizarHex`, y la base exige además `#RRGGBB` en
 * mayúsculas (CHECK `instituciones_colores_formato`).
 *
 * Contraste: el color primario se usa como fondo de botones con texto blanco
 * y como color de enlaces sobre blanco, así que debe dar al menos 4,5:1
 * contra blanco (WCAG 2.1 AA, texto normal). Se oscurece en OKLCH, que
 * conserva el tono percibido mejor que HSL.
 */

export const CONTRASTE_MINIMO_AA = 4.5;
const FORMATO = /^#?([0-9a-fA-F]{6})$/;

export interface PaletaMarca {
  colorPrimario: string;
  colorSecundario: string;
  colorSuperficieSuave: string;
}

/** `#rrggbb` o `rrggbb` → `#RRGGBB`; cualquier otra cosa → null. */
export function normalizarHex(valor: unknown): string | null {
  if (typeof valor !== "string") return null;
  const m = FORMATO.exec(valor.trim());
  return m ? `#${m[1].toUpperCase()}` : null;
}

type Rgb = [number, number, number];

export function hexARgb(hex: string): Rgb {
  const h = normalizarHex(hex);
  if (!h) throw new Error(`Color no válido: ${hex}`);
  return [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
}

export function rgbAHex([r, g, b]: Rgb): string {
  const c = (v: number) => Math.round(Math.min(255, Math.max(0, v))).toString(16).padStart(2, "0");
  return `#${c(r)}${c(g)}${c(b)}`.toUpperCase();
}

// ── Contraste WCAG 2.1 ──────────────────────────────────────────────────────
const lineal = (v: number) => {
  const s = v / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
};

export function luminancia(hex: string): number {
  const [r, g, b] = hexARgb(hex).map(lineal);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contraste(a: string, b: string): number {
  const [l1, l2] = [luminancia(a), luminancia(b)].sort((x, y) => y - x);
  return (l1 + 0.05) / (l2 + 0.05);
}

// ── OKLCH (Björn Ottosson) ──────────────────────────────────────────────────
type Oklch = { l: number; c: number; h: number };

function rgbAOklch(rgb: Rgb): Oklch {
  const [r, g, b] = rgb.map(lineal);
  const l_ = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m_ = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s_ = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const L = 0.2104542553 * l_ + 0.793617785 * m_ - 0.0040720468 * s_;
  const A = 1.9779984951 * l_ - 2.428592205 * m_ + 0.4505937099 * s_;
  const B = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.808675766 * s_;
  return { l: L, c: Math.hypot(A, B), h: (Math.atan2(B, A) * 180) / Math.PI };
}

function oklchARgb({ l, c, h }: Oklch): Rgb {
  const A = c * Math.cos((h * Math.PI) / 180);
  const B = c * Math.sin((h * Math.PI) / 180);
  const l_ = (l + 0.3963377774 * A + 0.2158037573 * B) ** 3;
  const m_ = (l - 0.1055613458 * A - 0.0638541728 * B) ** 3;
  const s_ = (l - 0.0894841775 * A - 1.291485548 * B) ** 3;
  const r = 4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_;
  const g = -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_;
  const b = -0.0041960863 * l_ - 0.7034186147 * m_ + 1.707614701 * s_;
  const gamma = (v: number) => {
    const x = Math.min(1, Math.max(0, v));
    return 255 * (x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055);
  };
  return [gamma(r), gamma(g), gamma(b)];
}

/**
 * Oscurece el color (misma tonalidad, menos luminosidad OKLCH) hasta que dé
 * `minimo` contra `fondo`. Si ya lo cumple, lo devuelve igual.
 */
export function ajustarContraste(hex: string, fondo = "#FFFFFF", minimo = CONTRASTE_MINIMO_AA): string {
  let color = normalizarHex(hex)!;
  if (contraste(color, fondo) >= minimo) return color;
  const base = rgbAOklch(hexARgb(color));
  for (let l = base.l; l > 0; l -= 0.01) {
    color = rgbAHex(oklchARgb({ ...base, l }));
    if (contraste(color, fondo) >= minimo) return color;
  }
  return "#000000";
}

/** Fondo muy claro del mismo tono, para tarjetas y barras («tinte»). */
export function superficieSuave(hex: string): string {
  const { h, c } = rgbAOklch(hexARgb(hex));
  return rgbAHex(oklchARgb({ l: 0.97, c: Math.min(c, 0.03), h }));
}

/** `#RRGGBB` → «h s% l%», el formato de las variables de Tailwind del proyecto. */
export function hexAHslTriplete(hex: string): string {
  const [r, g, b] = hexARgb(hex).map((v) => v / 255);
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const l = (max + min) / 2;
  let h = 0;
  let s = 0;
  if (max !== min) {
    const d = max - min;
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    h = max === r ? (g - b) / d + (g < b ? 6 : 0) : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
    h *= 60;
  }
  return `${Math.round(h)} ${Math.round(s * 100)}% ${Math.round(l * 100)}%`;
}

// ── Extracción de la paleta de un logo ──────────────────────────────────────
/**
 * Colores dominantes de una imagen, a partir de sus píxeles RGBA (lo que da
 * `getImageData` de un lienzo). Agrupa en cubos de 4 bits por canal, descarta
 * lo transparente y lo casi blanco (el fondo de casi todos los logos) y
 * ordena por presencia, premiando la saturación: un logo azul sobre gris debe
 * dar azul, no gris.
 */
export function coloresDominantes(pixeles: ArrayLike<number>, maximo = 5): string[] {
  const cubos = new Map<number, { n: number; r: number; g: number; b: number }>();
  for (let i = 0; i + 3 < pixeles.length; i += 4) {
    const [r, g, b, a] = [pixeles[i], pixeles[i + 1], pixeles[i + 2], pixeles[i + 3]];
    if (a < 128) continue;
    if (r > 235 && g > 235 && b > 235) continue;
    const clave = ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4);
    const cubo = cubos.get(clave) ?? { n: 0, r: 0, g: 0, b: 0 };
    cubo.n++;
    cubo.r += r;
    cubo.g += g;
    cubo.b += b;
    cubos.set(clave, cubo);
  }
  const candidatos = [...cubos.values()].map((c) => {
    const rgb: Rgb = [c.r / c.n, c.g / c.n, c.b / c.n];
    const { c: croma } = rgbAOklch(rgb);
    return { hex: rgbAHex(rgb), puntos: c.n * (0.25 + Math.min(croma, 0.25) * 4), rgb };
  });
  candidatos.sort((a, b) => b.puntos - a.puntos);
  // Sin repetir casi el mismo color: distancia mínima en RGB.
  const elegidos: typeof candidatos = [];
  for (const c of candidatos) {
    if (elegidos.every((e) => Math.hypot(e.rgb[0] - c.rgb[0], e.rgb[1] - c.rgb[1], e.rgb[2] - c.rgb[2]) > 60)) elegidos.push(c);
    if (elegidos.length >= maximo) break;
  }
  return elegidos.map((e) => e.hex);
}

/**
 * Dos propuestas de paleta a partir de los colores del logo (IC: «vista
 * previa y 2 variantes»). Ambas cumplen AA:
 *  1. el color principal del logo como primario y el siguiente como secundario;
 *  2. al revés, para logos de dos colores en que el segundo representa mejor
 *     al colegio. Con un solo color, la segunda es una versión más oscura.
 */
export function proponerPaletas(dominantes: string[]): PaletaMarca[] {
  const colores = dominantes.map(normalizarHex).filter((c): c is string => c !== null);
  if (colores.length === 0) return [];
  const a = colores[0];
  const b = colores[1] ?? rgbAHex(oklchARgb({ ...rgbAOklch(hexARgb(a)), l: rgbAOklch(hexARgb(a)).l * 0.7 }));
  const paleta = (p: string, s: string): PaletaMarca => {
    const primario = ajustarContraste(p);
    return { colorPrimario: primario, colorSecundario: ajustarContraste(s), colorSuperficieSuave: superficieSuave(primario) };
  };
  const variantes = [paleta(a, b), paleta(b, a)];
  return variantes[0].colorPrimario === variantes[1].colorPrimario ? [variantes[0]] : variantes;
}

/**
 * Por qué una paleta no se puede guardar, o null si se puede. El servidor lo
 * vuelve a comprobar: no se confía en lo que diga el navegador.
 */
export function problemaDePaleta(p: Partial<Record<keyof PaletaMarca, unknown>>): string | null {
  const primario = normalizarHex(p.colorPrimario);
  const secundario = normalizarHex(p.colorSecundario);
  const suave = normalizarHex(p.colorSuperficieSuave);
  if (!primario || !secundario || !suave) return "Los tres colores deben tener el formato #RRGGBB.";
  if (contraste(primario, "#FFFFFF") < CONTRASTE_MINIMO_AA) {
    return `El color principal no se lee bien con texto blanco (contraste ${contraste(primario, "#FFFFFF").toFixed(1)}:1; mínimo ${CONTRASTE_MINIMO_AA}:1). Usa uno más oscuro.`;
  }
  if (contraste(secundario, "#FFFFFF") < CONTRASTE_MINIMO_AA) {
    return `El color secundario no se lee bien sobre blanco (contraste ${contraste(secundario, "#FFFFFF").toFixed(1)}:1; mínimo ${CONTRASTE_MINIMO_AA}:1). Usa uno más oscuro.`;
  }
  if (contraste(primario, suave) < CONTRASTE_MINIMO_AA) {
    return "El color de fondo suave es demasiado oscuro para leer el color principal encima.";
  }
  return null;
}

/**
 * Las variables CSS que aplica la paleta, para un `<style>` del servidor.
 * Sólo se llama con colores ya validados; aun así se normalizan aquí, para
 * que nunca pueda llegar texto arbitrario a la hoja de estilos.
 */
export function cssDeMarca(p: Partial<Record<keyof PaletaMarca, string | null>>): string | null {
  const primario = normalizarHex(p.colorPrimario);
  if (!primario) return null;
  const secundario = normalizarHex(p.colorSecundario) ?? primario;
  const suave = normalizarHex(p.colorSuperficieSuave) ?? superficieSuave(primario);
  const hsl = hexAHslTriplete(primario);
  return (
    `:root{--brand-primary:${primario};--brand-secondary:${secundario};--brand-tint:${suave};}` +
    // Sólo en modo claro: la paleta se ajustó para fondo blanco.
    `html:not(.dark){--primary:${hsl};--ring:${hsl};--primary-foreground:0 0% 100%;}`
  );
}
