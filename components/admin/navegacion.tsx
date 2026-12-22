import { BarraColegioActivo } from "@/components/admin/barra-colegio-activo";
import { NavegacionAdminSecciones } from "@/components/admin/navegacion-secciones";
import { colegioActivoAdmin } from "@/lib/admin/colegio-activo";

/**
 * La barra del panel de administración: las secciones y, debajo, el colegio
 * activo (ver `lib/admin/colegio-activo.ts`). Es de servidor para leer la
 * cookie del colegio sin un parpadeo de «todos los colegios» al cargar; las
 * pestañas siguen siendo de cliente (`usePathname`).
 */
export async function NavegacionAdmin() {
  const colegio = await colegioActivoAdmin();
  return (
    <>
      <NavegacionAdminSecciones />
      <BarraColegioActivo colegio={colegio ? { id: colegio.id, nombre: colegio.nombre, logoUrl: colegio.logoUrl } : null} />
    </>
  );
}
