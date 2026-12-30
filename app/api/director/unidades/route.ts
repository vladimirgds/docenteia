import { NextResponse } from "next/server";
import { z } from "zod";

import { prisma } from "@/lib/prisma";
import { fallo, leerCuerpo, noEncontrado } from "@/lib/docente/api";
import { exigirDirector } from "@/lib/director/api";
import { unidadesDelColegio } from "@/lib/colegio/unidades-servidor";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * Unidades del colegio (bloque D, T22; IC §C): el DIRECTOR —o el
 * administrador con ese colegio elegido— activa o desactiva temas para SUS
 * alumnos. Sin fila = activo; desactivar no borra nada.
 */
export async function GET() {
  const permiso = await exigirDirector();
  if (!permiso.ok) return permiso.respuesta;
  try {
    return NextResponse.json({ unidades: await unidadesDelColegio(permiso.quien.institucionId) });
  } catch (e) {
    return fallo(e, "director/unidades:listar");
  }
}

const cambioSchema = z.object({ nodoId: z.string().trim().min(1), activo: z.boolean() });

export async function PUT(req: Request) {
  const permiso = await exigirDirector();
  if (!permiso.ok) return permiso.respuesta;
  const cuerpo = await leerCuerpo(req, cambioSchema);
  if (!cuerpo.ok) return cuerpo.respuesta;
  const { nodoId, activo } = cuerpo.datos;
  const { institucionId, usuarioId } = permiso.quien;

  try {
    // Sólo temas que este colegio puede ver: del catálogo o propios. El tema
    // de OTRO colegio no existe para él, así que se responde 404, no 403.
    const tema = await prisma.nodoConocimiento.findFirst({
      where: { id: nodoId, OR: [{ institucionId: null }, { institucionId }] },
      select: { id: true, titulo: true },
    });
    if (!tema) return noEncontrado("Ese tema");
    const anterior = await prisma.institucionTema.findUnique({ where: { institucionId_nodoId: { institucionId, nodoId } }, select: { activo: true } });
    await prisma.$transaction([
      prisma.institucionTema.upsert({
        where: { institucionId_nodoId: { institucionId, nodoId } },
        create: { institucionId, nodoId, activo, actualizadoPorId: usuarioId },
        update: { activo, actualizadoPorId: usuarioId },
      }),
      prisma.logAuditoria.create({
        data: {
          usuarioId,
          accion: activo ? "UNIDAD_ACTIVADA" : "UNIDAD_DESACTIVADA",
          entidad: "NodoConocimiento",
          entidadId: nodoId,
          datosPrevios: { institucionId, activo: anterior?.activo ?? true },
          datosNuevos: { institucionId, activo },
        },
      }),
    ]);
    return NextResponse.json({ nodoId, activo, titulo: tema.titulo });
  } catch (e) {
    return fallo(e, "director/unidades:cambiar");
  }
}
