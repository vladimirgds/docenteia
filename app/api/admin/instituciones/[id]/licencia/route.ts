import { NextResponse } from "next/server";
import { z } from "zod";

import { prisma } from "@/lib/prisma";
import { exigirSuperadmin } from "@/lib/admin/api";
import { fallo, leerCuerpo, noEncontrado } from "@/lib/docente/api";
import { diaDeFecha, estadoLicencia } from "@/lib/instituciones/licencia";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * PUT /api/admin/instituciones/[id]/licencia — fija o quita la fecha de
 * vencimiento de la licencia del colegio (`fecha_expiracion`, T22). Sólo el
 * administrador de la plataforma. `null` = sin vencimiento. Ampliar la fecha
 * reactiva al momento las matrículas y el acceso. Queda en la auditoría.
 */
const cuerpoSchema = z.object({
  fechaExpiracion: z
    .string()
    .regex(/^\d{4}-\d{2}-\d{2}$/, "La fecha debe tener el formato AAAA-MM-DD.")
    .refine((v) => !Number.isNaN(Date.parse(`${v}T00:00:00Z`)) && new Date(`${v}T00:00:00Z`).toISOString().startsWith(v), "Esa fecha no existe.")
    .nullable(),
});

export async function PUT(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const permiso = await exigirSuperadmin();
  if (!permiso.ok) return permiso.respuesta;
  const { id } = await params;
  const cuerpo = await leerCuerpo(req, cuerpoSchema);
  if (!cuerpo.ok) return cuerpo.respuesta;
  const nueva = cuerpo.datos.fechaExpiracion;

  try {
    const actual = await prisma.institucion.findUnique({ where: { id }, select: { fechaExpiracion: true } });
    if (!actual) return noEncontrado("El colegio");
    const antes = diaDeFecha(actual.fechaExpiracion);
    if (antes !== nueva) {
      await prisma.$transaction([
        prisma.institucion.update({ where: { id }, data: { fechaExpiracion: nueva ? new Date(`${nueva}T00:00:00Z`) : null } }),
        prisma.logAuditoria.create({
          data: {
            usuarioId: permiso.quien.usuarioId,
            accion: "LICENCIA_MODIFICADA",
            entidad: "Institucion",
            entidadId: id,
            datosPrevios: { fechaExpiracion: antes },
            datosNuevos: { fechaExpiracion: nueva },
          },
        }),
      ]);
    }
    return NextResponse.json({ fechaExpiracion: nueva, licencia: estadoLicencia(nueva), cambiado: antes !== nueva });
  } catch (e) {
    return fallo(e, "admin/instituciones:licencia");
  }
}
