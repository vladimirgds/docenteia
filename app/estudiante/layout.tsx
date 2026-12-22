import Link from "next/link";
import { LogOut } from "lucide-react";

import { auth, signOut } from "@/auth";
import { Cabecera } from "@/components/cabecera";
import { LogoColegio } from "@/components/logo-colegio";
import { NavegacionInferior, NavegacionLateral } from "@/components/estudiante/navegacion-alumno";
import { institucionDeUsuario, type InstitucionVisible } from "@/lib/instituciones/datos";
import { ETIQUETA_ROL } from "@/lib/rbac";

/**
 * La zona del alumno tiene su propio aspecto (verde, con menú lateral y barra
 * inferior en el móvil), pedido por el cliente para que la vista del
 * estudiante sea más atractiva. Las demás zonas siguen con la `Cabecera`
 * común. Los colores verdes se aplican sólo dentro de `.zona-alumno` (ver
 * `globals.css`), así que no tocan a docentes, directores ni administración.
 *
 * La cabecera conserva lo que ya tenía la común —el colegio del alumno,
 * «Ayuda» a la altura del nombre y «Salir»—, con los mismos `data-testid`.
 */

function Marca({ compacta = false }: { compacta?: boolean }) {
  return (
    <Link href="/estudiante" className="flex items-center gap-3" aria-label="MentorIA Math, ir al inicio">
      <span
        className={
          compacta
            ? "grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-[#2ca447] to-[#1b6e30]"
            : "grid h-11 w-11 place-items-center rounded-2xl bg-white/15 ring-1 ring-white/25"
        }
      >
        <svg viewBox="0 0 64 64" className={compacta ? "h-5 w-5" : "h-7 w-7"} aria-hidden="true">
          <path
            d="M12 48V18l20 18 20-18v30"
            fill="none"
            stroke={compacta ? "#ffffff" : "#b7f5c2"}
            strokeWidth="8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </span>
      {compacta ? (
        <span className="hidden text-base font-extrabold tracking-tight text-[#11431f] min-[420px]:inline">
          MentorIA <span className="text-[#2ca447]">Math</span>
        </span>
      ) : (
        <span className="leading-tight">
          <span className="block text-lg font-extrabold text-white">MentorIA</span>
          <span className="block text-sm font-bold text-[#84d494]">Math</span>
        </span>
      )}
    </Link>
  );
}

/** Un fallo al consultar el colegio deja la cabecera sin colegio, nunca la página sin cabecera. */
async function colegioDelAlumno(id: string): Promise<InstitucionVisible | null> {
  try {
    return await institucionDeUsuario(id, "ESTUDIANTE");
  } catch {
    return null;
  }
}

export default async function LayoutEstudiante({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const sesion = await auth();

  // Sin sesión de alumno (no debería pasar: el middleware ya lo redirige), se
  // conserva el aspecto de siempre.
  if (!sesion?.user || sesion.user.rol !== "ESTUDIANTE") {
    return (
      <div className="min-h-screen">
        <Cabecera />
        <main className="mx-auto max-w-5xl px-6 py-10">{children}</main>
      </div>
    );
  }

  const { name, rol } = sesion.user;
  const colegio = await colegioDelAlumno(sesion.user.id);
  const iniciales =
    (name ?? "")
      .split(" ")
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase())
      .join("") || "A";

  return (
    <div className="zona-alumno flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col overflow-hidden bg-gradient-to-b from-[#1b6e30] via-[#185f2b] to-[#11431f] p-5 text-white lg:flex">
        <div className="pointer-events-none absolute -bottom-24 -left-20 h-72 w-72 rounded-full bg-[#2ca447]/25 blur-3xl" aria-hidden="true" />
        <Marca />
        <NavegacionLateral />
        <div className="relative mt-auto flex flex-col items-center gap-2 pb-4 text-center">
          <span className="font-serif text-7xl font-bold leading-none text-[#84d494] drop-shadow-[0_6px_18px_rgba(132,212,148,0.35)]" aria-hidden="true">
            π
          </span>
          <p className="text-base font-semibold leading-snug text-white/90">
            Sueña. Aprende.
            <br />
            Supérate.
          </p>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-[#d6eadb] bg-white/85 backdrop-blur">
          <div className="flex items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <div className="lg:hidden">
                <Marca compacta />
              </div>
              {colegio && (
                <div
                  className="flex min-w-0 items-center gap-2 border-l border-[#d6eadb] pl-3 lg:border-l-0 lg:pl-0"
                  data-testid="colegio-cabecera"
                >
                  <LogoColegio url={colegio.logoUrl} nombre={colegio.nombre} className="h-9 w-9 rounded-xl" />
                  <span className="hidden truncate text-sm font-semibold text-slate-600 sm:inline">{colegio.nombre}</span>
                </div>
              )}
            </div>

            <div className="flex items-center gap-3 sm:gap-4">
              {/* «Ayuda» a la altura del nombre (misma línea base), igual que en la cabecera común. */}
              <div className="flex items-baseline gap-4"><Link href="/ayuda" className="text-sm font-semibold text-slate-500 hover:text-[#1f8a39]" data-testid="enlace-ayuda">Ayuda</Link><div className="hidden text-right text-sm leading-tight sm:block" data-testid="usuario-cabecera">
                  <p className="font-semibold text-slate-900">{name}</p>
                  <p className="text-slate-500">{ETIQUETA_ROL[rol]}</p>
                </div>
              </div>
              <span
                className="hidden h-10 w-10 shrink-0 place-items-center rounded-full bg-gradient-to-br from-[#4fbb66] to-[#1f8a39] text-sm font-bold text-white ring-4 ring-[#e8f6eb] min-[420px]:grid"
                aria-hidden="true"
              >
                {iniciales}
              </span>
              <form
                action={async () => {
                  "use server";
                  await signOut({ redirectTo: "/login" });
                }}
              >
                <button
                  type="submit"
                  className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-[#d6eadb] bg-white px-3 text-sm font-semibold text-slate-700 transition-colors hover:border-[#2ca447] hover:text-[#1f8a39]"
                >
                  <LogOut className="h-4 w-4" aria-hidden="true" />
                  Salir
                </button>
              </form>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-28 pt-6 sm:px-6 lg:px-8 lg:pb-12 lg:pt-8">{children}</main>
      </div>

      <NavegacionInferior />
    </div>
  );
}
