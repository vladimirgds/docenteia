"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { pedir } from "@/lib/docente/cliente";

/**
 * Copy-on-Write (bloque E, T22; IC §C): la marca «Versión de tu colegio» de un
 * ejercicio, ejemplo o guion de tema adaptado por el colegio, con el botón
 * «Restaurar versión original» y, si el catálogo corrigió el original después
 * (decisión E-1), el aviso «Hay una versión nueva del original».
 */
export function VersionColegio({
  tipo,
  id,
  originalActualizado,
  alRestaurar,
}: {
  tipo: "ejercicio" | "procedimiento" | "tema";
  id: string;
  originalActualizado?: boolean;
  alRestaurar?: () => void | Promise<void>;
}) {
  const router = useRouter();
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const restaurar = async () => {
    if (!window.confirm("¿Volver a la versión original del catálogo? Tu versión del colegio se archiva (no se borra) y tus alumnos verán el original.")) return;
    setOcupado(true);
    const r = await pedir("/api/docente/restaurar-original", { metodo: "POST", cuerpo: { tipo, id } });
    setOcupado(false);
    if (!r.ok) return setError(r.error);
    await alRestaurar?.();
    router.refresh();
  };

  return (
    <span className="mt-1 flex flex-wrap items-center gap-2 text-xs" data-testid="version-colegio">
      <Badge variant="contorno" className="border-primary/40 text-primary">
        Versión de tu colegio
      </Badge>
      {originalActualizado && (
        <span className="font-medium text-amber-700" data-testid="original-actualizado">
          Hay una versión nueva del original
        </span>
      )}
      <button type="button" className="text-primary hover:underline disabled:opacity-50" onClick={() => void restaurar()} disabled={ocupado} data-testid="restaurar-original">
        Restaurar versión original
      </button>
      {error && <span className="text-destructive">{error}</span>}
    </span>
  );
}
