"use client";

import { useState } from "react";
import { Pencil } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

/**
 * El nombre de un aula con un lápiz para renombrarla en la misma fila (pedido
 * del cliente, 21-12-2026: «debe permitir editar el nombre del aula»). Lo usan
 * el panel del gestor y /admin/aulas. Intro guarda, Escape cancela.
 */
export function NombreAulaEditable({
  nombre,
  deshabilitado = false,
  guardar,
}: {
  nombre: string;
  deshabilitado?: boolean;
  guardar: (nuevo: string) => void;
}) {
  const [editando, setEditando] = useState(false);
  const [valor, setValor] = useState(nombre);
  const limpio = valor.trim();
  const valido = limpio.length >= 1 && limpio.length <= 120;

  const confirmar = () => {
    if (!valido) return;
    setEditando(false);
    if (limpio !== nombre) guardar(limpio);
  };

  if (!editando) {
    return (
      <span className="inline-flex items-center gap-1">
        <span className="font-medium">{nombre}</span>
        <button
          type="button"
          className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground disabled:opacity-40"
          aria-label={`Renombrar ${nombre}`}
          title="Renombrar"
          disabled={deshabilitado}
          data-testid="renombrar-aula"
          onClick={() => {
            setValor(nombre);
            setEditando(true);
          }}
        >
          <Pencil className="h-3.5 w-3.5" />
        </button>
      </span>
    );
  }

  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      <Input
        autoFocus
        aria-label="Nuevo nombre del aula"
        className="h-8 w-52"
        maxLength={120}
        value={valor}
        data-testid="nombre-aula-nuevo"
        onChange={(e) => setValor(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") confirmar();
          if (e.key === "Escape") setEditando(false);
        }}
      />
      <Button type="button" size="sm" className="h-8" disabled={!valido} onClick={confirmar} data-testid="guardar-nombre-aula">
        Guardar
      </Button>
      <Button type="button" size="sm" variant="ghost" className="h-8" onClick={() => setEditando(false)}>
        Cancelar
      </Button>
    </span>
  );
}
