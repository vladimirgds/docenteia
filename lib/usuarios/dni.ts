import { z } from "zod";

/**
 * DNI como identificador de acceso (bloque B, IC §D: «ingreso con DNI /
 * Correo y Contraseña»). Sólo DNI peruano de 8 dígitos (decisión B-1 de
 * `ingesta/PROPUESTA_ESQUEMA_T16.md`); la base lo exige con el CHECK
 * `usuarios_dni_formato` y lo hace único en toda la plataforma.
 */
export const FORMATO_DNI = /^[0-9]{8}$/;

/** ¿Lo escrito en «DNI o correo» es un DNI? */
export function esDni(texto: string): boolean {
  return FORMATO_DNI.test(texto.trim());
}

/** DNI opcional en formularios: vacío = sin DNI. */
export const dniOpcional = z
  .string()
  .trim()
  .transform((v) => (v === "" ? null : v))
  .refine((v) => v === null || FORMATO_DNI.test(v), "El DNI debe tener exactamente 8 dígitos.")
  .nullable()
  .optional();

export const MENSAJE_DNI_REPETIDO = "Ese DNI ya pertenece a otra cuenta.";

/** ¿El P2002 de Prisma es por el DNI (y no por el correo)? */
export function choqueEsDeDni(e: unknown): boolean {
  const destino = (e as { meta?: { target?: unknown } })?.meta?.target;
  const texto = Array.isArray(destino) ? destino.join(",") : String(destino ?? "");
  return texto.includes("dni");
}
