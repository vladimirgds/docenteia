-- T16 — Gráfico vectorial propio en métodos, procedimientos y ejercicios.
-- Aprobado por el cliente el 14-12-2026 (columna de texto, en lugar de
-- convertir a PNG). Aditiva: dos columnas NULL, sin valor por defecto; ninguna
-- fila existente cambia. Los métodos son filas de `procedimientos` (tipo METODO).
--
-- La aplicación sólo guarda SVG que pasaron la lista blanca de
-- lib/ingesta/svg.ts y los vuelve a comprobar al leerlos; la base añade el
-- límite de tamaño del cliente («menos de 5 KB») como red de seguridad.
--
-- Reversión:
--   ALTER TABLE "ejercicios" DROP COLUMN "grafico_svg";
--   ALTER TABLE "procedimientos" DROP COLUMN "grafico_svg";

-- AlterTable
ALTER TABLE "ejercicios" ADD COLUMN     "grafico_svg" TEXT;

-- AlterTable
ALTER TABLE "procedimientos" ADD COLUMN     "grafico_svg" TEXT;

ALTER TABLE "ejercicios" ADD CONSTRAINT "ejercicios_grafico_svg_tamano"
  CHECK ("grafico_svg" IS NULL OR octet_length("grafico_svg") < 5120);
ALTER TABLE "procedimientos" ADD CONSTRAINT "procedimientos_grafico_svg_tamano"
  CHECK ("grafico_svg" IS NULL OR octet_length("grafico_svg") < 5120);
