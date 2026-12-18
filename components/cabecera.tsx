import Link from "next/link";

import { auth, signOut } from "@/auth";
import { VolverAdmin } from "@/components/admin/volver-admin";
import { LogoColegio } from "@/components/logo-colegio";
import { Button } from "@/components/ui/button";
import { colegioActivoAdmin } from "@/lib/admin/colegio-activo";
import { institucionDeUsuario, type InstitucionVisible } from "@/lib/instituciones/datos";
import { cssDeMarca } from "@/lib/marca/paleta";
import { avisoLicencia, estadoLicencia } from "@/lib/instituciones/licencia";
import { ETIQUETA_ROL, INICIO_POR_ROL } from "@/lib/rbac";

/**
 * El colegio del usuario (logo y nombre) para la cabecera. Director, docente
 * y alumno lo ven siempre; el superadministrador, sólo el colegio que eligió
 * en el panel (ver `lib/admin/colegio-activo.ts`) —sin elegir, su panel
 * abarca todos los colegios—. Un fallo al consultarlo deja la cabecera sin
 * colegio, nunca la página sin cabecera.
 */
async function colegioDe(id: string, rol: Parameters<typeof institucionDeUsuario>[1]): Promise<InstitucionVisible | null> {
  if (rol === "SUPERADMIN") return colegioActivoAdmin();
  try {
    return await institucionDeUsuario(id, rol);
  } catch {
    return null;
  }
}

export async function Cabecera() {
  const sesion = await auth();
  if (!sesion?.user) return null;

  const { name, rol } = sesion.user;
  const colegio = await colegioDe(sesion.user.id, rol);
  // Bloque C (T22): los colores de marca del colegio, si los tiene. `cssDeMarca`
  // sólo escribe colores #RRGGBB ya normalizados: nunca texto arbitrario.
  const marca = colegio ? cssDeMarca(colegio) : null;
  // T22: aviso de la licencia del colegio, sólo para quien la gestiona o enseña
  // (no para los alumnos).
  const licencia =
    colegio && rol !== "ESTUDIANTE" ? avisoLicencia(estadoLicencia(colegio.fechaExpiracion), colegio.nombre) : null;

  return (
    <header className="border-b" style={marca ? { borderBottomColor: "var(--brand-primary)" } : undefined}>
      {marca && <style data-testid="estilo-marca" dangerouslySetInnerHTML={{ __html: marca }} />}
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-6 py-4">
        <div className="flex min-w-0 items-center gap-3">
          <Link href={INICIO_POR_ROL[rol]} className="shrink-0 font-semibold tracking-tight">
            MentorIA Math
          </Link>
          {colegio && (
            <div className="flex min-w-0 items-center gap-2 border-l pl-3" data-testid="colegio-cabecera">
              <LogoColegio url={colegio.logoUrl} nombre={colegio.nombre} className="h-9 w-9" />
              <span className="truncate text-sm font-medium text-muted-foreground">{colegio.nombre}</span>
            </div>
          )}
        </div>

        <div className="flex items-center gap-4">
          {rol === "SUPERADMIN" && <VolverAdmin />}
          {/* «Ayuda» va a la altura del nombre (misma línea base), no centrado
              entre el nombre y el rol; «Salir» sí queda centrado con el bloque. */}
          <div className="flex items-baseline gap-4">
            <Link href="/ayuda" className="text-sm font-medium text-muted-foreground hover:text-foreground" data-testid="enlace-ayuda">
              Ayuda
            </Link>
            <div className="text-right text-sm leading-tight" data-testid="usuario-cabecera">
              <p className="font-medium">{name}</p>
              <p className="text-muted-foreground">{ETIQUETA_ROL[rol]}</p>
            </div>
          </div>
          <form
            action={async () => {
              "use server";
              await signOut({ redirectTo: "/login" });
            }}
          >
            <Button type="submit" variant="outline" size="sm">
              Salir
            </Button>
          </form>
        </div>
      </div>
      {licencia && (
        <div
          role="status"
          data-testid="aviso-licencia"
          data-tono={licencia.tono}
          className={licencia.tono === "grave" ? "border-t border-red-200 bg-red-50 px-6 py-2 text-center text-sm text-red-800" : "border-t border-amber-200 bg-amber-50 px-6 py-2 text-center text-sm text-amber-900"}
        >
          {licencia.texto}
        </div>
      )}
    </header>
  );
}
