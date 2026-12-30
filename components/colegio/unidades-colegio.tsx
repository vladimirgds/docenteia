"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { pedir } from "@/lib/docente/cliente";
import type { UnidadVista } from "@/lib/colegio/unidades-servidor";

/**
 * Activar o desactivar unidades del colegio (bloque D, T22). Cada interruptor
 * guarda al momento. Un tema desactivado oculta también sus subtemas a los
 * alumnos, así que sus interruptores quedan deshabilitados mientras tanto.
 */
export function UnidadesColegio({ inicial }: { inicial: UnidadVista[] }) {
  const [unidades, setUnidades] = useState(inicial);
  const [guardando, setGuardando] = useState<string | null>(null);
  const [aviso, setAviso] = useState<{ tono: "ok" | "mal"; texto: string } | null>(null);

  const cambiar = async (id: string, activo: boolean) => {
    setGuardando(id);
    const r = await pedir<{ titulo: string }>("/api/director/unidades", { metodo: "PUT", cuerpo: { nodoId: id, activo } });
    setGuardando(null);
    if (!r.ok) return setAviso({ tono: "mal", texto: r.error });
    setUnidades((us) =>
      us.map((u) => (u.id === id ? { ...u, activo } : { ...u, subtemas: u.subtemas.map((s) => (s.id === id ? { ...s, activo } : s)) })),
    );
    setAviso({ tono: "ok", texto: `«${r.datos.titulo}» ${activo ? "vuelve a estar disponible" : "ya no se ofrece"} para los alumnos del colegio.` });
  };

  if (unidades.length === 0) return <p className="text-sm text-muted-foreground">Todavía no hay temas publicados.</p>;

  return (
    <div className="space-y-3" data-testid="unidades-colegio">
      {aviso && (
        <p role="status" data-testid="aviso-unidades" className={`text-sm ${aviso.tono === "ok" ? "text-emerald-700" : "text-destructive"}`}>
          {aviso.texto}
        </p>
      )}
      <ul className="divide-y rounded-md border">
        {unidades.map((u) => (
          <li key={u.id} className="space-y-2 p-3" data-testid="unidad" data-activa={u.activo}>
            <Interruptor
              etiqueta={u.titulo}
              activo={u.activo}
              deshabilitado={guardando !== null}
              alCambiar={(v) => void cambiar(u.id, v)}
              extra={u.propio ? <Badge variant="contorno" className="text-[0.65rem]">propio del colegio</Badge> : null}
            />
            {u.subtemas.length > 0 && (
              <ul className="ml-6 space-y-1.5">
                {u.subtemas.map((s) => (
                  <li key={s.id}>
                    <Interruptor
                      etiqueta={s.titulo}
                      activo={s.activo && u.activo}
                      deshabilitado={guardando !== null || !u.activo}
                      alCambiar={(v) => void cambiar(s.id, v)}
                      pequeno
                    />
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Interruptor({
  etiqueta,
  activo,
  deshabilitado,
  alCambiar,
  extra,
  pequeno,
}: {
  etiqueta: string;
  activo: boolean;
  deshabilitado: boolean;
  alCambiar: (activo: boolean) => void;
  extra?: React.ReactNode;
  pequeno?: boolean;
}) {
  return (
    <label className={`flex cursor-pointer items-center justify-between gap-3 ${pequeno ? "text-sm" : "font-medium"} ${deshabilitado ? "cursor-not-allowed opacity-70" : ""}`}>
      <span className={`flex items-center gap-2 ${activo ? "" : "text-muted-foreground line-through"}`}>
        {etiqueta} {extra}
      </span>
      <span className="flex items-center gap-2 text-xs text-muted-foreground">
        {activo ? "Activo" : "Desactivado"}
        <input
          type="checkbox"
          role="switch"
          aria-label={`${etiqueta}: ${activo ? "activo" : "desactivado"}`}
          checked={activo}
          disabled={deshabilitado}
          onChange={(e) => alCambiar(e.target.checked)}
          className="h-4 w-8 cursor-pointer accent-[hsl(var(--primary))]"
          data-testid="interruptor-unidad"
        />
      </span>
    </label>
  );
}
