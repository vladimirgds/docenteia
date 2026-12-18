import { NextResponse } from "next/server";
import { z } from "zod";

import { prisma } from "@/lib/prisma";
import { exigirDocente, fallo, leerCuerpo, noEncontrado } from "@/lib/docente/api";
import { restaurarOriginal } from "@/lib/docente/copia-escritura";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * POST /api/docente/restaurar-original — «Restaurar versión original»
 * (Copy-on-Write, bloque E, T22; IC §C).
 *
 * Archiva la versión del colegio de un ejercicio, un ejemplo (procedimiento)
 * o el guion de un tema; el colegio vuelve a ver el original del catálogo al
 * instante. No se borra: el historial de los alumnos puede apuntar a ella.
 * `id` puede ser el de la versión del colegio o el del original.
 */
const cuerpoSchema = z.object({
  tipo: z.enum(["ejercicio", "procedimiento", "tema"]),
  id: z.string().trim().min(1).max(60),
});

export async function POST(req: Request) {
  const permiso = await exigirDocente({ escritura: true });
  if (!permiso.ok) return permiso.respuesta;
  const cuerpo = await leerCuerpo(req, cuerpoSchema);
  if (!cuerpo.ok) return cuerpo.respuesta;
  const { tipo, id } = cuerpo.datos;
  const institucionId = permiso.quien.institucionId;
  if (!institucionId) return noEncontrado("La versión de tu colegio");

  try {
    const tabla = tipo === "tema" ? "nodoConocimiento" : tipo;
    const r = await restaurarOriginal(tabla, id, institucionId);
    if (!r) return noEncontrado("La versión de tu colegio");
    await prisma.logAuditoria.create({
      data: {
        usuarioId: permiso.quien.usuarioId,
        accion: "VERSION_ORIGINAL_RESTAURADA",
        entidad: tipo === "tema" ? "NodoConocimiento" : tipo === "ejercicio" ? "Ejercicio" : "Procedimiento",
        entidadId: r.maestraId,
        datosNuevos: { institucionId, clonArchivado: r.clonId },
      },
    });
    return NextResponse.json({ restaurado: true, originalId: r.maestraId });
  } catch (e) {
    return fallo(e, "docente/restaurar-original");
  }
}
