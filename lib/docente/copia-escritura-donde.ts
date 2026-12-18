/**
 * Copy-on-Write (bloque E, T22): las condiciones de lectura, sin Prisma ni
 * Next.js, para que las usen los ayudantes puros (`bancos.ts`,
 * `procedimientos-servidor.ts`) y las pruebas. La explicación completa está en
 * `copia-escritura.ts`.
 */

/** Campos del guion de un tema que un colegio puede adaptar. */
export const CAMPOS_GUION = ["titulo", "descripcion", "objetivos", "etiquetas"] as const;

const VIVO = { not: "ARCHIVADO" } as const;

/** Clones de tema: nunca aparecen como temas en ninguna lista. */
export const SIN_CLONES_DE_TEMA = { origenMaestroId: null } as const;

/** ¿Este cambio lo hace un docente sobre el catálogo BASE (y por tanto clona)? */
export function clonaPara(quien: { rol: string; institucionId: string | null }, fila: { institucionId: string | null; ambito?: string | null }): string | null {
  if (quien.rol === "SUPERADMIN" || !quien.institucionId) return null;
  if (fila.institucionId !== null) return null;
  if (fila.ambito !== undefined && fila.ambito !== null && fila.ambito !== "MAESTRO") return null;
  return quien.institucionId;
}

// ── Lectura ───────────────────────────────────────────────────────────────

/** Las maestras que ESTE colegio sustituyó con un clon vivo quedan fuera. */
export function sinMaestrasClonadasPor(institucionId: string | null): { NOT?: object } {
  if (!institucionId) return {};
  return { NOT: { clones: { some: { institucionId, estado: VIVO } } } };
}

/** Lo mismo para un alumno: los colegios de sus aulas. */
export function sinMaestrasClonadasParaAlumno(estudianteId: string): { NOT: object } {
  return {
    NOT: { clones: { some: { estado: VIVO, institucion: { aulas: { some: { matriculas: { some: { estudianteId } } } } } } } },
  };
}

/** Un clon restaurado (archivado) no se lista: el colegio ve la maestra. */
export const SIN_CLONES_RESTAURADOS = { NOT: { origenMaestroId: { not: null }, estado: "ARCHIVADO" } } as const;

/** ¿La maestra cambió después de clonarse? (aviso E-1) */
export function maestraActualizada(clon: { creadoEn: Date }, maestra: { actualizadoEn: Date } | null | undefined): boolean {
  return Boolean(maestra && maestra.actualizadoEn.getTime() > clon.creadoEn.getTime() + 1000);
}

