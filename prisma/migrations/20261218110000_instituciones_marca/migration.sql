-- T22 · Bloque C (ingesta/PROPUESTA_ESQUEMA_T16.md §C): colores de marca del colegio.
-- Aprobado por el cliente el 17-12-2026 («culmina los pendientes»).
-- Aditiva: tres columnas NULL sin DEFAULT. NULL = colores actuales de la
-- plataforma: ningún colegio cambia de aspecto hasta que se le asigne una paleta.
-- El formato #RRGGBB en mayúsculas lo exige la base, para que nunca llegue
-- texto arbitrario a las variables CSS.
--
-- Reversión:
--   ALTER TABLE "instituciones" DROP CONSTRAINT "instituciones_colores_formato";
--   ALTER TABLE "instituciones" DROP COLUMN "color_primario",
--     DROP COLUMN "color_secundario", DROP COLUMN "color_superficie_suave";

-- AlterTable
ALTER TABLE "instituciones" ADD COLUMN     "color_primario" TEXT,
ADD COLUMN     "color_secundario" TEXT,
ADD COLUMN     "color_superficie_suave" TEXT;

ALTER TABLE "instituciones"
  ADD CONSTRAINT "instituciones_colores_formato"
  CHECK (
    ("color_primario"         IS NULL OR "color_primario"         ~ '^#[0-9A-F]{6}$') AND
    ("color_secundario"       IS NULL OR "color_secundario"       ~ '^#[0-9A-F]{6}$') AND
    ("color_superficie_suave" IS NULL OR "color_superficie_suave" ~ '^#[0-9A-F]{6}$')
  );
