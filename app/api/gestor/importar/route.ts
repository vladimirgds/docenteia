import { leerCuerpo } from "@/lib/docente/api";
import { exigirGestor } from "@/lib/gestor/api";
import { importarGestorSchema } from "@/lib/gestor/esquemas";
import { importarAlumnos } from "@/lib/gestor/importar-alumnos";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
// Cifrar contraseñas es lento a propósito (bcrypt): 200 filas necesitan su tiempo.
export const maxDuration = 60;

/**
 * POST /api/gestor/importar — el gestor importa alumnos a SU colegio desde un
 * CSV o un Excel. Las reglas (aulas, tope `max_alumnos`, DNI, todo o nada,
 * credenciales, auditoría) están en `lib/gestor/importar-alumnos.ts`.
 */
export async function POST(req: Request) {
  const permiso = await exigirGestor();
  if (!permiso.ok) return permiso.respuesta;
  const cuerpo = await leerCuerpo(req, importarGestorSchema);
  if (!cuerpo.ok) return cuerpo.respuesta;
  const { institucionId, usuarioId } = permiso.quien;
  return importarAlumnos({ institucionId, usuarioId, origen: "GESTOR", datos: cuerpo.datos });
}
