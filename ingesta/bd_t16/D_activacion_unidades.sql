-- ═══════════════════════════════════════════════════════════════════════════
-- T16 · PROPUESTA D — el Director activa/desactiva unidades (IC §C «Roles»).
-- BORRADOR NO APLICADO. Tabla nueva; no toca ninguna tabla existente.
-- Sin fila = el tema está ACTIVO (el cliente: «un tema nuevo nace activo»).
-- Desactivar NO borra progreso ni tareas: sólo lo oculta a los alumnos del
-- colegio desde ese momento.
-- ═══════════════════════════════════════════════════════════════════════════

CREATE TABLE "institucion_temas" (
    "institucionId"    TEXT NOT NULL,
    "nodoId"           TEXT NOT NULL,
    "activo"           BOOLEAN NOT NULL,
    "actualizadoPorId" TEXT,
    "actualizadoEn"    TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "institucion_temas_pkey" PRIMARY KEY ("institucionId", "nodoId")
);

CREATE INDEX "institucion_temas_nodoId_idx" ON "institucion_temas"("nodoId");

-- Si se borra el colegio o el tema, su preferencia ya no significa nada.
ALTER TABLE "institucion_temas" ADD CONSTRAINT "institucion_temas_institucionId_fkey"
  FOREIGN KEY ("institucionId") REFERENCES "instituciones"("id") ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE "institucion_temas" ADD CONSTRAINT "institucion_temas_nodoId_fkey"
  FOREIGN KEY ("nodoId") REFERENCES "nodos_conocimiento"("id") ON DELETE CASCADE ON UPDATE CASCADE;
ALTER TABLE "institucion_temas" ADD CONSTRAINT "institucion_temas_actualizadoPorId_fkey"
  FOREIGN KEY ("actualizadoPorId") REFERENCES "usuarios"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- Mismo criterio que las tablas del importador (bd_t5/A §7): denegado por
-- defecto a los roles de la API de Supabase; la app entra como propietaria.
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

-- Reversión: DROP TABLE "institucion_temas";
