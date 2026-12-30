-- T22 · Bloque E (ingesta/PROPUESTA_ESQUEMA_T16.md §E): Copy-on-Write por
-- colegio y «Restaurar versión original». IC §C: «Si un docente edita un
-- guion, ejemplo o ejercicio, se clona automáticamente vinculándolo a su
-- institucion_id y origen_maestro_id, ocultando el original solo para ese
-- colegio e incluyendo el botón "Restaurar versión original"».
-- Aprobado por el cliente el 17-12-2026 («culmina los pendientes»).
--
-- Un CLON es una fila normal de la misma tabla con `institucionId` = el colegio
-- y `origen_maestro_id` = la fila del catálogo que sustituye. «Restaurar» =
-- ARCHIVAR el clon (nunca borrarlo: el historial del alumno apunta a él).
--
-- El único cambio no puramente aditivo es el índice único del catálogo de
-- ejercicios: se crea PRIMERO el nuevo (el mismo, sin los clones; cubre un
-- subconjunto de filas del antiguo, así que los datos actuales ya lo cumplen)
-- y SÓLO DESPUÉS se retira el antiguo. Entre filas que no son clones el
-- catálogo sigue protegido contra duplicados.
--
-- Comprobación previa recomendada en producción (sólo lectura; no debe
-- devolver filas):
--   SELECT "motor","nivel","enunciado", count(*) FROM "ejercicios"
--   WHERE "ambito" = 'MAESTRO' GROUP BY 1,2,3 HAVING count(*) > 1;
--
-- Reversión (en este orden):
--   CREATE UNIQUE INDEX "ejercicios_maestro_unico" ON "ejercicios"("motor","nivel","enunciado") WHERE "ambito" = 'MAESTRO';
--     (falla si hay clones con el enunciado de su maestra: archivarlos o borrarlos antes)
--   DROP INDEX "ejercicios_maestro_unico_sin_clones";
--   DROP INDEX "nodos_conocimiento_clon_vivo_unico"; DROP INDEX "ejercicios_clon_vivo_unico"; DROP INDEX "procedimientos_clon_vivo_unico";
--   ALTER TABLE "nodos_conocimiento" DROP COLUMN "origen_maestro_id";
--   ALTER TABLE "ejercicios" DROP COLUMN "origen_maestro_id";
--   ALTER TABLE "procedimientos" DROP COLUMN "origen_maestro_id";


ALTER TABLE "nodos_conocimiento" ADD COLUMN "origen_maestro_id" TEXT;
ALTER TABLE "ejercicios"         ADD COLUMN "origen_maestro_id" TEXT;
ALTER TABLE "procedimientos"     ADD COLUMN "origen_maestro_id" TEXT;

ALTER TABLE "nodos_conocimiento" ADD CONSTRAINT "nodos_conocimiento_origen_maestro_id_fkey"
  FOREIGN KEY ("origen_maestro_id") REFERENCES "nodos_conocimiento"("id") ON DELETE SET NULL ON UPDATE CASCADE;
ALTER TABLE "ejercicios" ADD CONSTRAINT "ejercicios_origen_maestro_id_fkey"
  FOREIGN KEY ("origen_maestro_id") REFERENCES "ejercicios"("id") ON DELETE SET NULL ON UPDATE CASCADE;
ALTER TABLE "procedimientos" ADD CONSTRAINT "procedimientos_origen_maestro_id_fkey"
  FOREIGN KEY ("origen_maestro_id") REFERENCES "procedimientos"("id") ON DELETE SET NULL ON UPDATE CASCADE;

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

CREATE UNIQUE INDEX "ejercicios_maestro_unico_sin_clones"
  ON "ejercicios"("motor", "nivel", "enunciado")
  WHERE "ambito" = 'MAESTRO' AND "origen_maestro_id" IS NULL;
DROP INDEX "ejercicios_maestro_unico";

