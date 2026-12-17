import type { Ejercicio, Prisma, Procedimiento } from "@prisma/client";

import { prisma } from "../prisma.ts";

/**
 * COPY-ON-WRITE POR COLEGIO (bloque E, T22; IC §C).
 *
 * «Si un docente edita un guion, ejemplo o ejercicio, se clona automáticamente
 * vinculándolo a su institucion_id y origen_maestro_id, ocultando el original
 * solo para ese colegio e incluyendo el botón "Restaurar versión original".»
 *
 * Qué se clona (decisión E-2: sólo lo que dice el documento):
 *  - EJERCICIOS y PROCEDIMIENTOS (los «ejemplos paso a paso»): el clon es una
 *    fila completa del catálogo del colegio que SUSTITUYE a la maestra para
 *    ese colegio. Las listas del colegio muestran el clon y ocultan la maestra
 *    (`sinMaestrasClonadasPor…`); los demás colegios siguen viendo la maestra.
 *  - TEMAS (el guion: título, descripción y objetivos): el clon guarda sólo
 *    ese texto. Los ids no cambian —subtemas, ejercicios, progreso y tareas
 *    siguen colgando de la maestra— y el texto del clon se SUPERPONE al leer
 *    para ese colegio (`superponerGuiones`). Los clones de tema nunca se
 *    listan como temas propios (`SIN_CLONES_DE_TEMA`).
 *
 * «Restaurar versión original» = ARCHIVAR el clon, nunca borrarlo: el
 * historial del alumno (progreso, tareas) puede apuntar a él. Al archivarlo, el
 * colegio vuelve a ver la maestra al instante, y una nueva edición crea un clon
 * nuevo. La base garantiza un solo clon vivo por maestra y colegio.
 *
 * Decisión E-1: cuando el catálogo corrige una maestra que un colegio ya
 * clonó, el clon NO se pisa; se avisa «Hay una versión nueva del original»
 * (`maestraActualizada`) y el docente decide si restaurar.
 */

export {
  CAMPOS_GUION,
  SIN_CLONES_DE_TEMA,
  SIN_CLONES_RESTAURADOS,
  clonaPara,
  maestraActualizada,
  sinMaestrasClonadasParaAlumno,
  sinMaestrasClonadasPor,
} from "./copia-escritura-donde.ts";
import { maestraActualizada } from "./copia-escritura-donde.ts";

const VIVO = { not: "ARCHIVADO" } as const;

export interface GuionDelColegio {
  /** Id del clon que guarda el guion del colegio. */
  clonId: string;
  /** El catálogo corrigió el original después de adaptarlo (E-1). */
  originalActualizado: boolean;
}

/**
 * Superpone el guion adaptado por un colegio sobre los temas del catálogo.
 * `colegios` = los del lector (uno para un docente; los de sus aulas para un
 * alumno). Devuelve los temas con el texto del colegio y `guionColegio` cuando
 * lo hay.
 */
export async function superponerGuiones<T extends { id: string; titulo: string; descripcion?: string | null; objetivos?: string[] }>(
  temas: T[],
  colegios: string[],
): Promise<(T & { guionColegio: GuionDelColegio | null })[]> {
  if (temas.length === 0 || colegios.length === 0) return temas.map((t) => ({ ...t, guionColegio: null }));
  const clones = await prisma.nodoConocimiento.findMany({
    where: { origenMaestroId: { in: temas.map((t) => t.id) }, institucionId: { in: colegios }, estado: VIVO },
    orderBy: { creadoEn: "asc" },
    select: { id: true, origenMaestroId: true, titulo: true, descripcion: true, objetivos: true, creadoEn: true, origenMaestro: { select: { actualizadoEn: true } } },
  });
  const porMaestra = new Map(clones.map((c) => [c.origenMaestroId!, c]));
  return temas.map((t) => {
    const c = porMaestra.get(t.id);
    if (!c) return { ...t, guionColegio: null };
    return {
      ...t,
      titulo: c.titulo,
      ...("descripcion" in t ? { descripcion: c.descripcion } : {}),
      ...("objetivos" in t ? { objetivos: c.objetivos } : {}),
      guionColegio: { clonId: c.id, originalActualizado: maestraActualizada(c, c.origenMaestro) },
    };
  });
}

/** Los colegios de las aulas de un alumno. */
export async function colegiosDelAlumno(estudianteId: string): Promise<string[]> {
  const aulas = await prisma.aula.findMany({
    where: { matriculas: { some: { estudianteId } } },
    select: { institucionId: true },
    distinct: ["institucionId"],
  });
  return aulas.map((a) => a.institucionId!).filter(Boolean);
}

// ── Escritura ─────────────────────────────────────────────────────────────
type Tx = Prisma.TransactionClient;

/** metadatos de la copia: sin la marca de la importación (el clon no es importado). */
function metadatosDeCopia(metadatos: unknown, maestraId: string): Prisma.InputJsonValue {
  const base = metadatos && typeof metadatos === "object" && !Array.isArray(metadatos) ? { ...(metadatos as Record<string, unknown>) } : {};
  delete base.ingesta;
  return { ...base, copiaDe: maestraId } as Prisma.InputJsonValue;
}

/** El clon vivo de esta maestra para este colegio, creándolo si no existe. */
export async function clonEjercicio(tx: Tx, maestra: Ejercicio, institucionId: string, autorId: string): Promise<Ejercicio> {
  const vivo = await tx.ejercicio.findFirst({ where: { origenMaestroId: maestra.id, institucionId, estado: VIVO } });
  if (vivo) return vivo;
  const { id, creadoEn, actualizadoEn, paqueteId, origenMaestroId, institucionId: _i, metadatos, autorId: _a, ...resto } = maestra as Ejercicio & Record<string, unknown>;
  void id; void creadoEn; void actualizadoEn; void paqueteId; void origenMaestroId; void _i; void _a;
  return tx.ejercicio.create({
    data: {
      ...(resto as Omit<Prisma.EjercicioUncheckedCreateInput, "id">),
      ...jsonDe(maestra, ["pasos", "parametros", "informeValidacion"]),
      metadatos: metadatosDeCopia(metadatos, maestra.id),
      institucionId,
      origenMaestroId: maestra.id,
      autorId,
    } as Prisma.EjercicioUncheckedCreateInput,
  });
}

export async function clonProcedimiento(tx: Tx, maestra: Procedimiento, institucionId: string, autorId: string): Promise<Procedimiento> {
  const vivo = await tx.procedimiento.findFirst({ where: { origenMaestroId: maestra.id, institucionId, estado: VIVO } });
  if (vivo) return vivo;
  const { id, creadoEn, actualizadoEn, paqueteId, origenMaestroId, institucionId: _i, metadatos, autorId: _a, ...resto } = maestra as Procedimiento & Record<string, unknown>;
  void id; void creadoEn; void actualizadoEn; void paqueteId; void origenMaestroId; void _i; void _a;
  return tx.procedimiento.create({
    data: {
      ...(resto as Omit<Prisma.ProcedimientoUncheckedCreateInput, "id">),
      ...jsonDe(maestra, ["pasos", "preguntas", "informeVerificacion"]),
      metadatos: metadatosDeCopia(metadatos, maestra.id),
      institucionId,
      origenMaestroId: maestra.id,
      autorId,
    } as Prisma.ProcedimientoUncheckedCreateInput,
  });
}

/** Prisma no acepta `null` literal en columnas JSON: se pasan como valor JSON. */
function jsonDe(fila: object, campos: string[]): Record<string, Prisma.InputJsonValue> {
  const r: Record<string, Prisma.InputJsonValue> = {};
  for (const c of campos) {
    const v = (fila as Record<string, unknown>)[c];
    if (v !== undefined && v !== null) r[c] = v as Prisma.InputJsonValue;
  }
  return r;
}

/** Guarda el guion del colegio para un tema del catálogo (crea o actualiza su clon). */
export async function guardarGuion(
  tx: Tx,
  maestra: { id: string; clave: string; titulo: string; descripcion: string | null; objetivos: string[]; etiquetas: string[]; estado: string; padreId: string | null; motor: unknown; etapa: unknown; cursoMin: number | null; orden: number },
  institucionId: string,
  autorId: string,
  cambios: Partial<{ titulo: string; descripcion: string | null; objetivos: string[]; etiquetas: string[] }>,
) {
  const vivo = await tx.nodoConocimiento.findFirst({ where: { origenMaestroId: maestra.id, institucionId, estado: VIVO } });
  if (vivo) {
    return tx.nodoConocimiento.update({ where: { id: vivo.id }, data: cambios });
  }
  const sufijo = `${institucionId.slice(-6)}-${Date.now().toString(36)}`;
  return tx.nodoConocimiento.create({
    data: {
      clave: `${maestra.clave.replace(/:/g, "-")}--colegio-${sufijo}`.slice(0, 180),
      titulo: cambios.titulo ?? maestra.titulo,
      descripcion: cambios.descripcion !== undefined ? cambios.descripcion : maestra.descripcion,
      objetivos: cambios.objetivos ?? maestra.objetivos,
      etiquetas: cambios.etiquetas ?? maestra.etiquetas,
      // El clon de tema sólo guarda texto: hereda el estado para que «vivo»
      // signifique lo mismo, pero nunca se lista ni recibe hijos.
      estado: maestra.estado === "ARCHIVADO" ? "PUBLICADO" : (maestra.estado as "PUBLICADO" | "BORRADOR"),
      institucionId,
      origenMaestroId: maestra.id,
      autorId,
    },
  });
}

/**
 * «Restaurar versión original»: archiva el clon vivo del colegio. Acepta el id
 * del clon o el de la maestra. Devuelve la maestra o null si no había clon.
 */
export async function restaurarOriginal(
  tabla: "ejercicio" | "procedimiento" | "nodoConocimiento",
  id: string,
  institucionId: string,
): Promise<{ maestraId: string; clonId: string } | null> {
  const delegado = prisma[tabla] as unknown as {
    findFirst: (a: object) => Promise<{ id: string; origenMaestroId: string | null } | null>;
    update: (a: object) => Promise<unknown>;
  };
  const clon = await delegado.findFirst({
    where: { institucionId, estado: VIVO, OR: [{ id, origenMaestroId: { not: null } }, { origenMaestroId: id }] },
    select: { id: true, origenMaestroId: true },
  });
  if (!clon?.origenMaestroId) return null;
  // Los ejercicios no tienen `archivadoEn`; procedimientos y temas, sí.
  await delegado.update({ where: { id: clon.id }, data: { estado: "ARCHIVADO", ...(tabla === "ejercicio" ? {} : { archivadoEn: new Date() }) } });
  return { maestraId: clon.origenMaestroId, clonId: clon.id };
}
