"use client";

import { useEffect, useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

/**
 * Confirmación explícita antes de eliminar (pedido de Virrey, 18-12-2026:
 * «con confirmación explícita… evitando borrados accidentales»).
 *
 * No basta un clic: hay que ESCRIBIR un dato que identifica lo que se borra
 * (el correo de la cuenta, el código del aula). El servidor vuelve a exigir
 * ese mismo dato, así que la protección no depende sólo de esta pantalla.
 *
 * Si lo que se quiere borrar tiene historial, `bloqueo` explica por qué no se
 * elimina y `alternativa` ofrece la baja (suspender / desactivar), que lo
 * conserva.
 */
export interface PropsConfirmarEliminacion {
  titulo: string;
  /** Qué pasará (o por qué no se puede), ya redactado. `null` mientras carga. */
  detalle: ReactNode | null;
  /** El texto que hay que escribir para habilitar «Eliminar». */
  textoEsperado: string;
  etiquetaCampo: string;
  /** Motivo por el que NO se puede eliminar (historial); oculta el campo. */
  bloqueo?: string | null;
  alternativa?: { etiqueta: string; onClick: () => void } | null;
  ocupado: boolean;
  error?: string | null;
  onEliminar: (confirmacion: string) => void;
  onCerrar: () => void;
}

export function ConfirmarEliminacion({
  titulo,
  detalle,
  textoEsperado,
  etiquetaCampo,
  bloqueo,
  alternativa,
  ocupado,
  error,
  onEliminar,
  onCerrar,
}: PropsConfirmarEliminacion) {
  const [escrito, setEscrito] = useState("");
  const coincide = escrito.trim().toLowerCase() === textoEsperado.trim().toLowerCase();

  useEffect(() => {
    const alPulsar = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !ocupado) onCerrar();
    };
    window.addEventListener("keydown", alPulsar);
    return () => window.removeEventListener("keydown", alPulsar);
  }, [ocupado, onCerrar]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={() => !ocupado && onCerrar()}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="titulo-confirmar-eliminacion"
        data-testid="confirmar-eliminacion"
        className="w-full max-w-lg space-y-4 rounded-lg border bg-background p-5 shadow-lg"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 id="titulo-confirmar-eliminacion" className="text-lg font-semibold">
          {titulo}
        </h2>

        <div className="space-y-2 text-sm">
          {detalle ?? <p className="text-muted-foreground">Comprobando qué se vería afectado…</p>}
        </div>

        {detalle !== null && bloqueo && (
          <p className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900" data-testid="bloqueo-eliminacion">
            {bloqueo}
          </p>
        )}

        {detalle !== null && !bloqueo && (
          <div className="space-y-1.5">
            <Label htmlFor="confirmacion-eliminar">{etiquetaCampo}</Label>
            <Input
              id="confirmacion-eliminar"
              autoComplete="off"
              autoFocus
              value={escrito}
              placeholder={textoEsperado}
              onChange={(e) => setEscrito(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && coincide && !ocupado) onEliminar(escrito);
              }}
            />
          </div>
        )}

        {error && (
          <p className="text-sm text-destructive" role="alert">
            {error}
          </p>
        )}

        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={onCerrar} disabled={ocupado}>
            Cancelar
          </Button>
          {detalle !== null && bloqueo && alternativa && (
            <Button onClick={alternativa.onClick} disabled={ocupado} data-testid="alternativa-eliminacion">
              {alternativa.etiqueta}
            </Button>
          )}
          {detalle !== null && !bloqueo && (
            <Button
              variant="destructive"
              disabled={!coincide || ocupado}
              onClick={() => onEliminar(escrito)}
              data-testid="confirmar-eliminar"
            >
              {ocupado ? "Eliminando…" : "Eliminar definitivamente"}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
