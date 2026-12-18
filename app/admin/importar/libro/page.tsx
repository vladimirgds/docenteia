import Link from "next/link";
import { redirect } from "next/navigation";
import type { Metadata } from "next";

import { auth } from "@/auth";
import { Cabecera } from "@/components/cabecera";
import { NavegacionAdmin } from "@/components/admin/navegacion";
import { SubirLibro } from "@/components/admin/subir-libro";

export const metadata: Metadata = { title: "Subir libro (PDF) · Administración" };
export const dynamic = "force-dynamic";

/**
 * «Subir libro (PDF)» (T23): del PDF del libro a un borrador de capítulo del
 * contrato v2.2, revisado por una persona y luego importado con la vista previa
 * de siempre. Sólo SUPERADMIN (middleware, esta página y la ruta del ticket).
 */
export default async function PaginaSubirLibro() {
  const sesion = await auth();
  if (!sesion?.user || sesion.user.rol !== "SUPERADMIN") redirect("/login");

  return (
    <div className="min-h-screen">
      <Cabecera />
      <NavegacionAdmin />
      <main className="mx-auto max-w-5xl space-y-6 px-6 py-10">
        <div className="space-y-2">
          <Link href="/admin/importar" className="text-sm text-muted-foreground hover:underline">← Importar Paquete JSON</Link>
          <h1 className="text-3xl font-bold tracking-tight">Subir libro (PDF)</h1>
          <p className="text-muted-foreground">
            Elige el PDF y las páginas de un capítulo. La IA lee cada página; el sistema arma el capítulo con métodos,
            procedimientos con «Ahora tú» y un banco de ejercicios en tres niveles, y lo valida con SymPy y KaTeX. Tú
            revisas lo marcado y lo pasas a la vista previa de importación.
          </p>
        </div>
        <SubirLibro />
      </main>
    </div>
  );
}
