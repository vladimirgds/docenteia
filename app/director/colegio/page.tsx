import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { auth } from "@/auth";
import { Cabecera } from "@/components/cabecera";
import { EditorMarca } from "@/components/colegio/editor-marca";
import { UnidadesColegio } from "@/components/colegio/unidades-colegio";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { colegioActivoAdmin } from "@/lib/admin/colegio-activo";
import { prisma } from "@/lib/prisma";
import { unidadesDelColegio } from "@/lib/colegio/unidades-servidor";

export const metadata: Metadata = { title: "Configurar colegio" };
export const dynamic = "force-dynamic";

/**
 * /director/colegio — lo que el DIRECTOR configura de su colegio (T22):
 * los colores de marca (bloque C) y qué unidades se ofrecen a sus alumnos
 * (bloque D). El SUPERADMIN entra con el colegio que eligió en el panel.
 */
export default async function PaginaConfigurarColegio() {
  const sesion = await auth();
  if (!sesion?.user) redirect("/login");
  const esSuperadmin = sesion.user.rol === "SUPERADMIN";
  const institucionId = esSuperadmin
    ? ((await colegioActivoAdmin())?.id ?? null)
    : ((await prisma.usuario.findUnique({ where: { id: sesion.user.id }, select: { institucionId: true } }))?.institucionId ?? null);
  if (!institucionId) redirect(esSuperadmin ? "/admin/colegios" : "/director");

  const colegio = await prisma.institucion.findUnique({
    where: { id: institucionId },
    select: { id: true, nombre: true, logoUrl: true, colorPrimario: true, colorSecundario: true, colorSuperficieSuave: true },
  });
  if (!colegio) redirect("/director");
  const unidades = await unidadesDelColegio(colegio.id);

  return (
    <div className="min-h-screen">
      <Cabecera />
      <main className="mx-auto max-w-5xl space-y-6 px-6 py-10">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2">
            <h1 className="text-3xl font-bold tracking-tight">Configurar colegio</h1>
            <p className="text-muted-foreground">{colegio.nombre}</p>
          </div>
          <Button asChild variant="outline" size="sm">
            <Link href="/director">Volver al panel</Link>
          </Button>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Unidades del colegio</CardTitle>
            <CardDescription>
              Activa o desactiva los temas según el sílabo del colegio. Un tema desactivado (con sus subtemas) deja de ofrecerse a los alumnos
              del colegio; no se borra nada: el progreso, las tareas ya asignadas y el historial se conservan, y se puede volver a activar.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <UnidadesColegio inicial={unidades} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Colores del colegio</CardTitle>
            <CardDescription>
              Los colores que verán los docentes y alumnos del colegio. Se pueden sacar del logo; todos cumplen el contraste mínimo de lectura (WCAG AA).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <EditorMarca colegio={colegio} />
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
