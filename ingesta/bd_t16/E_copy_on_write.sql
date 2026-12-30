-- ═══════════════════════════════════════════════════════════════════════════
-- T16 · PROPUESTA E — Copy-on-Write por colegio (IC §C «Edición Aislada»).
-- BORRADOR NO APLICADO. Ver ingesta/PROPUESTA_ESQUEMA_T16.md §E.
--
-- Un CLON es una fila normal de la misma tabla con:
--   institucionId     = el colegio que la editó
--   origen_maestro_id = la fila del catálogo maestro que sustituye
-- Leer «el contenido de un colegio» = sus clones vivos + las maestras que no
-- tienen clon vivo de ese colegio. «Restaurar versión original» = ARCHIVAR el
-- clon (no se borra: el historial del alumno apunta a él).
--
-- Aditiva salvo el paso 4 (sustituye un índice por otro MÁS ESTRECHO, que
-- por eso se crea siempre sin conflicto con los datos actuales).
-- ═══════════════════════════════════════════════════════════════════════════

-- 1. Columnas (NULL, sin DEFAULT: toda fila existente queda como no-clon).
ALTER TABLE "nodos_conocimiento" ADD COLUMN "origen_maestro_id" TEXT;
ALTER TABLE "ejercicios"         ADD COLUMN "origen_maestro_id" TEXT;
ALTER TABLE "procedimientos"     ADD COLUMN "origen_maestro_id" TEXT;

-- 2. FK a la misma tabla. SET NULL: si algún día se borra la maestra, el clon
--    sobrevive como contenido propio del colegio (no se pierde su trabajo).
ALTER TABLE "nodos_conocimiento" ADD CONSTRAINT "nodos_conocimiento_origen_maestro_id_fkey"
  FOREIGN KEY ("origen_maestro_id") REFERENCES "nodos_conocimiento"("id") ON DELETE SET NULL ON UPDATE CASCADE;
ALTER TABLE "ejercicios" ADD CONSTRAINT "ejercicios_origen_maestro_id_fkey"
  FOREIGN KEY ("origen_maestro_id") REFERENCES "ejercicios"("id") ON DELETE SET NULL ON UPDATE CASCADE;
ALTER TABLE "procedimientos" ADD CONSTRAINT "procedimientos_origen_maestro_id_fkey"
  FOREIGN KEY ("origen_maestro_id") REFERENCES "procedimientos"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- 3. Invariantes que SÍ puede comprobar la base de datos:
--    a) un clon siempre pertenece a un colegio (al revés no: el currículo
--       propio de un colegio, HITO 4, tiene colegio y no tiene origen);
--    b) una fila no es clon de sí misma;
--    c) como mucho UN clon vivo por (maestra, colegio).
--    «La maestra es del catálogo (institucionId NULL)» y «del mismo tema» los
--    comprueba la aplicación dentro de la transacción que clona: un CHECK no
--    ve otras filas. No se propone ningún trigger.
ALTER TABLE "nodos_conocimiento" ADD CONSTRAINT "nodos_conocimiento_clon_con_colegio"
  CHECK ("origen_maestro_id" IS NULL OR ("institucionId" IS NOT NULL AND "origen_maestro_id" <> "id"));
ALTER TABLE "ejercicios" ADD CONSTRAINT "ejercicios_clon_con_colegio"
  CHECK ("origen_maestro_id" IS NULL OR ("institucionId" IS NOT NULL AND "origen_maestro_id" <> "id"));
ALTER TABLE "procedimientos" ADD CONSTRAINT "procedimientos_clon_con_colegio"
  CHECK ("origen_maestro_id" IS NULL OR ("institucionId" IS NOT NULL AND "origen_maestro_id" <> "id"));

CREATE UNIQUE INDEX "nodos_conocimiento_clon_vivo_unico"
  ON "nodos_conocimiento"("origen_maestro_id", "institucionId")
  WHERE "origen_maestro_id" IS NOT NULL AND "estado" <> 'ARCHIVADO';
CREATE UNIQUE INDEX "ejercicios_clon_vivo_unico"
  ON "ejercicios"("origen_maestro_id", "institucionId")
  WHERE "origen_maestro_id" IS NOT NULL AND "estado" <> 'ARCHIVADO';
CREATE UNIQUE INDEX "procedimientos_clon_vivo_unico"
  ON "procedimientos"("origen_maestro_id", "institucionId")
  WHERE "origen_maestro_id" IS NOT NULL AND "estado" <> 'ARCHIVADO';

-- 4. Un clon que conserva el enunciado chocaría con su propia maestra en
--    `ejercicios_maestro_unico (motor, nivel, enunciado) WHERE ambito =
--    'MAESTRO'` (ESQUEMA_BD_T5.md §6.1, caso 5). Se sustituye por el MISMO
--    índice que excluye los clones. Crear antes de quitar, como el HITO 1:
--    el índice nuevo cubre un subconjunto de filas del antiguo, así que los
--    datos actuales ya lo cumplen y el catálogo nunca queda sin protección.
CREATE UNIQUE INDEX "ejercicios_maestro_unico_sin_clones"
  ON "ejercicios"("motor", "nivel", "enunciado")
  WHERE "ambito" = 'MAESTRO' AND "origen_maestro_id" IS NULL;
DROP INDEX "ejercicios_maestro_unico";

-- Reversión (en este orden; el paso 4 sólo se puede deshacer si no hay clones
-- vivos que repitan el enunciado de su maestra):
--   CREATE UNIQUE INDEX "ejercicios_maestro_unico" ON "ejercicios"("motor","nivel","enunciado") WHERE "ambito" = 'MAESTRO';
--   DROP INDEX "ejercicios_maestro_unico_sin_clones";
--   DROP INDEX "<tabla>_clon_vivo_unico"; ALTER TABLE "<tabla>" DROP CONSTRAINT "<tabla>_clon_con_colegio";
--   ALTER TABLE "<tabla>" DROP COLUMN "origen_maestro_id";   -- (la FK cae con la columna)
