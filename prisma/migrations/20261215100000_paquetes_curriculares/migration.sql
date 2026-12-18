-- ═══════════════════════════════════════════════════════════════════════════
-- BLOQUE A — PAQUETES CURRICULARES v2.2 (T5 + T6 + T6.1)
--
-- Aprobado por el cliente (Virrey) el 14-12-2026 para probar «Importar Paquete
-- JSON» en staging. Es el borrador revisado `ingesta/bd_t5/A_paquetes_curriculares.sql`
-- SIN CAMBIOS en el SQL; sólo cambia esta cabecera.
--
-- Registro de importación (`paquetes_curriculares`), pertenencia de ejercicios
-- a cada versión (`paquete_curricular_ejercicios`) y vínculo del contenido
-- importado (`paqueteId`, `capacidadCneb`). Identidad canónica (capituloId +
-- competenciaId), versiones inmutables con una sola vigente y acceso denegado
-- por defecto a `anon`/`authenticated` (RLS sin políticas + REVOKE).
--
-- Aditiva: no borra, no renombra y no reescribe ninguna fila ni columna. Toda
-- columna nueva en tablas existentes es NULL y sin DEFAULT; las FK nuevas son
-- sobre columnas nuevas (todas NULL), así que los datos actuales las cumplen.
-- No toca `ejercicios_maestro_unico`.
--
-- Reversión (sólo si no se importó nada; con paquetes importados, antes hay
-- que decidir qué hacer con su contenido):
--   DROP TABLE "paquete_curricular_ejercicios"; DROP TABLE "paquetes_curriculares" CASCADE;
--   ALTER TABLE "nodos_conocimiento" DROP COLUMN "paqueteId";
--   ALTER TABLE "ejercicios" DROP COLUMN "paqueteId", DROP COLUMN "capacidadCneb";
--   ALTER TABLE "procedimientos" DROP COLUMN "paqueteId", DROP COLUMN "capacidadCneb";
--   DROP TYPE "AccionEjercicioPaquete"; DROP TYPE "OrigenCapitulo"; DROP TYPE "EstadoPaquete";
--   DELETE FROM "_prisma_migrations" WHERE migration_name = '20261215100000_paquetes_curriculares';
-- ═══════════════════════════════════════════════════════════════════════════

-- CreateEnum
CREATE TYPE "EstadoPaquete" AS ENUM ('IMPORTADO', 'RECHAZADO', 'FALLIDO');

-- CreateEnum
CREATE TYPE "OrigenCapitulo" AS ENUM ('CATALOGO', 'DERIVADA');

-- CreateEnum
CREATE TYPE "AccionEjercicioPaquete" AS ENUM ('CREADO', 'REUTILIZADO', 'ACTUALIZADO', 'REACTIVADO');

-- AlterTable
ALTER TABLE "nodos_conocimiento" ADD COLUMN     "paqueteId" TEXT;

-- AlterTable
ALTER TABLE "ejercicios" ADD COLUMN     "capacidadCneb" TEXT,
ADD COLUMN     "paqueteId" TEXT;

-- AlterTable
ALTER TABLE "procedimientos" ADD COLUMN     "capacidadCneb" TEXT,
ADD COLUMN     "paqueteId" TEXT;

-- CreateTable
CREATE TABLE "paquetes_curriculares" (
    "id" TEXT NOT NULL,
    "sha256" TEXT NOT NULL,
    "estado" "EstadoPaquete" NOT NULL,
    "codigoPaquete" TEXT,
    "capituloId" TEXT,
    "origenCapitulo" "OrigenCapitulo",
    "version" INTEGER,
    "vigente" BOOLEAN NOT NULL DEFAULT false,
    "reemplazadoEn" TIMESTAMP(3),
    "tema" TEXT,
    "motorId" TEXT,
    "motor" "Tema",
    "versionContrato" TEXT,
    "marcoCurricular" TEXT,
    "etapa" "EtapaEducativa",
    "grado" INTEGER,
    "ciclo" TEXT,
    "rama" TEXT,
    "competencia" TEXT,
    "competenciaId" TEXT,
    "capacidades" TEXT[] DEFAULT ARRAY[]::TEXT[],
    "desempeno" TEXT,
    "resumen" JSONB NOT NULL DEFAULT '{}',
    "informe" JSONB NOT NULL DEFAULT '{}',
    "importadoPorId" TEXT,
    "creadoEn" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "paquetes_curriculares_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "paquete_curricular_ejercicios" (
    "id" TEXT NOT NULL,
    "paqueteId" TEXT NOT NULL,
    "ejercicioId" TEXT,
    "ruta" TEXT NOT NULL,
    "accion" "AccionEjercicioPaquete" NOT NULL,
    "versionEjercicio" INTEGER NOT NULL,
    "contenido" JSONB NOT NULL,
    "creadoEn" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "paquete_curricular_ejercicios_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE INDEX "paquetes_curriculares_codigoPaquete_idx" ON "paquetes_curriculares"("codigoPaquete");

-- CreateIndex
CREATE INDEX "paquetes_curriculares_estado_creadoEn_idx" ON "paquetes_curriculares"("estado", "creadoEn");

-- CreateIndex
CREATE INDEX "paquetes_curriculares_capituloId_competenciaId_idx" ON "paquetes_curriculares"("capituloId", "competenciaId");

-- CreateIndex
CREATE INDEX "paquete_curricular_ejercicios_ejercicioId_idx" ON "paquete_curricular_ejercicios"("ejercicioId");

-- CreateIndex
CREATE UNIQUE INDEX "paquete_curricular_ejercicios_paqueteId_ruta_key" ON "paquete_curricular_ejercicios"("paqueteId", "ruta");

-- CreateIndex
CREATE INDEX "nodos_conocimiento_paqueteId_idx" ON "nodos_conocimiento"("paqueteId");

-- CreateIndex
CREATE INDEX "ejercicios_paqueteId_idx" ON "ejercicios"("paqueteId");

-- CreateIndex
CREATE INDEX "procedimientos_paqueteId_idx" ON "procedimientos"("paqueteId");

-- AddForeignKey
ALTER TABLE "nodos_conocimiento" ADD CONSTRAINT "nodos_conocimiento_paqueteId_fkey" FOREIGN KEY ("paqueteId") REFERENCES "paquetes_curriculares"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ejercicios" ADD CONSTRAINT "ejercicios_paqueteId_fkey" FOREIGN KEY ("paqueteId") REFERENCES "paquetes_curriculares"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "procedimientos" ADD CONSTRAINT "procedimientos_paqueteId_fkey" FOREIGN KEY ("paqueteId") REFERENCES "paquetes_curriculares"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "paquetes_curriculares" ADD CONSTRAINT "paquetes_curriculares_importadoPorId_fkey" FOREIGN KEY ("importadoPorId") REFERENCES "usuarios"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "paquete_curricular_ejercicios" ADD CONSTRAINT "paquete_curricular_ejercicios_paqueteId_fkey" FOREIGN KEY ("paqueteId") REFERENCES "paquetes_curriculares"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "paquete_curricular_ejercicios" ADD CONSTRAINT "paquete_curricular_ejercicios_ejercicioId_fkey" FOREIGN KEY ("ejercicioId") REFERENCES "ejercicios"("id") ON DELETE SET NULL ON UPDATE CASCADE;


-- ── 7. Restricciones que Prisma no expresa (SQL manual) ────────────────────

-- Anexo 3: «calcular el hash SHA-256 del archivo JSON antes de importar para
-- bloquear cargas duplicadas exactas». PARCIAL: un intento RECHAZADO o FALLIDO
-- no debe impedir reintentar el mismo archivo.
CREATE UNIQUE INDEX "paquetes_curriculares_sha256_importado"
  ON "paquetes_curriculares"("sha256")
  WHERE "estado" = 'IMPORTADO';

-- El hash siempre es SHA-256 hexadecimal en minúsculas (64 caracteres).
ALTER TABLE "paquetes_curriculares"
  ADD CONSTRAINT "paquetes_curriculares_sha256_formato"
  CHECK ("sha256" ~ '^[0-9a-f]{64}$');

-- Un paquete IMPORTADO trae siempre su identificación (campos requeridos del
-- contrato v2.2); un RECHAZADO puede no tenerla (p. ej. JSON ilegible).
ALTER TABLE "paquetes_curriculares"
  ADD CONSTRAINT "paquetes_curriculares_importado_completo"
  CHECK (
    "estado" <> 'IMPORTADO' OR (
      "codigoPaquete"   IS NOT NULL AND
      "capituloId"      IS NOT NULL AND
      "origenCapitulo"  IS NOT NULL AND
      "competenciaId"   IS NOT NULL AND
      "version"         IS NOT NULL AND
      "tema"            IS NOT NULL AND
      "versionContrato" IS NOT NULL AND
      "marcoCurricular" IS NOT NULL AND
      "etapa"           IS NOT NULL AND
      "grado"           IS NOT NULL AND
      "rama"            IS NOT NULL AND
      "competencia"     IS NOT NULL AND
      "desempeno"       IS NOT NULL AND
      cardinality("capacidades") >= 1
    )
  );

-- Grado dentro de la etapa: 1–10 (como `PerfilEstudiante.curso`).
ALTER TABLE "paquetes_curriculares"
  ADD CONSTRAINT "paquetes_curriculares_grado_rango"
  CHECK ("grado" IS NULL OR "grado" BETWEEN 1 AND 10);

-- ── T6 · Identidad y versiones (D2, D4, N2) ────────────────────────────────

-- A lo sumo UNA versión vigente por unidad lógica (capítulo, competencia). Es
-- la garantía de base de datos: aunque fallara el bloqueo de aviso del
-- importador, dos importaciones simultáneas no pueden dejar dos vigentes.
CREATE UNIQUE INDEX "paquetes_curriculares_vigente_unico"
  ON "paquetes_curriculares"("capituloId", "competenciaId")
  WHERE "vigente";

-- Números de versión únicos dentro de la unidad (sólo entre IMPORTADO).
CREATE UNIQUE INDEX "paquetes_curriculares_version_unica"
  ON "paquetes_curriculares"("capituloId", "competenciaId", "version")
  WHERE "estado" = 'IMPORTADO';

-- Sólo una versión IMPORTADA puede ser vigente o haber sido reemplazada.
ALTER TABLE "paquetes_curriculares"
  ADD CONSTRAINT "paquetes_curriculares_vigente_importado"
  CHECK ((NOT "vigente" AND "reemplazadoEn" IS NULL) OR "estado" = 'IMPORTADO');

ALTER TABLE "paquetes_curriculares"
  ADD CONSTRAINT "paquetes_curriculares_version_positiva"
  CHECK ("version" IS NULL OR "version" >= 1);

-- Mismo formato que `PATRON_CAPITULO_ID` (ingesta/contrato/esquema.py).
ALTER TABLE "paquetes_curriculares"
  ADD CONSTRAINT "paquetes_curriculares_capitulo_formato"
  CHECK ("capituloId" IS NULL OR "capituloId" ~ '^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$');

-- D2 (Virrey): una clave derivada nunca pasa por oficial ni al revés. El
-- prefijo `der.` (sin distinguir mayúsculas) está reservado a DERIVADA; T3
-- rechaza un catálogo con un capítulo `der.…`.
ALTER TABLE "paquetes_curriculares"
  ADD CONSTRAINT "paquetes_curriculares_origen_capitulo"
  CHECK (
    "origenCapitulo" IS NULL OR "capituloId" IS NULL OR
    ("origenCapitulo" = 'DERIVADA') = (left(lower("capituloId"), 4) = 'der.')
  );


-- ── T6.1 · Pertenencia de ejercicios a versiones (B6) ──────────────────────

-- La versión del ejercicio que quedó tras importar es una versión real.
ALTER TABLE "paquete_curricular_ejercicios"
  ADD CONSTRAINT "paquete_curricular_ejercicios_version_positiva"
  CHECK ("versionEjercicio" >= 1);

-- Un mismo ejercicio no aparece dos veces en la misma versión (NULL, tras un
-- borrado, no cuenta: PostgreSQL considera distintos dos NULL). T6.2: el
-- modelo Prisma lo declara con este mismo nombre (`@@unique(..., map: ...)`);
-- sin eso, `prisma migrate diff` contra PGlite lo veía como deriva (DROP INDEX).
CREATE UNIQUE INDEX "paquete_curricular_ejercicios_ejercicio_unico"
  ON "paquete_curricular_ejercicios"("paqueteId", "ejercicioId");


-- ── 8. Acceso: denegado por defecto (Supabase Data API) ────────────────────
--
-- Ninguna tabla del proyecto tiene RLS: si el esquema `public` está expuesto
-- por la Data API de Supabase, `anon`/`authenticated` podrían leer o escribir
-- tablas directamente. Las tablas NUEVAS no heredan ese riesgo:
--
--   · RLS activada y SIN políticas: para cualquier rol que no sea el dueño de
--     la tabla ni tenga BYPASSRLS, no hay filas visibles ni escribibles.
--   · REVOKE de todos los privilegios a `anon` y `authenticated` (Supabase los
--     concede por defecto en `public`). Va en un bloque que comprueba que el
--     rol existe, para que la migración también funcione en un PostgreSQL local
--     o en la base auxiliar de `prisma migrate dev`, donde esos roles no existen.
--
-- ⚠ Antes de aplicar: confirmar que el rol con el que Prisma se conecta es el
-- DUEÑO de la tabla (lo es si la crea esta misma migración) o tiene BYPASSRLS.
-- Si no, RLS sin políticas bloquearía también al importador.
-- No se toca ninguna tabla existente (sería otra decisión, fuera de T6).
-- Estos controles NO están activos hasta que la migración se aplique y se
-- verifique en la base real.

ALTER TABLE "paquetes_curriculares" ENABLE ROW LEVEL SECURITY;
ALTER TABLE "paquete_curricular_ejercicios" ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    EXECUTE 'REVOKE ALL ON TABLE "paquetes_curriculares" FROM anon';
    EXECUTE 'REVOKE ALL ON TABLE "paquete_curricular_ejercicios" FROM anon';
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    EXECUTE 'REVOKE ALL ON TABLE "paquetes_curriculares" FROM authenticated';
    EXECUTE 'REVOKE ALL ON TABLE "paquete_curricular_ejercicios" FROM authenticated';
  END IF;
END $$;
