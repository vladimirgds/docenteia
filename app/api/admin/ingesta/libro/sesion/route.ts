import { NextResponse } from "next/server";

import { exigirSuperadmin } from "@/lib/admin/api";
import { ingestaHabilitada } from "@/lib/ingesta/admin-importacion";
import { configuracionLibro, emitirTicket, type SesionLibro } from "@/lib/ingesta/libro";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * POST /api/admin/ingesta/libro/sesion (T23): ticket de 15 minutos para que el
 * navegador del administrador hable con el servicio de ingesta («Subir libro
 * (PDF)»). Sólo SUPERADMIN y con INGESTA_CURRICULAR_HABILITADA=true. No
 * escribe nada: lo que lee el modelo y el borrador quedan en el navegador
 * hasta que el administrador lo pasa por la vista previa y lo importa.
 */
export async function POST() {
  const permiso = await exigirSuperadmin();
  if (!permiso.ok) return permiso.respuesta;
  if (!ingestaHabilitada(process.env)) {
    return NextResponse.json({ error: "La ingesta curricular está desactivada en este servidor." }, { status: 503 });
  }
  const config = configuracionLibro(process.env);
  if (!config.ok) return NextResponse.json({ error: config.motivo }, { status: 503 });
  const { ticket, expira } = emitirTicket(config.token);
  const cuerpo: SesionLibro = { servicio: config.servicio, ticket, expiraEn: new Date(expira * 1000).toISOString() };
  return NextResponse.json(cuerpo, { headers: { "Cache-Control": "no-store" } });
}
