import { createHmac, randomBytes } from "node:crypto";

import { MIN_TOKEN_REMOTO } from "@/lib/ingesta/configuracion";

/**
 * «Subir libro (PDF)» (T23): el navegador del administrador envía el PDF
 * DIRECTAMENTE al servicio de ingesta (Render), porque un libro de 12 MB no
 * cabe en una función de Vercel (4,5 MB por petición).
 *
 * El navegador nunca ve `INGESTA_VALIDADOR_TOKEN`: recibe un TICKET firmado
 * con él (HMAC-SHA256) que caduca a los 15 minutos. El servicio comprueba la
 * firma con el mismo token (`ingesta/extraccion/libro.py`, mismo formato) y
 * sólo acepta llamadas de los orígenes de `INGESTA_ORIGENES_PERMITIDOS`.
 *
 * Requiere el modo remoto del validador (INGESTA_VALIDADOR_URL y _TOKEN): sin
 * servicio no hay dónde leer el PDF.
 */

export const VIDA_TICKET_S = 15 * 60;

export interface SesionLibro {
  /** URL base del servicio, sin barra final (p. ej. https://serv.onrender.com). */
  servicio: string;
  ticket: string;
  /** Instante de caducidad (ISO). */
  expiraEn: string;
}

export type LecturaLibro =
  | { ok: true; servicio: string; token: string }
  | { ok: false; motivo: string };

const HOSTS_LOCALES = new Set(["localhost", "127.0.0.1", "[::1]"]);

export function configuracionLibro(entorno: Readonly<Record<string, string | undefined>>): LecturaLibro {
  const crudo = entorno.INGESTA_VALIDADOR_URL?.trim();
  if (!crudo) return { ok: false, motivo: "Falta el servicio de ingesta (INGESTA_VALIDADOR_URL)." };
  let url: URL;
  try {
    url = new URL(crudo);
  } catch {
    return { ok: false, motivo: "INGESTA_VALIDADOR_URL no es una URL válida." };
  }
  if (url.protocol !== "https:" && !(url.protocol === "http:" && HOSTS_LOCALES.has(url.hostname))) {
    return { ok: false, motivo: "INGESTA_VALIDADOR_URL debe usar https." };
  }
  if (url.username || url.password || url.search || url.hash) {
    return { ok: false, motivo: "INGESTA_VALIDADOR_URL no admite credenciales, consulta ni fragmento." };
  }
  const token = entorno.INGESTA_VALIDADOR_TOKEN?.trim() ?? "";
  if (token.length < MIN_TOKEN_REMOTO || /[^\x21-\x7e]/.test(token)) {
    return { ok: false, motivo: "Falta INGESTA_VALIDADOR_TOKEN (al menos 32 caracteres)." };
  }
  return { ok: true, servicio: `${url.origin}${url.pathname.replace(/\/+$/, "")}`, token };
}

export function firmaTicket(token: string, expira: number, nonce: string): string {
  return createHmac("sha256", token).update(`libro|v1|${expira}|${nonce}`).digest("hex");
}

export function emitirTicket(token: string, ahoraMs: number = Date.now()): { ticket: string; expira: number } {
  const expira = Math.floor(ahoraMs / 1000) + VIDA_TICKET_S;
  const nonce = randomBytes(8).toString("hex");
  return { ticket: `v1.${expira}.${nonce}.${firmaTicket(token, expira, nonce)}`, expira };
}
