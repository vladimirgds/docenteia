-- ═══════════════════════════════════════════════════════════════════════════
-- T16 · PROPUESTA C — colores de marca del colegio (IC §D). BORRADOR NO APLICADO.
-- Nombres de columna los del cliente, como `max_alumnos` y `fecha_expiracion`
-- (migración 20261209100000_instituciones_licencia).
-- Aditiva: tres columnas NULL sin DEFAULT. NULL = colores por defecto de la
-- plataforma, así que ningún colegio existente cambia de aspecto.
-- ═══════════════════════════════════════════════════════════════════════════

ALTER TABLE "instituciones"
  ADD COLUMN "color_primario"         TEXT,
  ADD COLUMN "color_secundario"       TEXT,
  ADD COLUMN "color_superficie_suave" TEXT;

-- Siempre "#RRGGBB" en mayúsculas: la aplicación normaliza antes de guardar.
-- Con este CHECK un valor ajeno (p. ej. "red; background:url(...)") nunca
-- llega a inyectarse como variable CSS.
ALTER TABLE "instituciones"
  ADD CONSTRAINT "instituciones_colores_formato"
  CHECK (
    ("color_primario"         IS NULL OR "color_primario"         ~ '^#[0-9A-F]{6}$') AND
    ("color_secundario"       IS NULL OR "color_secundario"       ~ '^#[0-9A-F]{6}$') AND
    ("color_superficie_suave" IS NULL OR "color_superficie_suave" ~ '^#[0-9A-F]{6}$')
  );

-- Reversión:
--   ALTER TABLE "instituciones" DROP CONSTRAINT "instituciones_colores_formato";
--   ALTER TABLE "instituciones" DROP COLUMN "color_primario",
--     DROP COLUMN "color_secundario", DROP COLUMN "color_superficie_suave";
