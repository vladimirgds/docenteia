import { z } from "zod";
import type { Prisma } from "@prisma/client";

import { prisma } from "@/lib/prisma";

/**
 * Eliminar usuarios y aulas desde el panel de administración (pedido de
 * Virrey, 18-12-2026: «quiero poder eliminar usuarios», «debo poder eliminar
 * aulas», con confirmación explícita, sin autoeliminarse y con registro en
 * Auditoría).
 *
 * Regla única para los dos casos, la misma que ya usa el gestor académico
 * para sus aulas (`DELETE /api/gestor/aulas/[id]`):
 *
 *   - SIN historial de alumnos → se borra de verdad (purga controlada).
 *   - CON historial → NO se borra: se da de baja (cuenta suspendida / aula
 *     desactivada). Borrar arrastraría en cascada entregas, intentos,
 *     tutorías y progreso, y dejaría los reportes del colegio con huecos.
 *
 * La confirmación explícita es escribir el correo del usuario o el código del
 * aula: un clic accidental, o una petición sin ese dato, no borra nada.
 */

export const confirmarEliminacionSchema = z.object({
  confirmacion: z.string().trim().min(1, "Falta escribir la confirmación."),
});

/** Una tarea en la que algún alumno ya trabajó. */
export const TAREA_CON_TRABAJO = {
  OR: [{ entregas: { some: {} } }, { intentos: { some: {} } }, { sesionesTutoria: { some: {} } }],
} satisfies Prisma.TareaWhereInput;

/** Trabajo de alumnos dentro de un aula, o `null` si el aula no existe. */
export async function trabajoDeAlumnosEnAula(aulaId: string) {
  const existe = await prisma.aula.findUnique({ where: { id: aulaId }, select: { id: true } });
  if (!existe) return null;
  const [entregas, intentos, sesiones] = await Promise.all([
    prisma.entregaTarea.count({ where: { tarea: { aulaId } } }),
    prisma.intentoTarea.count({ where: { tarea: { aulaId } } }),
    prisma.sesionTutoria.count({ where: { tarea: { aulaId } } }),
  ]);
  return { entregas, intentos, sesiones };
}

/**
 * Lo que quedaría afectado al borrar un usuario.
 *
 * `historial` son los datos que se PERDERÍAN (cascada): si alguno es > 0, la
 * cuenta no se borra, se da de baja. `efectos` son cosas que cambian pero no
 * se pierden (SetNull o filas que sólo existen por la cuenta): se muestran en
 * la confirmación para que el administrador sepa qué pasa.
 */
export async function analizarUsuario(id: string) {
  const u = await prisma.usuario.findUnique({
    where: { id },
    select: {
      id: true,
      nombre: true,
      email: true,
      dni: true,
      rol: true,
      activo: true,
      institucionId: true,
      perfilEstudiante: {
        select: {
          _count: {
            select: { intentosDiagnostico: true, sesiones: true, progreso: true, errores: true, historialNivel: true },
          },
        },
      },
      _count: {
        select: {
          entregas: true,
          intentosTarea: true,
          tutorias: true,
          practicasGuiadas: true,
          decisionesPedagogicas: true,
          actividadContenido: true,
          tareasAsignadas: true,
          matriculas: true,
          aulasComoDocente: true,
          temasCreados: true,
          ejerciciosCreados: true,
          procedimientosCreados: true,
          fichasCreadas: true,
          reglasCreadas: true,
        },
      },
    },
  });
  if (!u) return null;

  const p = u.perfilEstudiante?._count;
  const c = u._count;
  const historial = {
    entregas: c.entregas,
    intentos: c.intentosTarea,
    tutorias: c.tutorias,
    practicas: c.practicasGuiadas,
    decisiones: c.decisionesPedagogicas,
    contenidoUsado: c.actividadContenido,
    // Las tareas de un docente se borran con él (Cascade) y con ellas el
    // trabajo de sus alumnos: cuentan como historial aunque estén vacías.
    tareasAsignadas: c.tareasAsignadas,
    diagnosticos: p?.intentosDiagnostico ?? 0,
    sesionesAprendizaje: p?.sesiones ?? 0,
    progreso: (p?.progreso ?? 0) + (p?.errores ?? 0) + (p?.historialNivel ?? 0),
  };
  const efectos = {
    matriculas: c.matriculas,
    aulasComoTitular: c.aulasComoDocente,
    contenidoCreado: c.temasCreados + c.ejerciciosCreados + c.procedimientosCreados + c.fichasCreadas + c.reglasCreadas,
  };
  const conHistorial = Object.values(historial).some((n) => n > 0);

  return {
    usuario: {
      id: u.id,
      nombre: u.nombre,
      email: u.email,
      dni: u.dni,
      rol: u.rol,
      activo: u.activo,
      institucionId: u.institucionId,
    },
    historial,
    efectos,
    conHistorial,
  };
}

export type AnalisisUsuario = NonNullable<Awaited<ReturnType<typeof analizarUsuario>>>;

/** Cómo se lee el historial en la confirmación y en el aviso 409. */
export function describirHistorial(h: AnalisisUsuario["historial"]): string[] {
  const partes: [number, string][] = [
    [h.entregas, "entrega(s) de tareas"],
    [h.intentos, "intento(s) de ejercicios"],
    [h.tutorias, "sesión(es) de tutoría"],
    [h.practicas, "práctica(s) guiada(s)"],
    [h.diagnosticos, "diagnóstico(s)"],
    [h.sesionesAprendizaje, "sesión(es) de aprendizaje"],
    [h.progreso, "registro(s) de progreso"],
    [h.contenidoUsado, "clase(s) o método(s) consultado(s)"],
    [h.decisiones, "decisión(es) pedagógica(s)"],
    [h.tareasAsignadas, "tarea(s) asignada(s) como docente"],
  ];
  return partes.filter(([n]) => n > 0).map(([n, t]) => `${n} ${t}`);
}

/** Correo escrito para confirmar, sin distinguir mayúsculas ni espacios. */
export function confirmacionCoincide(escrito: string, esperado: string): boolean {
  return escrito.trim().toLowerCase() === esperado.trim().toLowerCase();
}
