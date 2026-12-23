import type { Metadata } from "next";

import { ListChecks } from "lucide-react";

import { EncabezadoSeccion } from "@/components/estudiante/encabezado-seccion";
import { MetodosVista } from "@/components/estudiante/metodos";

export const metadata: Metadata = { title: "Métodos · MentorIA Math" };
export const dynamic = "force-dynamic";

/** /estudiante/metodos — practicar los métodos que publica el profesor. */
export default function PaginaMetodos() {
  return (
    <div className="space-y-6">
      <EncabezadoSeccion
        icono={<ListChecks aria-hidden="true" />}
        titulo="Métodos"
        descripcion="Los métodos que ha publicado tu profesor. Elige uno, resuelve un problema de ese tipo y el tutor te dirá si va bien y te dará pistas si te atascas."
      />
      <MetodosVista />
    </div>
  );
}
