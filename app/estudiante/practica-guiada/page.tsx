import type { Metadata } from "next";

import { PencilLine } from "lucide-react";

import { EncabezadoSeccion } from "@/components/estudiante/encabezado-seccion";
import { PracticaGuiadaVista } from "@/components/estudiante/practica-guiada";

export const metadata: Metadata = { title: "Practicar paso a paso · MentorIA Math" };
export const dynamic = "force-dynamic";

/** /estudiante/practica-guiada — resolver una ecuación paso a paso con un tutor que valida cada paso. */
export default function PaginaPracticaGuiada() {
  return (
    <div className="space-y-6">
      <EncabezadoSeccion
        icono={<PencilLine aria-hidden="true" />}
        titulo="Practicar paso a paso"
        descripcion="Resuelve una ecuación paso a paso. Elige el modo: con el tutor acompañándote (guiada), por tu cuenta (libre), sin ayudas (evaluación) o viendo la solución explicada (explicación)."
      />
      <PracticaGuiadaVista />
    </div>
  );
}
