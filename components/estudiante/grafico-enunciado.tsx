import { cn } from "@/lib/utils";

/** Lo que entrega `graficoParaMostrar` (lib/graficos/svg-servidor.ts). */
export interface GraficoVista {
  src: string;
  alt: string;
}

/**
 * T16: el gráfico vectorial (`grafico_svg`) de un ejercicio o procedimiento.
 *
 * SIEMPRE como `<img>` con una URL `data:` que el SERVIDOR ya volvió a
 * comprobar: nunca `dangerouslySetInnerHTML`, ni `<object>`, ni `<iframe>`. En un
 * `<img>` el navegador no ejecuta nada del SVG.
 */
export function GraficoEnunciado({ grafico, compacto = false, className }: { grafico: GraficoVista | null | undefined; compacto?: boolean; className?: string }) {
  if (!grafico || !grafico.src.startsWith("data:image/svg+xml;base64,")) return null;
  return (
    <figure className={cn("overflow-hidden rounded-md border bg-white p-2", className)} data-testid="grafico-enunciado">
      {/* eslint-disable-next-line @next/next/no-img-element -- SVG en línea (data:), sin optimizar */}
      <img src={grafico.src} alt={grafico.alt} className={cn("mx-auto w-full object-contain", compacto ? "max-h-40" : "max-h-80")} />
    </figure>
  );
}
