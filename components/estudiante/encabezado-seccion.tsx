import Link from "next/link";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Mascota } from "@/components/estudiante/mascota";

/**
 * Piezas comunes de las pantallas del alumno, con el mismo estilo que el
 * panel de inicio (tarjetas blancas de borde verde suave, cabecera con
 * degradado verde claro). Sin estado ni hooks: sirven tanto en páginas de
 * servidor como dentro de componentes de cliente.
 */

const TARJETA =
  "rounded-3xl border border-[#dcefe0] bg-white/80 shadow-[0_18px_40px_-28px_rgba(20,90,39,0.45)] backdrop-blur";

/** Cabecera de una sección: icono, título (h1), descripción y acciones opcionales. */
export function EncabezadoSeccion({
  icono,
  titulo,
  descripcion,
  children,
}: {
  icono: ReactNode;
  titulo: ReactNode;
  descripcion?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <section
      className={`za-sube relative overflow-hidden bg-gradient-to-br from-[#f1faf2] via-[#e4f6e8] to-[#cfeed6] p-6 sm:p-8 ${TARJETA}`}
    >
      {/* Figuras de fondo, sólo decorativas. */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-y-0 right-0 hidden w-72 select-none sm:block">
        <span className="absolute right-32 top-4 font-serif text-6xl font-bold text-[#2ca447]/15">π</span>
        <span className="absolute bottom-3 right-56 font-serif text-5xl font-bold text-[#2ca447]/10">∑</span>
        <span className="absolute right-8 top-6 h-14 w-14 rotate-12 rounded-2xl border-4 border-[#2ca447]/15" />
        <span className="absolute bottom-5 right-20 h-9 w-9 rounded-full bg-[#2ca447]/10" />
      </div>
      <div className="relative z-10 flex flex-col gap-4 sm:flex-row sm:items-start">
        <span className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-[#4fbb66] to-[#1f8a39] text-white shadow-[0_10px_24px_-10px_rgba(31,138,57,0.8)] [&_svg]:h-7 [&_svg]:w-7">
          {icono}
        </span>
        <div className="max-w-3xl space-y-2">
          <h1 className="text-3xl font-extrabold tracking-tight text-[#11431f]">{titulo}</h1>
          {descripcion && <p className="text-slate-700">{descripcion}</p>}
          {children}
        </div>
      </div>
    </section>
  );
}

/** «Todavía no hay…»: tarjeta amable con la mascota y, si hay, un siguiente paso. */
export function EstadoVacio({
  titulo,
  mensaje,
  accion,
  testId,
}: {
  titulo: ReactNode;
  mensaje: ReactNode;
  accion?: { href: string; texto: string };
  testId?: string;
}) {
  return (
    <section
      data-testid={testId}
      className={`za-sube flex flex-col items-center gap-5 p-6 text-center sm:flex-row sm:p-8 sm:text-left ${TARJETA}`}
      style={{ animationDelay: "80ms" }}
    >
      <Mascota animo="pensando" id="mascota-vacio" decorativa className="h-28 w-28 shrink-0" />
      <div className="space-y-2">
        <h2 className="text-xl font-bold text-[#11431f]">{titulo}</h2>
        <p className="text-slate-600">{mensaje}</p>
        {accion && (
          <Button asChild className="mt-2 rounded-full px-5 font-semibold">
            <Link href={accion.href}>{accion.texto}</Link>
          </Button>
        )}
      </div>
    </section>
  );
}
