-- ═══════════════════════════════════════════════════════════════════════════
-- T16 · PROPUESTA B — DNI como identificador de acceso. BORRADOR NO APLICADO.
-- Ver ingesta/PROPUESTA_ESQUEMA_T16.md §B. NO está en prisma/migrations a
-- propósito: `vercel-build` aplica sola cualquier carpeta de ahí.
-- Aditiva: una columna NULL sin DEFAULT; ninguna fila existente cambia.
-- ═══════════════════════════════════════════════════════════════════════════

ALTER TABLE "usuarios" ADD COLUMN "dni" TEXT;

-- Formato: DNI peruano de 8 dígitos (decisión B-1: ampliar a carné de
-- extranjería sólo si el cliente lo pide; sería cambiar este CHECK).
ALTER TABLE "usuarios"
  ADD CONSTRAINT "usuarios_dni_formato"
  CHECK ("dni" IS NULL OR "dni" ~ '^[0-9]{8}$');

-- Único en toda la plataforma (un alumno es UNA cuenta aunque estudie en dos
-- colegios). Varios NULL no chocan entre sí.
CREATE UNIQUE INDEX "usuarios_dni_key" ON "usuarios"("dni");

-- Reversión:
--   DROP INDEX "usuarios_dni_key";
--   ALTER TABLE "usuarios" DROP CONSTRAINT "usuarios_dni_formato";
--   ALTER TABLE "usuarios" DROP COLUMN "dni";
