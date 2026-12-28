import type { Metadata } from "next";
import Link from "next/link";

import { Presentation } from "lucide-react";

import { auth } from "@/auth";
import { EncabezadoSeccion, EstadoVacio } from "@/components/estudiante/encabezado-seccion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { prisma } from "@/lib/prisma";
import { ETIQUETA_TIPO, type TipoProcedimiento } from "@/lib/docente/procedimientos";
import { dondeProcedimientosDelAlumno } from "@/lib/docente/procedimientos-servidor";
import { idsDelSubarbol } from "@/lib/leccion/disponibles";
import { temasDesactivadosParaAlumno } from "@/lib/colegio/unidades";

export const metadata: Metadata = { title: "Explicaciones · MentorIA Math" };
export const dynamic = "force-dynamic";

/**
 * /estudiante/pizarra — lo que el alumno puede abrir en la pizarra.
 * Con `?tema=<id>` (la tarjeta de un tema sin motor en la lección), sólo las
 * explicaciones de ese tema y de sus subtemas.
 */
export default async function PaginaExplicaciones({ searchParams }: { searchParams: Promise<{ tema?: string }> }) {
  const sesion = await auth();
  const { tema: temaId } = await searchParams;
  const tema = temaId
    ? await prisma.nodoConocimiento.findFirst({ where: { id: temaId, estado: "PUBLICADO" }, select: { id: true, titulo: true } })
    : null;
  const delTema = tema ? { nodoId: { in: await idsDelSubarbol(tema.id) } } : {};
  // Bloque D (T22): sin las explicaciones de los temas que su colegio desactivó.
  const desactivados = sesion?.user?.id ? [...(await temasDesactivadosParaAlumno(sesion.user.id))] : [];
  const activos = desactivados.length ? { NOT: { nodoId: { in: desactivados } } } : {};
  const lista = sesion?.user?.id
    ? await prisma.procedimiento.findMany({
        where: { AND: [dondeProcedimientosDelAlumno(sesion.user.id), delTema, activos] },
        orderBy: { actualizadoEn: "desc" },
        take: 100,
        select: { id: true, tipo: true, titulo: true, descripcion: true, nodo: { select: { titulo: true } } },
      })
    : [];

  return (
    <div className="space-y-6">
      <EncabezadoSeccion
        icono={<Presentation aria-hidden="true" />}
        titulo={tema ? `Explicaciones: ${tema.titulo}` : "Explicaciones en la pizarra"}
        descripcion="Un profesor virtual te explica cada ejemplo paso a paso. Toca un término para oír qué significa y pide una pista cuando la necesites."
      >
        {tema && (
          <Button asChild variant="ghost" size="sm" className="px-0 font-semibold text-[#1f8a39]">
            <Link href="/estudiante/pizarra">Ver todas las explicaciones</Link>
          </Button>
        )}
      </EncabezadoSeccion>
      {lista.length === 0 ? (
        <EstadoVacio
          titulo="Todavía no hay explicaciones"
          mensaje="Cuando tu profesor publique una, aparecerá aquí. Mientras tanto, puedes practicar una ecuación paso a paso."
          accion={{ href: "/estudiante/practica-guiada", texto: "Practicar paso a paso" }}
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {lista.map((p) => (
            <Card key={p.id} className="flex flex-col">
              <CardHeader>
                <CardTitle className="text-lg">{p.titulo}</CardTitle>
                <div className="flex flex-wrap gap-1 pt-1">
                  <Badge variant="contorno">{ETIQUETA_TIPO[p.tipo as TipoProcedimiento]}</Badge>
                  {p.nodo && <Badge variant="neutro">{p.nodo.titulo}</Badge>}
                </div>
                {p.descripcion && <CardDescription>{p.descripcion}</CardDescription>}
              </CardHeader>
              <CardContent className="mt-auto">
                <Button asChild>
                  <Link href={`/estudiante/pizarra/${p.id}`}>Abrir</Link>
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
