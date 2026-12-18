"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { pedir } from "@/lib/docente/cliente";
import {
  CONTRASTE_MINIMO_AA,
  type PaletaMarca,
  coloresDominantes,
  contraste,
  normalizarHex,
  problemaDePaleta,
  proponerPaletas,
  superficieSuave,
} from "@/lib/marca/paleta";

/**
 * Colores de marca del colegio (bloque C, T22; IC §D «Smart Auto-Branding»).
 *
 * 1. «Sacar colores del logo»: lee el logo en un lienzo, toma sus colores
 *    dominantes y propone 2 paletas que ya cumplen WCAG AA.
 * 2. Vista previa de cada una (cabecera, botón, enlace y tarjeta).
 * 3. Se puede retocar cada color a mano; el contraste se muestra al momento.
 * 4. «Guardar»: el servidor vuelve a validar el contraste antes de aplicarla.
 */
export function EditorMarca({
  colegio,
  alGuardar,
}: {
  colegio: { id: string; nombre: string; logoUrl: string | null } & Partial<Record<keyof PaletaMarca, string | null>>;
  alGuardar?: (aviso: { tono: "ok" | "mal"; texto: string }) => void | Promise<void>;
}) {
  const router = useRouter();
  const inicial: PaletaMarca | null =
    colegio.colorPrimario && colegio.colorSecundario && colegio.colorSuperficieSuave
      ? { colorPrimario: colegio.colorPrimario, colorSecundario: colegio.colorSecundario, colorSuperficieSuave: colegio.colorSuperficieSuave }
      : null;
  const [paleta, setPaleta] = useState<PaletaMarca>(
    inicial ?? { colorPrimario: "#2563EB", colorSecundario: "#1E3A8A", colorSuperficieSuave: "#F1F5FE" },
  );
  const [propuestas, setPropuestas] = useState<PaletaMarca[]>([]);
  const [mensaje, setMensaje] = useState<{ tono: "ok" | "mal"; texto: string } | null>(null);
  const [ocupado, setOcupado] = useState(false);

  const avisar = async (a: { tono: "ok" | "mal"; texto: string }) => {
    setMensaje(a);
    await alGuardar?.(a);
  };

  const sacarDelLogo = async () => {
    if (!colegio.logoUrl) return setMensaje({ tono: "mal", texto: "El colegio todavía no tiene logo: súbelo primero o elige los colores a mano." });
    setOcupado(true);
    try {
      const img = new Image();
      img.crossOrigin = "anonymous";
      await new Promise<void>((ok, mal) => {
        img.onload = () => ok();
        img.onerror = () => mal(new Error("no se pudo leer el logo"));
        img.src = colegio.logoUrl!;
      });
      const lado = 96;
      const lienzo = document.createElement("canvas");
      lienzo.width = lado;
      lienzo.height = lado;
      const ctx = lienzo.getContext("2d", { willReadFrequently: true });
      if (!ctx) throw new Error("el navegador no permite leer la imagen");
      ctx.drawImage(img, 0, 0, lado, lado);
      const dominantes = coloresDominantes(ctx.getImageData(0, 0, lado, lado).data);
      const opciones = proponerPaletas(dominantes);
      if (opciones.length === 0) {
        setMensaje({ tono: "mal", texto: "El logo es casi todo blanco o transparente: elige los colores a mano." });
      } else {
        setPropuestas(opciones);
        setPaleta(opciones[0]);
        setMensaje({ tono: "ok", texto: `Te propongo ${opciones.length === 1 ? "una paleta" : "dos paletas"} sacadas del logo. Elige una y guárdala.` });
      }
    } catch {
      setMensaje({ tono: "mal", texto: "No se pudo leer el logo para sacar sus colores. Elige los colores a mano." });
    } finally {
      setOcupado(false);
    }
  };

  const guardar = async (valores: PaletaMarca | null) => {
    setOcupado(true);
    const r = await pedir(`/api/instituciones/${colegio.id}/marca`, {
      metodo: "PUT",
      cuerpo: valores ?? { colorPrimario: null, colorSecundario: null, colorSuperficieSuave: null },
    });
    setOcupado(false);
    if (!r.ok) return avisar({ tono: "mal", texto: r.error });
    await avisar({
      tono: "ok",
      texto: valores ? `Colores de ${colegio.nombre} guardados.` : `${colegio.nombre} vuelve a los colores de la plataforma.`,
    });
    router.refresh();
  };

  const problema = problemaDePaleta(paleta);
  const cambiarColor = (campo: keyof PaletaMarca, valor: string) => {
    const hex = normalizarHex(valor);
    if (!hex) return;
    setPaleta((p) => ({
      ...p,
      [campo]: hex,
      // El fondo suave sigue al primario mientras no se toque a mano.
      ...(campo === "colorPrimario" && p.colorSuperficieSuave === superficieSuave(p.colorPrimario) ? { colorSuperficieSuave: superficieSuave(hex) } : {}),
    }));
  };

  return (
    <div className="space-y-4" data-testid="editor-marca">
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="outline" size="sm" onClick={() => void sacarDelLogo()} disabled={ocupado} data-testid="sacar-colores-logo">
          Sacar colores del logo
        </Button>
        {inicial && (
          <Button type="button" variant="ghost" size="sm" onClick={() => void guardar(null)} disabled={ocupado} data-testid="quitar-marca">
            Volver a los colores de la plataforma
          </Button>
        )}
      </div>

      {propuestas.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2">
          {propuestas.map((p, i) => (
            <button
              key={i}
              type="button"
              onClick={() => setPaleta(p)}
              className={`rounded-md border p-2 text-left text-xs ${p.colorPrimario === paleta.colorPrimario && p.colorSecundario === paleta.colorSecundario ? "ring-2 ring-ring" : ""}`}
              data-testid="propuesta-marca"
            >
              <span className="mb-1 block font-medium">Opción {i + 1}</span>
              <VistaPrevia paleta={p} nombre={colegio.nombre} />
            </button>
          ))}
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-3">
        {(
          [
            ["colorPrimario", "Principal (botones y enlaces)", "#FFFFFF"],
            ["colorSecundario", "Secundario (títulos y detalles)", "#FFFFFF"],
            ["colorSuperficieSuave", "Fondo suave (barras y tarjetas)", null],
          ] as const
        ).map(([campo, etiqueta, contra]) => {
          const valor = paleta[campo];
          const ratio = contra ? contraste(valor, contra) : contraste(paleta.colorPrimario, valor);
          return (
            <div key={campo} className="space-y-1.5">
              <Label htmlFor={`marca-${campo}`}>{etiqueta}</Label>
              <div className="flex items-center gap-2">
                <input
                  type="color"
                  aria-label={etiqueta}
                  value={valor.toLowerCase()}
                  onChange={(e) => cambiarColor(campo, e.target.value)}
                  className="h-9 w-10 cursor-pointer rounded border"
                />
                <Input id={`marca-${campo}`} value={valor} onChange={(e) => cambiarColor(campo, e.target.value)} className="h-9 font-mono text-xs" maxLength={7} />
              </div>
              <p className={`text-xs ${ratio >= CONTRASTE_MINIMO_AA ? "text-muted-foreground" : "font-medium text-destructive"}`}>
                Contraste {ratio.toFixed(1)}:1 {ratio >= CONTRASTE_MINIMO_AA ? "· se lee bien" : `· mínimo ${CONTRASTE_MINIMO_AA}:1`}
              </p>
            </div>
          );
        })}
      </div>

      <div>
        <p className="mb-1 text-xs font-medium text-muted-foreground">Vista previa</p>
        <VistaPrevia paleta={paleta} nombre={colegio.nombre} />
      </div>

      {problema && <p className="text-sm text-destructive">{problema}</p>}
      {mensaje && (
        <p className={`text-sm ${mensaje.tono === "ok" ? "text-emerald-700" : "text-destructive"}`} data-testid="aviso-marca">
          {mensaje.texto}
        </p>
      )}
      <Button type="button" onClick={() => void guardar(paleta)} disabled={ocupado || problema !== null} data-testid="guardar-marca">
        Guardar colores
      </Button>
    </div>
  );
}

function VistaPrevia({ paleta, nombre }: { paleta: PaletaMarca; nombre: string }) {
  return (
    <span className="block overflow-hidden rounded-md border bg-white text-xs text-slate-900">
      <span className="flex items-center justify-between px-3 py-2" style={{ borderBottom: `3px solid ${paleta.colorPrimario}` }}>
        <span className="font-semibold" style={{ color: paleta.colorSecundario }}>
          {nombre}
        </span>
        <span className="underline" style={{ color: paleta.colorPrimario }}>
          Ayuda
        </span>
      </span>
      <span className="block space-y-2 p-3" style={{ background: paleta.colorSuperficieSuave }}>
        <span className="block" style={{ color: paleta.colorSecundario }}>
          Tema: Ecuaciones lineales
        </span>
        <span className="inline-block rounded px-3 py-1 font-medium text-white" style={{ background: paleta.colorPrimario }}>
          Empezar
        </span>
      </span>
    </span>
  );
}
