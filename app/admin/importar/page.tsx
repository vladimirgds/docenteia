import Link from "next/link";
import { redirect } from "next/navigation";
import type { Metadata } from "next";

import { auth } from "@/auth";
import { Cabecera } from "@/components/cabecera";
import { ImportarPaquete } from "@/components/admin/importar-paquete";
import { NavegacionAdmin } from "@/components/admin/navegacion";
import { prisma } from "@/lib/prisma";

export const metadata: Metadata = { title: "Importar paquete · Administración" };
export const dynamic = "force-dynamic";

const ESTADO: Record<string, string> = { IMPORTADO: "Importado", RECHAZADO: "Rechazado", FALLIDO: "Falló" };

/**
 * «Importar Paquete JSON» (T18): carga un paquete curricular v2.2 (un capítulo
 * de un libro) al catálogo maestro, en BORRADOR.
 *
 * Sólo SUPERADMIN: lo comprueba el middleware (`/admin`), esta página y, otra
 * vez, cada ruta de /api/admin/ingesta (`exigirSuperadmin()`). La página no
 * escribe nada: sólo lista los últimos intentos (metadatos, nunca el paquete).
 */
export default async function PaginaImportarPaquete() {
  const sesion = await auth();
  if (!sesion?.user || sesion.user.rol !== "SUPERADMIN") redirect("/login");

  const recientes = await prisma.paqueteCurricular.findMany({
    orderBy: { creadoEn: "desc" },
    take: 15,
    select: {
      id: true,
      estado: true,
      tema: true,
      capituloId: true,
      competenciaId: true,
      version: true,
      vigente: true,
      creadoEn: true,
      _count: { select: { miembros: true } },
    },
  });

  return (
    <div className="min-h-screen">
      <Cabecera />
      <NavegacionAdmin />
      <main className="mx-auto max-w-5xl space-y-6 px-6 py-10">
        <div className="space-y-2">
          <h1 className="text-3xl font-bold tracking-tight">Importar Paquete JSON</h1>
          <p className="text-muted-foreground">
            Carga un capítulo del libro (paquete curricular v2.2) al banco de ejercicios del catálogo maestro. Todo entra en
            borrador: ningún alumno lo ve hasta que se revisa y se publica.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 rounded border border-dashed p-4" data-testid="acceso-subir-libro">
          <Link
            href="/admin/importar/libro"
            className="inline-flex items-center rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90"
          >
            Subir libro (PDF)
          </Link>
          <span className="text-sm text-muted-foreground">
            ¿Aún no tienes el JSON? Sube el PDF del libro y el sistema arma el borrador del capítulo para revisarlo.
          </span>
        </div>

        <ImportarPaquete />

        <section className="space-y-2">
          <h2 className="text-xl font-semibold">Últimos intentos</h2>
          {recientes.length === 0 ? (
            <p className="text-sm text-muted-foreground">Todavía no se ha importado ningún paquete.</p>
          ) : (
            <div className="overflow-x-auto rounded border">
              <table className="w-full text-sm" data-testid="paquetes-recientes">
                <thead className="bg-muted/40 text-left">
                  <tr>
                    <th className="p-2">Fecha</th>
                    <th className="p-2">Estado</th>
                    <th className="p-2">Tema</th>
                    <th className="p-2">Capítulo · competencia</th>
                    <th className="p-2">Versión</th>
                    <th className="p-2">Ejercicios</th>
                  </tr>
                </thead>
                <tbody>
                  {recientes.map((p) => (
                    <tr key={p.id} className="border-t">
                      <td className="p-2 whitespace-nowrap">{p.creadoEn.toLocaleString("es-PE", { timeZone: "America/Lima" })}</td>
                      <td className="p-2">{ESTADO[p.estado] ?? p.estado}</td>
                      <td className="p-2">{p.tema ?? "—"}</td>
                      <td className="p-2 font-mono text-xs">{p.capituloId ? `${p.capituloId} · ${p.competenciaId ?? "—"}` : "—"}</td>
                      <td className="p-2">{p.version ? `v${p.version}${p.vigente ? " (vigente)" : ""}` : "—"}</td>
                      <td className="p-2">{p.estado === "IMPORTADO" ? p._count.miembros : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
