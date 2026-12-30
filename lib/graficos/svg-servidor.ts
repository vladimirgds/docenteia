/**
 * T16 — Gráfico vectorial (`grafico_svg`) LISTO PARA MOSTRAR. Sólo servidor
 * (`comprobarSvg` usa `node:crypto`).
 *
 * Aprobado por el cliente el 14-12-2026: el SVG se guarda como texto y se
 * muestra saneado, sin ejecutar nada. Por eso:
 *
 *   1. Se VUELVE a pasar por `comprobarSvg` (lista blanca estricta, < 5 KB) cada
 *      vez que sale hacia un navegador. El importador ya lo comprobó, pero la
 *      columna podría haberse escrito por otra vía: lo que no pasa, no se
 *      muestra (se devuelve `null`, nunca un SVG «arreglado»).
 *   2. Viaja como URL `data:image/svg+xml;base64,…` para un `<img>`. Dentro de
 *      un `<img>` los navegadores no ejecutan scripts, no cargan recursos
 *      externos y no dejan que el SVG toque la página: es una segunda barrera,
 *      independiente de la lista blanca.
 *   3. El texto alternativo sale del `<title>` del propio SVG (el generador de
 *      T16 siempre lo pone).
 */

import { comprobarSvg } from "../ingesta/svg.ts";

export interface GraficoMostrable {
  /** `data:image/svg+xml;base64,…` para `<img src>`. */
  src: string;
  /** Texto alternativo (del `<title>` del SVG, o uno genérico). */
  alt: string;
}

const ALT_POR_DEFECTO = "Gráfico del enunciado";
const MAX_ALT = 200;

const ENTIDADES: Record<string, string> = { lt: "<", gt: ">", amp: "&", quot: '"', apos: "'" };

function decodificar(texto: string): string {
  return texto.replace(/&(#x[0-9a-fA-F]+|#[0-9]+|lt|gt|amp|quot|apos);/g, (_, e: string) => {
    if (e[0] !== "#") return ENTIDADES[e];
    const n = e[1] === "x" || e[1] === "X" ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
    return Number.isFinite(n) && n > 0 && n <= 0x10ffff ? String.fromCodePoint(n) : "";
  });
}

/** El primer `<title>` del SVG, como texto plano; el genérico si no hay. */
export function textoAlternativoSvg(svg: string): string {
  const m = svg.match(/<title(?:\s[^>]*)?>([^<]*)<\/title\s*>/);
  const texto = m ? decodificar(m[1]).replace(/\s+/g, " ").trim() : "";
  if (!texto) return ALT_POR_DEFECTO;
  return texto.length > MAX_ALT ? `${texto.slice(0, MAX_ALT - 1)}…` : texto;
}

/** El gráfico listo para un `<img>`, o `null` si no hay o no pasa la lista blanca. */
export function graficoParaMostrar(svg: string | null | undefined): GraficoMostrable | null {
  if (!svg) return null;
  if (!comprobarSvg(svg).ok) return null;
  return {
    src: `data:image/svg+xml;base64,${Buffer.from(svg, "utf8").toString("base64")}`,
    alt: textoAlternativoSvg(svg),
  };
}
