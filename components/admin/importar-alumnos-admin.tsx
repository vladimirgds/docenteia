"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { ImportarAlumnos, type Aviso } from "@/components/alumnos/importar-alumnos";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

/**
 * Carga masiva de alumnos desde el panel del administrador (pedido del
 * cliente, 21-12-2026). Trabaja sobre el colegio ACTIVO: sin colegio elegido
 * no se sabe a qué colegio van los alumnos ni qué tope `max_alumnos` aplica,
 * así que se pide elegirlo primero. Mismas reglas que la del gestor.
 */
export function ImportarAlumnosAdmin({
  colegio,
  aulasActivas,
}: {
  colegio: { id: string; nombre: string } | null;
  aulasActivas: { id: string; nombre: string }[];
}) {
  const router = useRouter();
  const [aviso, setAviso] = useState<Aviso>(null);

  if (!colegio || aulasActivas.length === 0) {
    return (
      <Card data-testid="importar-alumnos-admin-aviso">
        <CardHeader>
          <CardTitle className="text-base">Importar alumnos (Excel o CSV)</CardTitle>
          <CardDescription>
            {!colegio ? (
              <>
                Para cargar alumnos en bloque, elige primero el colegio (arriba, «Elegir un colegio», o desde{" "}
                <Link href="/admin/colegios" className="underline">Colegios</Link>). Los alumnos se matriculan en las aulas de ese colegio
                y se respeta su máximo de alumnos.
              </>
            ) : (
              <>{colegio.nombre} aún no tiene aulas activas. Crea primero un aula aquí abajo y luego importa los alumnos.</>
            )}
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <div className="space-y-3" data-testid="importar-alumnos-admin">
      {aviso && (
        <p
          role="status"
          className={cn(
            "rounded-md border px-3 py-2 text-sm",
            aviso.tono === "ok" ? "border-emerald-300 bg-emerald-50 text-emerald-800" : "border-red-300 bg-red-50 text-red-800",
          )}
        >
          {aviso.texto}
        </p>
      )}
      <ImportarAlumnos
        ruta="/api/admin/importar-alumnos"
        extra={{ institucionId: colegio.id }}
        aulasActivas={aulasActivas}
        setAviso={setAviso}
        recargar={() => router.refresh()}
      />
    </div>
  );
}
