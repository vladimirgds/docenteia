import { cookies } from "next/headers";
import type { Prisma } from "@prisma/client";

import { auth } from "@/auth";
import { SELECCION_INSTITUCION, type InstitucionVisible } from "@/lib/instituciones/datos";
import { prisma } from "@/lib/prisma";

/**
 * El «colegio activo» del administrador de la plataforma (pedido del cliente,
 * 17-12-2026): al hacer clic en un colegio, TODO el panel —estado, usuarios
 * (director, docentes, alumnos), aulas y los paneles Docente y Directivo— se
 * orienta sólo a ese colegio, y sigue así mientras navega, hasta que elige
 * otro o vuelve a «todos los colegios».
 *
 * Vive en una cookie httpOnly con el id del colegio, no en la URL: así se
 * conserva al saltar entre secciones sin tener que arrastrar un parámetro por
 * cada enlace. Es sólo una PREFERENCIA DE VISTA del SUPERADMIN: no da ni quita
 * permisos (las rutas de /api/admin siguen exigiendo SUPERADMIN igual), y
 * para cualquier otro rol se ignora.
 *
 * El catálogo de contenidos (temas, ejercicios, importación y revisión
 * curricular) sigue siendo el compartido: separarlo por colegio necesita la
 * copia por colegio del bloque E de la propuesta de esquema, aún sin aprobar.
 */
export const COOKIE_COLEGIO_ADMIN = "mentoria_colegio_admin";

/** Ocho horas: una jornada de trabajo; al día siguiente se vuelve a elegir. */
export const DURACION_COLEGIO_ADMIN_S = 8 * 60 * 60;

const ID_VALIDO = /^[A-Za-z0-9_-]{1,64}$/;

export function idColegioValido(id: unknown): id is string {
  return typeof id === "string" && ID_VALIDO.test(id);
}

/**
 * El colegio activo, o `null` si no hay ninguno, si quien mira no es
 * SUPERADMIN o si el colegio ya no existe. Un fallo de la base deja el panel
 * en «todos los colegios», nunca la página rota.
 */
export async function colegioActivoAdmin(): Promise<InstitucionVisible | null> {
  const sesion = await auth();
  if (sesion?.user?.rol !== "SUPERADMIN") return null;
  const id = (await cookies()).get(COOKIE_COLEGIO_ADMIN)?.value;
  if (!idColegioValido(id)) return null;
  try {
    return await prisma.institucion.findUnique({ where: { id }, select: SELECCION_INSTITUCION });
  } catch {
    return null;
  }
}

/**
 * Los usuarios de un colegio: el personal lo tiene en su cuenta
 * (`institucionId`); el alumno, por la matrícula en un aula del colegio. Es
 * el mismo criterio que ya usa el filtro «Colegio» de /admin/usuarios.
 */
export function usuariosDelColegio(institucionId: string): Prisma.UsuarioWhereInput {
  return { OR: [{ institucionId }, { matriculas: { some: { aula: { institucionId } } } }] };
}

/** Los perfiles de alumno matriculados en alguna aula del colegio. */
export function perfilesDelColegio(institucionId: string): Prisma.PerfilEstudianteWhereInput {
  return { usuario: { matriculas: { some: { aula: { institucionId } } } } };
}
