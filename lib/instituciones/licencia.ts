/**
 * LICENCIA DEL COLEGIO: `fecha_expiracion` (IC §D «Control de Licencias»;
 * T11 la guardaba sin aplicarla). Política aplicada desde T22 (17-12-2026),
 * elegida para no perder nunca datos y ser reversible al instante:
 *
 *  - La fecha es un DÍA, en hora de Perú (America/Lima). La licencia vale
 *    hasta ese día INCLUSIVE.
 *  - `por_vencer` (los 30 días previos): aviso a director, gestor y docentes.
 *  - `vencida` (desde el día siguiente): aviso en rojo y NO se admiten
 *    matrículas ni alumnos nuevos (las cinco vías, como el tope de plazas).
 *    Todos siguen entrando y trabajando.
 *  - `bloqueada` (pasados 15 días de gracia): además, los usuarios del colegio
 *    (alumnos, docentes, director y gestor) ya no pueden iniciar sesión. El
 *    administrador de la plataforma sí, y puede ampliar la fecha cuando quiera:
 *    en cuanto la amplía, todo vuelve a funcionar. No se borra nada.
 *
 * Sin fecha (NULL) = sin vencimiento, como hasta ahora.
 */

export const DIAS_AVISO = 30;
export const DIAS_GRACIA = 15;
const ZONA = "America/Lima";

export type EstadoLicencia = "sin_fecha" | "vigente" | "por_vencer" | "vencida" | "bloqueada";

export interface Licencia {
  estado: EstadoLicencia;
  /** Último día válido, `AAAA-MM-DD`, o null. */
  vence: string | null;
  /** Días hasta el vencimiento (negativo si ya pasó). */
  dias: number | null;
}

/** «Hoy» en Perú como `AAAA-MM-DD`. */
export function hoyEnPeru(ahora: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: ZONA, year: "numeric", month: "2-digit", day: "2-digit" }).format(ahora);
}

/** `fecha_expiracion` (DATE, llega como medianoche UTC) → `AAAA-MM-DD`. */
export function diaDeFecha(fecha: Date | string | null | undefined): string | null {
  if (!fecha) return null;
  const d = typeof fecha === "string" ? new Date(fecha) : fecha;
  return Number.isNaN(d.getTime()) ? null : d.toISOString().slice(0, 10);
}

const diasEntre = (desde: string, hasta: string) => Math.round((Date.parse(`${hasta}T00:00:00Z`) - Date.parse(`${desde}T00:00:00Z`)) / 86_400_000);

export function estadoLicencia(fechaExpiracion: Date | string | null | undefined, ahora: Date = new Date()): Licencia {
  const vence = diaDeFecha(fechaExpiracion);
  if (!vence) return { estado: "sin_fecha", vence: null, dias: null };
  const dias = diasEntre(hoyEnPeru(ahora), vence);
  const estado: EstadoLicencia = dias >= DIAS_AVISO + 1 ? "vigente" : dias >= 0 ? "por_vencer" : -dias <= DIAS_GRACIA ? "vencida" : "bloqueada";
  return { estado, vence, dias };
}

/** ¿Se admiten matrículas y alumnos nuevos? */
export const admiteMatriculas = (l: Licencia) => l.estado !== "vencida" && l.estado !== "bloqueada";

/** `AAAA-MM-DD` → «31/12/2026». */
export function fechaLegible(dia: string): string {
  const [a, m, d] = dia.split("-");
  return `${d}/${m}/${a}`;
}

/** El aviso para el personal del colegio, o null si no hace falta. */
export function avisoLicencia(l: Licencia, colegio: string): { tono: "aviso" | "grave"; texto: string } | null {
  if (!l.vence || l.dias === null) return null;
  const dia = fechaLegible(l.vence);
  switch (l.estado) {
    case "por_vencer":
      return { tono: "aviso", texto: `La licencia de ${colegio} vence el ${dia} (${l.dias === 0 ? "hoy" : `en ${l.dias} día${l.dias === 1 ? "" : "s"}`}). Para renovarla, contacta con la administración de MentorIA Math.` };
    case "vencida": {
      const quedan = DIAS_GRACIA + l.dias;
      return { tono: "grave", texto: `La licencia de ${colegio} venció el ${dia}: ya no se admiten alumnos ni matrículas nuevas. Si no se renueva, en ${quedan} día${quedan === 1 ? "" : "s"} los usuarios del colegio no podrán entrar.` };
    }
    case "bloqueada":
      return { tono: "grave", texto: `La licencia de ${colegio} venció el ${dia}. Los usuarios del colegio no pueden entrar hasta que se renueve.` };
    default:
      return null;
  }
}

export const MENSAJE_LOGIN_BLOQUEADO =
  "La licencia de tu colegio venció. Pide a la dirección de tu colegio que la renueve con la administración de MentorIA Math.";
