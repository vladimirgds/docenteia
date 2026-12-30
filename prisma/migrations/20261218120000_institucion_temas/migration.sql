-- T22 · Bloque D (ingesta/PROPUESTA_ESQUEMA_T16.md §D): el director activa o
-- desactiva unidades (temas) para su colegio. IC §C: «Director/Coordinador
-- (activa/desactiva unidades según su sílabo)».
-- Aprobado por el cliente el 17-12-2026 («culmina los pendientes»).
-- Aditiva: una tabla nueva. SIN FILA = ACTIVO: un tema nuevo nace activo y no
-- hace falta crear filas para el catálogo que ya existe. Desactivar no borra
-- nada (ni progreso, ni tareas, ni historial): sólo deja de ofrecerse a los
-- alumnos de ese colegio.
--
-- Reversión:
--   DROP TABLE "institucion_temas";


CREATE TABLE "institucion_temas" (
    "institucionId"    TEXT NOT NULL,
    "nodoId"           TEXT NOT NULL,
    "activo"           BOOLEAN NOT NULL,
    "actualizadoPorId" TEXT,
    "actualizadoEn"    TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "institucion_temas_pkey" PRIMARY KEY ("institucionId", "nodoId")
);

CREATE INDEX "institucion_temas_nodoId_idx" ON "institucion_temas"("nodoId");

ALTER TABLE "institucion_temas" ADD CONSTRAINT "institucion_temas_institucionId_fkey"
  FOREIGN KEY ("institucionId") REFERENCES "instituciones"("id") ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE "institucion_temas" ADD CONSTRAINT "institucion_temas_nodoId_fkey"
  FOREIGN KEY ("nodoId") REFERENCES "nodos_conocimiento"("id") ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE "institucion_temas" ADD CONSTRAINT "institucion_temas_actualizadoPorId_fkey"
  FOREIGN KEY ("actualizadoPorId") REFERENCES "usuarios"("id") ON DELETE SET NULL ON UPDATE CASCADE;

ALTER TABLE "institucion_temas" ENABLE ROW LEVEL SECURITY;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    EXECUTE 'REVOKE ALL ON TABLE "institucion_temas" FROM anon';
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    EXECUTE 'REVOKE ALL ON TABLE "institucion_temas" FROM authenticated';
  END IF;
END $$;

