"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BookOpen, ClipboardList, Home, ListChecks, PencilLine, Presentation } from "lucide-react";

import { cn } from "@/lib/utils";

/**
 * Las secciones del alumno. «Inicio» sólo se marca en el propio panel; las
 * demás, también en sus subpáginas (p. ej. /estudiante/pizarra/[id]).
 */
const SECCIONES = [
  { href: "/estudiante", etiqueta: "Inicio", corta: "Inicio", icono: Home, exacta: true },
  { href: "/estudiante/leccion", etiqueta: "Lecciones", corta: "Lecciones", icono: BookOpen },
  { href: "/estudiante/pizarra", etiqueta: "Pizarra", corta: "Pizarra", icono: Presentation },
  { href: "/estudiante/practica-guiada", etiqueta: "Práctica guiada", corta: "Práctica", icono: PencilLine },
  { href: "/estudiante/metodos", etiqueta: "Métodos", corta: "Métodos", icono: ListChecks },
  { href: "/estudiante/tareas", etiqueta: "Tareas", corta: "Tareas", icono: ClipboardList },
] as const;

function activa(pathname: string, href: string, exacta?: boolean) {
  return exacta ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);
}

/** Menú lateral (pantallas grandes): verde oscuro, con la sección actual resaltada. */
export function NavegacionLateral() {
  const pathname = usePathname();
  return (
    <nav className="mt-8 flex flex-col gap-1.5" aria-label="Secciones del alumno">
      {SECCIONES.map(({ href, etiqueta, icono: Icono, ...s }) => {
        const actual = activa(pathname, href, "exacta" in s ? s.exacta : false);
        return (
          <Link
            key={href}
            href={href}
            aria-current={actual ? "page" : undefined}
            className={cn(
              "flex items-center gap-3 rounded-2xl px-4 py-3 text-sm font-semibold transition-colors",
              actual
                ? "bg-gradient-to-r from-[#4fbb66] to-[#2ca447] text-white shadow-[0_8px_24px_-8px_rgba(44,164,71,0.7)]"
                : "text-white/80 hover:bg-white/10 hover:text-white",
            )}
          >
            <Icono className="h-5 w-5" aria-hidden="true" />
            {etiqueta}
          </Link>
        );
      })}
    </nav>
  );
}

/** Barra inferior (móvil y tableta): las seis secciones al alcance del pulgar. */
export function NavegacionInferior() {
  const pathname = usePathname();
  return (
    <nav
      className="fixed inset-x-0 bottom-0 z-40 border-t border-[#d6eadb] bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:hidden"
      aria-label="Secciones del alumno"
    >
      <ul className="mx-auto grid max-w-xl grid-cols-6">
        {SECCIONES.map(({ href, corta, icono: Icono, ...s }) => {
          const actual = activa(pathname, href, "exacta" in s ? s.exacta : false);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={actual ? "page" : undefined}
                className={cn(
                  "flex flex-col items-center gap-1 px-1 py-2 text-[11px] font-semibold transition-colors",
                  actual ? "text-[#1f8a39]" : "text-slate-500 hover:text-[#1f8a39]",
                )}
              >
                <span
                  className={cn(
                    "grid h-8 w-8 place-items-center rounded-xl transition-colors",
                    actual && "bg-[#e8f6eb]",
                  )}
                >
                  <Icono className="h-5 w-5" aria-hidden="true" />
                </span>
                {corta}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
