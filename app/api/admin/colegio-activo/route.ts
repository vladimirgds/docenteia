import { NextResponse } from "next/server";
import { z } from "zod";

import { exigirSuperadmin } from "@/lib/admin/api";
import { COOKIE_COLEGIO_ADMIN, DURACION_COLEGIO_ADMIN_S, idColegioValido } from "@/lib/admin/colegio-activo";
import { fallo, leerCuerpo } from "@/lib/docente/api";
import { prisma } from "@/lib/prisma";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * Elegir (POST `{ institucionId }`) o soltar (DELETE) el colegio activo del
 * panel de administración —ver `lib/admin/colegio-activo.ts`—. Sólo cambia
 * qué se MUESTRA; no toca datos ni permisos, así que no deja rastro en la
 * auditoría.
 */
export async function POST(req: Request) {
  const permiso = await exigirSuperadmin();
  if (!permiso.ok) return permiso.respuesta;

  const cuerpo = await leerCuerpo(req, z.object({ institucionId: z.string() }));
  if (!cuerpo.ok) return cuerpo.respuesta;
  const id = cuerpo.datos.institucionId;
  if (!idColegioValido(id)) {
    return NextResponse.json({ error: "Elige un colegio válido." }, { status: 400 });
  }

  try {
    const colegio = await prisma.institucion.findUnique({ where: { id }, select: { id: true, nombre: true } });
    if (!colegio) return NextResponse.json({ error: "Ese colegio ya no existe." }, { status: 404 });

    const respuesta = NextResponse.json({ colegio });
    respuesta.cookies.set(COOKIE_COLEGIO_ADMIN, colegio.id, {
      httpOnly: true,
      sameSite: "lax",
      secure: process.env.NODE_ENV === "production",
      path: "/",
      maxAge: DURACION_COLEGIO_ADMIN_S,
    });
    return respuesta;
  } catch (e) {
    return fallo(e, "admin/colegio-activo:elegir");
  }
}

export async function DELETE() {
  const permiso = await exigirSuperadmin();
  if (!permiso.ok) return permiso.respuesta;

  const respuesta = NextResponse.json({ colegio: null });
  respuesta.cookies.set(COOKIE_COLEGIO_ADMIN, "", { httpOnly: true, sameSite: "lax", path: "/", maxAge: 0 });
  return respuesta;
}
