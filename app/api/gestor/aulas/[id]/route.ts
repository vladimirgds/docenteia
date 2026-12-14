import { NextResponse } from "next/server";
import type { Prisma } from "@prisma/client";

import { prisma } from "@/lib/prisma";
import { conflicto, fallo, leerCuerpo, noEncontrado } from "@/lib/docente/api";
import { aulaDelColegio, exigirGestor } from "@/lib/gestor/api";
import { editarAulaGestorSchema } from "@/lib/gestor/esquemas";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * PATCH /api/gestor/aulas/[id] — asignar o quitar el docente del aula, o
 * activarla/desactivarla. Sólo aulas y docentes de SU colegio: un aula de otro
 * colegio responde 404, como si no existiera.
 */
export async function PATCH(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const permiso = await exigirGestor();
  if (!permiso.ok) return permiso.respuesta;
  const { id } = await params;
  const cuerpo = await leerCuerpo(req, editarAulaGestorSchema);
  if (!cuerpo.ok) return cuerpo.respuesta;
  const { docenteId, activa } = cuerpo.datos;

  try {
    const aula = await aulaDelColegio(id, permiso.quien.institucionId);
    if (!aula) return noEncontrado("Esa aula");

    if (docenteId) {
      const docente = await prisma.usuario.findUnique({ where: { id: docenteId }, select: { rol: true, institucionId: true, activo: true } });
      if (!docente || docente.institucionId !== permiso.quien.institucionId) return noEncontrado("Ese docente");
      if (docente.rol !== "DOCENTE") return conflicto("El titular del aula tiene que ser un docente del colegio.");
      if (!docente.activo) return conflicto("Esa cuenta de docente está suspendida.");
    }

    const actualizada = await prisma.aula.update({
      where: { id },
      data: { ...(docenteId !== undefined ? { docenteId } : {}), ...(activa !== undefined ? { activa } : {}) },
      select: { id: true, activa: true, docenteId: true, docente: { select: { nombre: true } } },
    });
    await prisma.logAuditoria.create({
      data: { usuarioId: permiso.quien.usuarioId, accion: "AULA_MODIFICADA", entidad: "Aula", entidadId: id, datosNuevos: { docenteId, activa, por: "GESTOR" } },
    });
    return NextResponse.json({ aula: { ...actualizada, docente: actualizada.docente?.nombre ?? null } });
  } catch (e) {
    return fallo(e, "gestor/aulas:editar");
  }
}

/**
 * DELETE /api/gestor/aulas/[id] — el gestor académico ELIMINA un aula de SU
 * colegio (pedido del cliente, 14-12-2026).
 *
 * Borrar un aula borra en cascada sus matrículas y tareas, y con ellas las
 * entregas, intentos y sesiones de tutoría de los alumnos. Mientras el cliente
 * no decida qué pasa con ese historial, un aula CON TRABAJO DE ALUMNOS no se
 * elimina (409): se puede desactivar, que la cierra y lo conserva. Un aula sin
 * trabajo (recién creada, de prueba, o sólo con matrículas) sí se elimina.
 *
 * La comprobación y el borrado son UNA sentencia (`deleteMany` con la
 * condición): un trabajo entregado entre medias impide el borrado, no se pierde.
 */
export async function DELETE(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  const permiso = await exigirGestor();
  if (!permiso.ok) return permiso.respuesta;
  const { id } = await params;

  try {
    const aula = await aulaDelColegio(id, permiso.quien.institucionId);
    if (!aula) return noEncontrado("Esa aula");

    const resumen = await prisma.aula.findUnique({
      where: { id },
      select: { codigoAcceso: true, docenteId: true, _count: { select: { matriculas: true, tareas: true } } },
    });
    const borradas = await prisma.aula.deleteMany({
      where: { id, institucionId: permiso.quien.institucionId, tareas: { none: TAREA_CON_TRABAJO } },
    });
    if (borradas.count === 0) {
      // O la tiene otra petición (ya no existe), o tiene trabajo de alumnos.
      const trabajo = await trabajoDeAlumnos(id);
      if (trabajo === null) return noEncontrado("Esa aula");
      return NextResponse.json(
        {
          error: `«${aula.nombre}» tiene trabajo de alumnos (${trabajo.entregas} entrega(s), ${trabajo.intentos} intento(s), ${trabajo.sesiones} sesión(es) de tutoría) y eliminarla lo borraría. Desactívala para cerrarla conservando el historial.`,
          codigo: "aula_con_trabajo",
          trabajo,
        },
        { status: 409 },
      );
    }
    await prisma.logAuditoria.create({
      data: {
        usuarioId: permiso.quien.usuarioId,
        accion: "AULA_ELIMINADA",
        entidad: "Aula",
        entidadId: id,
        datosNuevos: {
          por: "GESTOR",
          nombre: aula.nombre,
          etapa: aula.etapa,
          grado: aula.grado,
          codigoAcceso: resumen?.codigoAcceso ?? null,
          docenteId: resumen?.docenteId ?? null,
          matriculasBorradas: resumen?._count.matriculas ?? 0,
          tareasBorradas: resumen?._count.tareas ?? 0,
        },
      },
    });
    return NextResponse.json({ ok: true, matriculas: resumen?._count.matriculas ?? 0, tareas: resumen?._count.tareas ?? 0 });
  } catch (e) {
    return fallo(e, "gestor/aulas:eliminar");
  }
}

/** Una tarea en la que algún alumno ya trabajó. */
const TAREA_CON_TRABAJO = {
  OR: [{ entregas: { some: {} } }, { intentos: { some: {} } }, { sesionesTutoria: { some: {} } }],
} satisfies Prisma.TareaWhereInput;

async function trabajoDeAlumnos(aulaId: string) {
  const existe = await prisma.aula.findUnique({ where: { id: aulaId }, select: { id: true } });
  if (!existe) return null;
  const [entregas, intentos, sesiones] = await Promise.all([
    prisma.entregaTarea.count({ where: { tarea: { aulaId } } }),
    prisma.intentoTarea.count({ where: { tarea: { aulaId } } }),
    prisma.sesionTutoria.count({ where: { tarea: { aulaId } } }),
  ]);
  return { entregas, intentos, sesiones };
}
