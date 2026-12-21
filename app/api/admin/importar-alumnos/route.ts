import { z } from "zod";

import { prisma } from "@/lib/prisma";
import { exigirSuperadmin } from "@/lib/admin/api";
import { fallo, leerCuerpo, noEncontrado } from "@/lib/docente/api";
import { importarGestorSchema } from "@/lib/gestor/esquemas";
import { importarAlumnos } from "@/lib/gestor/importar-alumnos";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
// Cifrar contraseñas es lento a propósito (bcrypt): 200 filas necesitan su tiempo.
export const maxDuration = 60;

const importarAdminSchema = z
  .object({ institucionId: z.string().trim().min(1, "Elige un colegio.").max(64) })
  .and(importarGestorSchema);

/**
 * POST /api/admin/importar-alumnos — carga masiva de alumnos (Excel o CSV)
 * hecha por el administrador de la plataforma sobre un colegio (pedido del
 * cliente, 21-12-2026: «¿dónde está la carga masiva?»; hasta ahora sólo la
 * tenía el gestor del colegio).
 *
 * Mismas reglas que la del gestor (`lib/gestor/importar-alumnos.ts`): grado
 * y aula, tope `max_alumnos` del colegio (si el lote no cabe, no se importa
 * nadie), credenciales generadas que se devuelven una vez y auditoría. Las
 * matrículas quedan con origen ADMIN.
 */
export async function POST(req: Request) {
  const permiso = await exigirSuperadmin();
  if (!permiso.ok) return permiso.respuesta;
  const cuerpo = await leerCuerpo(req, importarAdminSchema);
  if (!cuerpo.ok) return cuerpo.respuesta;
  const { institucionId, ...datos } = cuerpo.datos;

  try {
    const colegio = await prisma.institucion.findUnique({ where: { id: institucionId }, select: { id: true } });
    if (!colegio) return noEncontrado("Ese colegio");
  } catch (e) {
    return fallo(e, "admin/importar-alumnos");
  }
  return importarAlumnos({ institucionId, usuarioId: permiso.quien.usuarioId, origen: "ADMIN", datos });
}
