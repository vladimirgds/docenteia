-- T22 · Bloque B (ingesta/PROPUESTA_ESQUEMA_T16.md §B): ingreso con DNI o correo.
-- Aprobado por el cliente el 17-12-2026 («culmina los pendientes»).
-- Aditiva: una columna NULL sin DEFAULT; ninguna fila existente cambia.
-- Decisiones por defecto de la propuesta: sólo DNI peruano de 8 dígitos (B-1);
-- el correo sigue siendo obligatorio (B-2); único en toda la plataforma.
--
-- Reversión:
--   DROP INDEX "usuarios_dni_key";
--   ALTER TABLE "usuarios" DROP CONSTRAINT "usuarios_dni_formato";
--   ALTER TABLE "usuarios" DROP COLUMN "dni";

-- AlterTable
ALTER TABLE "usuarios" ADD COLUMN     "dni" TEXT;

ALTER TABLE "usuarios"
  ADD CONSTRAINT "usuarios_dni_formato"
  CHECK ("dni" IS NULL OR "dni" ~ '^[0-9]{8}$');

-- CreateIndex
CREATE UNIQUE INDEX "usuarios_dni_key" ON "usuarios"("dni");
