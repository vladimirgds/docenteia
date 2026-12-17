import { NextResponse } from "next/server";
import { z } from "zod";

import { auth } from "@/auth";
import { prisma } from "@/lib/prisma";
import { fallo, leerCuerpo, noEncontrado } from "@/lib/docente/api";
import { normalizarHex, problemaDePaleta } from "@/lib/marca/paleta";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * PUT /api/instituciones/[id]/marca — guarda la paleta de marca del colegio
 * (bloque C, T22). `null` en los tres colores vuelve a los de la plataforma.
 *
 * Pueden hacerlo el administrador de la plataforma y el DIRECTOR o el GESTOR
 * de ESE colegio (IC §D: «lo que el Director o el gestor confirma»). El
 * colegio del usuario se lee de la base, no del token de sesión, por si se
 * le cambió después de iniciar sesión.
 */
const cuerpoSchema = z.object({
  colorPrimario: z.string().nullable(),
  colorSecundario: z.string().nullable(),
  colorSuperficieSuave: z.string().nullable(),
});

export async function PUT(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const sesion = await auth();
  const usuario = sesion?.user;
  if (!usuario) return NextResponse.json({ error: "No autenticado." }, { status: 401 });
  const { id } = await params;

  if (usuario.rol !== "SUPERADMIN") {
    const propio =
      usuario.rol === "DIRECTOR" || usuario.rol === "GESTOR"
        ? await prisma.usuario.findUnique({ where: { id: usuario.id }, select: { institucionId: true, activo: true } })
        : null;
    if (!propio?.activo || propio.institucionId !== id) {
      return NextResponse.json({ error: "Sólo el director o el gestor del colegio, o el administrador, pueden cambiar sus colores." }, { status: 403 });
    }
  }

  const cuerpo = await leerCuerpo(req, cuerpoSchema);
  if (!cuerpo.ok) return cuerpo.respuesta;
  const d = cuerpo.datos;

  const quitar = d.colorPrimario === null && d.colorSecundario === null && d.colorSuperficieSuave === null;
  if (!quitar) {
    const problema = problemaDePaleta(d);
    if (problema) return NextResponse.json({ error: problema }, { status: 422 });
  }
  const nuevos = {
    colorPrimario: quitar ? null : normalizarHex(d.colorPrimario),
    colorSecundario: quitar ? null : normalizarHex(d.colorSecundario),
    colorSuperficieSuave: quitar ? null : normalizarHex(d.colorSuperficieSuave),
  };

  try {
    const actual = await prisma.institucion.findUnique({
      where: { id },
      select: { colorPrimario: true, colorSecundario: true, colorSuperficieSuave: true },
    });
    if (!actual) return noEncontrado("Ese colegio");
    const [colegio] = await prisma.$transaction([
      prisma.institucion.update({
        where: { id },
        data: nuevos,
        select: { id: true, colorPrimario: true, colorSecundario: true, colorSuperficieSuave: true },
      }),
      prisma.logAuditoria.create({
        data: { usuarioId: usuario.id, accion: "MARCA_MODIFICADA", entidad: "Institucion", entidadId: id, datosPrevios: actual, datosNuevos: nuevos },
      }),
    ]);
    return NextResponse.json({ colegio });
  } catch (e) {
    return fallo(e, "instituciones/marca");
  }
}
