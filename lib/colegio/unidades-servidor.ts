import { prisma } from "../prisma.ts";
import { superponerGuiones } from "../docente/copia-escritura.ts";

export interface UnidadVista {
  id: string;
  titulo: string;
  /** ¿Del catálogo de la plataforma o propio del colegio? */
  propio: boolean;
  activo: boolean;
  subtemas: { id: string; titulo: string; activo: boolean }[];
}

/**
 * Las unidades que el director puede activar o desactivar: los temas
 * PUBLICADOS del catálogo de la plataforma y los propios de su colegio,
 * raíz con sus subtemas (bloque D, T22).
 */
export async function unidadesDelColegio(institucionId: string): Promise<UnidadVista[]> {
  const [crudos, filas] = await Promise.all([
    prisma.nodoConocimiento.findMany({
      where: { estado: "PUBLICADO", origenMaestroId: null, OR: [{ institucionId: null }, { institucionId }] },
      orderBy: [{ orden: "asc" }, { titulo: "asc" }],
      select: { id: true, titulo: true, padreId: true, institucionId: true },
    }),
    prisma.institucionTema.findMany({ where: { institucionId }, select: { nodoId: true, activo: true } }),
  ]);
  // Bloque E (T22): con el título que el colegio adaptó, si lo hizo.
  const temas = await superponerGuiones(crudos, [institucionId]);
  const estado = new Map(filas.map((f) => [f.nodoId, f.activo]));
  const activo = (id: string) => estado.get(id) ?? true;
  const ids = new Set(temas.map((t) => t.id));
  return temas
    .filter((t) => !t.padreId || !ids.has(t.padreId))
    .map((t) => ({
      id: t.id,
      titulo: t.titulo,
      propio: t.institucionId !== null,
      activo: activo(t.id),
      subtemas: temas.filter((h) => h.padreId === t.id).map((h) => ({ id: h.id, titulo: h.titulo, activo: activo(h.id) })),
    }));
}
