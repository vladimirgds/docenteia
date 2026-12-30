"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { LogoColegio } from "@/components/logo-colegio";
import { Button } from "@/components/ui/button";
import { pedir } from "@/lib/docente/cliente";

export interface ColegioActivoVista {
  id: string;
  nombre: string;
  logoUrl: string | null;
}

/**
 * Debajo de las pestañas del panel: qué colegio se está viendo. Con uno
 * elegido, todo lo que muestra el panel es sólo de ese colegio; sin ninguno,
 * se ve la plataforma entera y se invita a elegir uno.
 */
export function BarraColegioActivo({ colegio }: { colegio: ColegioActivoVista | null }) {
  const router = useRouter();
  const [saliendo, setSaliendo] = useState(false);

  const verTodos = async () => {
    setSaliendo(true);
    await pedir("/api/admin/colegio-activo", { metodo: "DELETE" });
    setSaliendo(false);
    router.refresh();
  };

  if (!colegio) {
    return (
      <div className="border-b" data-testid="barra-colegio-activo" data-colegio="">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-6 py-2 text-sm text-muted-foreground">
          <span>Estás viendo todos los colegios.</span>
          <Link href="/admin/colegios" className="font-medium text-primary hover:underline">
            Elegir un colegio
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="border-b bg-primary/5" data-testid="barra-colegio-activo" data-colegio={colegio.id}>
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-2">
        <div className="flex min-w-0 items-center gap-3">
          <LogoColegio url={colegio.logoUrl} nombre={colegio.nombre} className="h-8 w-8" />
          <div className="min-w-0 leading-tight">
            <p className="truncate text-sm font-semibold">{colegio.nombre}</p>
            <p className="text-xs text-muted-foreground">Todo lo que ves en el panel es sólo de este colegio.</p>
          </div>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="outline" size="sm">
            <Link href="/admin/colegios">Cambiar colegio</Link>
          </Button>
          <Button variant="ghost" size="sm" onClick={() => void verTodos()} disabled={saliendo} data-testid="ver-todos-colegios">
            Ver todos los colegios
          </Button>
        </div>
      </div>
    </div>
  );
}
