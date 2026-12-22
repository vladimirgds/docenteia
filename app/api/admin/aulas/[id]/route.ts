import { NextResponse } from "next/server";
import { Prisma } from "@prisma/client";

import { prisma } from "@/lib/prisma";
import { exigirSuperadmin } from "@/lib/admin/api";
import { asignarDocenteSchema } from "@/lib/admin/aulas";
import { conflicto, fallo, leerCuerpo, noEncontrado } from "@/lib/docente/api";
import {
  TAREA_CON_TRABAJO,
  confirmacionCoincide,
  confirmarEliminacionSchema,
  trabajoDeAlumnosEnAula,
} from "@/lib/admin/eliminacion";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * PATCH /api/admin/aulas/[id] (checklist actualizado de HITO 4, "Flujo de
 * Asignación Posterior"): asigna, cambia o quita el docente titular de un
 * aula YA creada. El aula misma se crea sin titular
 * (`POST /api/admin/aulas`); esta ruta es el segundo paso, separado a
 * propósito —desacoplar la estructura física/académica (el aula) de la
 * asignación de personas (quién la dirige)—.
 */
export async function PATCH(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const permiso = await exigirSuperadmin();
  if (!permiso.ok) return permiso.respuesta;
  const { id } = await params;

  const cuerpo = await leerCuerpo(req, asignarDocenteSchema);
  if (!cuerpo.ok) return cuerpo.respuesta;
  const { docenteId, activa, nombre } = cuerpo.datos;

  try {
    const aula = await prisma.aula.findUnique({ where: { id }, select: { id: true, docenteId: true, activa: true, nombre: true } });
    if (!aula) return noEncontrado("Esa aula");

    if (docenteId) {
      const docente = await prisma.usuario.findUnique({ where: { id: docenteId }, select: { id: true, rol: true } });
      if (!docente) return noEncontrado("Ese docente");
      if (docente.rol !== "DOCENTE" && docente.rol !== "DIRECTOR" && docente.rol !== "SUPERADMIN") {
        return conflicto("El titular de un aula tiene que ser un docente, un director o el administrador.");
      }
    }

    const [actualizada] = await prisma.$transaction([
      prisma.aula.update({
        where: { id },
        data: {
          ...(docenteId !== undefined ? { docenteId } : {}),
          ...(activa !== undefined ? { activa } : {}),
          ...(nombre !== undefined ? { nombre } : {}),
        },
        include: { docente: { select: { nombre: true } } },
      }),
      // Activar/desactivar queda en Auditoría (18-12-2026); el cambio de
      // titular se sigue registrando como hasta ahora (sin fila propia).
      prisma.logAuditoria.createMany({
        data: [
          ...(activa !== undefined && activa !== aula.activa
            ? [
                {
                  usuarioId: permiso.quien.usuarioId,
                  accion: activa ? "AULA_ACTIVADA" : "AULA_DESACTIVADA",
                  entidad: "Aula",
                  entidadId: id,
                  datosPrevios: { activa: aula.activa },
                  datosNuevos: { activa },
                },
              ]
            : []),
          // Renombrar también queda en Auditoría, con el nombre anterior (21-12-2026).
          ...(nombre !== undefined && nombre !== aula.nombre
            ? [
                {
                  usuarioId: permiso.quien.usuarioId,
                  accion: "AULA_RENOMBRADA",
                  entidad: "Aula",
                  entidadId: id,
                  datosPrevios: { nombre: aula.nombre },
                  datosNuevos: { nombre },
                },
              ]
            : []),
        ],
      }),
    ]);

    return NextResponse.json({
      aula: {
        id: actualizada.id,
        nombre: actualizada.nombre,
        activa: actualizada.activa,
        docenteId: actualizada.docenteId,
        docente: actualizada.docente?.nombre ?? null,
      },
    });
  } catch (e) {
    if (e instanceof Prisma.PrismaClientKnownRequestError && e.code === "P2025") {
      return noEncontrado("Esa aula o ese docente");
    }
    return fallo(e, "admin/aulas:asignar-docente");
  }
}

/**
 * GET /api/admin/aulas/[id] — qué pasaría al eliminar esta aula (lo usa la
 * confirmación del panel). No cambia nada.
 */
export async function GET(_req: Request, { params }: { params: Promise<{ id: string }> }) {
  const permiso = await exigirSuperadmin();
  if (!permiso.ok) return permiso.respuesta;
  const { id } = await params;
  try {
    const aula = await prisma.aula.findUnique({
      where: { id },
      select: {
        id: true,
        nombre: true,
        grado: true,
        seccion: true,
        codigoAcceso: true,
        activa: true,
        institucion: { select: { nombre: true } },
        _count: { select: { matriculas: true, tareas: true } },
      },
    });
    if (!aula) return noEncontrado("Esa aula");
    const trabajo = (await trabajoDeAlumnosEnAula(id)) ?? { entregas: 0, intentos: 0, sesiones: 0 };
    return NextResponse.json({
      aula: {
        id: aula.id,
        nombre: aula.nombre,
        grado: aula.grado,
        seccion: aula.seccion,
        codigoAcceso: aula.codigoAcceso,
        activa: aula.activa,
        institucion: aula.institucion.nombre,
      },
      matriculas: aula._count.matriculas,
      tareas: aula._count.tareas,
      trabajo,
      conTrabajo: trabajo.entregas + trabajo.intentos + trabajo.sesiones > 0,
    });
  } catch (e) {
    return fallo(e, "admin/aulas:analizar");
  }
}

/**
 * DELETE /api/admin/aulas/[id] — eliminar un aula (pedido de Virrey,
 * 18-12-2026). Misma regla que el gestor académico
 * (`DELETE /api/gestor/aulas/[id]`), sin limitarse a un colegio:
 *
 *   - confirmación explícita: el cuerpo trae el código de acceso del aula;
 *   - con trabajo de alumnos (entregas, intentos o tutorías en sus tareas) NO
 *     se elimina: 409 `aula_con_trabajo`, y el panel ofrece desactivarla, que
 *     la cierra a matrículas nuevas y conserva el historial;
 *   - sin trabajo, se elimina con sus matrículas y tareas vacías. Los alumnos
 *     NO se borran: sólo dejan de estar matriculados en ella.
 *
 * Comprobación y borrado en una sola sentencia, en la misma transacción que
 * el registro de Auditoría.
 */
export async function DELETE(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const permiso = await exigirSuperadmin();
  if (!permiso.ok) return permiso.respuesta;
  const { id } = await params;

  const cuerpo = await leerCuerpo(req, confirmarEliminacionSchema);
  if (!cuerpo.ok) return cuerpo.respuesta;

  try {
    const aula = await prisma.aula.findUnique({
      where: { id },
      select: {
        nombre: true,
        etapa: true,
        grado: true,
        seccion: true,
        codigoAcceso: true,
        activa: true,
        institucionId: true,
        docenteId: true,
        _count: { select: { matriculas: true, tareas: true } },
      },
    });
    if (!aula) return noEncontrado("Esa aula");

    if (!confirmacionCoincide(cuerpo.datos.confirmacion, aula.codigoAcceso)) {
      return conflicto(`Para confirmar, escribe exactamente el código del aula (${aula.codigoAcceso}).`);
    }

    const borrada = await prisma.$transaction(async (tx) => {
      const r = await tx.aula.deleteMany({ where: { id, tareas: { none: TAREA_CON_TRABAJO } } });
      if (r.count === 0) return false;
      await tx.logAuditoria.create({
        data: {
          usuarioId: permiso.quien.usuarioId,
          accion: "AULA_ELIMINADA",
          entidad: "Aula",
          entidadId: id,
          datosPrevios: {
            nombre: aula.nombre,
            etapa: aula.etapa,
            grado: aula.grado,
            seccion: aula.seccion,
            codigoAcceso: aula.codigoAcceso,
            activa: aula.activa,
            institucionId: aula.institucionId,
            docenteId: aula.docenteId,
          },
          datosNuevos: {
            por: "SUPERADMIN",
            matriculasBorradas: aula._count.matriculas,
            tareasBorradas: aula._count.tareas,
          },
        },
      });
      return true;
    });

    if (!borrada) {
      const trabajo = await trabajoDeAlumnosEnAula(id);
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
    return NextResponse.json({ ok: true, matriculas: aula._count.matriculas, tareas: aula._count.tareas });
  } catch (e) {
    return fallo(e, "admin/aulas:eliminar");
  }
}
