import { prisma } from "../prisma.ts";

/**
 * Unidades (temas) activas por colegio (bloque D, T22; IC §C: «el Director
 * activa/desactiva unidades según su sílabo»).
 *
 * Reglas:
 *  - SIN FILA = ACTIVO. Sólo se guarda lo que el director cambió.
 *  - Desactivar un tema oculta también sus subtemas.
 *  - Desactivar no borra nada: ni progreso, ni tareas ya asignadas, ni
 *    historial. Sólo deja de OFRECERSE a los alumnos de ese colegio (la
 *    lección y la lista de explicaciones).
 *  - Un alumno matriculado en aulas de dos colegios deja de ver un tema si
 *    CUALQUIERA de sus colegios lo desactivó: lo que su director decidió no
 *    dictar no se cuela por la otra matrícula.
 */

/** Expande un conjunto de temas a ellos más todos sus descendientes. */
export function conDescendientes(raices: Iterable<string>, arbol: { id: string; padreId: string | null }[]): Set<string> {
  const hijos = new Map<string, string[]>();
  for (const n of arbol) if (n.padreId) hijos.set(n.padreId, [...(hijos.get(n.padreId) ?? []), n.id]);
  const fuera = new Set<string>();
  const pendientes = [...raices];
  while (pendientes.length) {
    const id = pendientes.pop()!;
    if (fuera.has(id)) continue;
    fuera.add(id);
    pendientes.push(...(hijos.get(id) ?? []));
  }
  return fuera;
}

/** Los temas (con sus subtemas) que los colegios de este alumno desactivaron. */
export async function temasDesactivadosParaAlumno(estudianteId: string): Promise<Set<string>> {
  const filas = await prisma.institucionTema.findMany({
    where: { activo: false, institucion: { aulas: { some: { matriculas: { some: { estudianteId } } } } } },
    select: { nodoId: true },
  });
  if (filas.length === 0) return new Set();
  const arbol = await prisma.nodoConocimiento.findMany({ select: { id: true, padreId: true } });
  return conDescendientes(
    filas.map((f) => f.nodoId),
    arbol,
  );
}

/** Los temas que desactivó un colegio (sólo los marcados, sin descendientes). */
export async function temasDesactivadosDelColegio(institucionId: string): Promise<Set<string>> {
  const filas = await prisma.institucionTema.findMany({ where: { institucionId, activo: false }, select: { nodoId: true } });
  return new Set(filas.map((f) => f.nodoId));
}
