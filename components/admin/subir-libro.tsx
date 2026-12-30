"use client";

import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import { Math as Formula } from "@/components/math";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { sustituir } from "@/lib/docente/parametros";
import { cn } from "@/lib/utils";

/**
 * «Subir libro (PDF)» (T23). Todo el trabajo pesado lo hace el servicio de
 * ingesta; esta pantalla sólo lo orquesta, página a página, y muestra el
 * borrador para que una persona lo revise:
 *
 *   1. Pide un ticket de 15 min a la aplicación (sólo SUPERADMIN).
 *   2. Envía el PDF al servicio UNA vez y recibe sólo las páginas del capítulo.
 *   3. Lee cada página con el modelo (una llamada por página: cada una cabe
 *      holgada en el tiempo máximo del servicio).
 *   4. Pide el ensamblado del capítulo (contrato v2.2), que el servicio valida
 *      con SymPy, KaTeX y el catálogo CNEB.
 *   5. Muestra pizarra y voz por separado y los marcadores de revisión humana.
 *      Sólo con todo revisado se puede pasar a la vista previa de importación,
 *      que vuelve a validar el paquete completo antes de escribir nada.
 *
 * Nada se guarda en la base de datos desde aquí.
 */

const RAMAS = ["Álgebra", "Aritmética", "Geometría", "Trigonometría"] as const;
const GRADOS = ["1.º Grado", "2.º Grado", "3.º Grado", "4.º Grado", "5.º Grado"] as const;
const MAX_PAGINAS = 12;
const MAX_BYTES_PDF = 80 * 1024 * 1024;
export const CLAVE_BORRADOR = "mentoria:borrador-capitulo";

type Estado = "pendiente" | "en_curso" | "hecho" | "error";

interface Paso {
  id: string;
  texto: string;
  estado: Estado;
  detalle?: string;
}

interface Uso {
  entrada: number;
  salida: number;
  razonamiento: number;
  total: number;
}

interface PaginaLeida {
  pagina: number;
  modelo: string;
  uso: Uso;
  segundos?: number;
  avisos: string[];
  contenido: Record<string, unknown> | null;
}

interface Marca {
  pendiente: boolean;
  motivos: string[];
}

type Item = Record<string, unknown> & { revision_humana?: Marca };

interface Paquete {
  metadata_catalogo: Record<string, unknown>;
  unidad: Item & { tema: string; introduccion?: string };
  metodos: Item[];
  procedimientos: Item[];
  ejercicios: Item[];
}

interface Borrador {
  version: string;
  paquete: Paquete;
  revision: { ruta: string; motivos: string[] }[];
  descartes: { pagina: number; que: string; motivo: string; detalle?: string }[];
  resumen: {
    paginas: number[];
    metodos: number;
    procedimientos: number;
    procedimientos_con_ahora_tu: number;
    ejercicios: number;
    ejercicios_por_nivel: Record<string, number>;
    plantillas: number;
    ejercicios_con_3_pistas: number;
    pendientes_de_revision: number;
    descartes: number;
  };
  informe: {
    ok: boolean;
    resumen: { errores: number; advertencias: number; verificaciones_matematicas?: number; combinaciones_verificadas?: number };
    hallazgos: { severidad: string; codigo: string; ruta: string; mensaje: string }[];
  } | null;
}

/**
 * Google rechazó la clave de Gemini del servicio de ingesta (HTTP 401/403).
 * No es un fallo del PDF ni del permiso de esta pantalla: hay que revisar
 * GEMINI_API_KEY en el servicio. `motivo` es el código que dio Google.
 */
function textoClaveRechazada(motivo: unknown): string {
  const causas: Record<string, string> = {
    API_KEY_INVALID: "la clave no es válida (puede haberse borrado, cambiado o copiado incompleta)",
    CLAVE_FILTRADA: "Google bloqueó la clave porque la detectó publicada; hay que crear una nueva",
    SERVICE_DISABLED: "la «Generative Language API» no está activada en el proyecto de Google de esa clave",
    API_KEY_SERVICE_BLOCKED: "la clave tiene restricciones que no permiten usar la API de Gemini",
    API_KEY_IP_ADDRESS_BLOCKED: "la clave sólo admite ciertas IP y la del servicio no está entre ellas",
    API_KEY_HTTP_REFERRER_BLOCKED: "la clave sólo admite ciertos sitios web; un servidor no envía sitio web",
    PERMISSION_DENIED: "la clave no tiene permiso para este modelo",
  };
  const m = typeof motivo === "string" ? motivo : "";
  const causa = causas[m] ?? (m ? `motivo de Google: ${m}` : "Google no indicó el motivo");
  return `Google rechazó la clave de Gemini del servicio de ingesta (${causa}). Revisa GEMINI_API_KEY en el servicio y vuelve a procesar.`;
}

async function errorDe(r: Response): Promise<string> {
  const cuerpo = await r.json().catch(() => null);
  const codigo = cuerpo?.error ? String(cuerpo.error) : `HTTP ${r.status}`;
  if (codigo === "modelo" && cuerpo?.codigo === "no_autorizado") return textoClaveRechazada(cuerpo?.motivo);
  const textos: Record<string, string> = {
    piloto_deshabilitado: "La lectura con IA está apagada en el servicio (INGESTA_PILOTO_HABILITADO).",
    no_autorizado: "El permiso caducó. Vuelve a pulsar «Procesar capítulo».",
    tope_diario: "Se alcanzó el tope diario de páginas del servicio. Inténtalo mañana o súbelo en el servicio.",
    paginas_no_validas: `Revisa las páginas: máximo ${MAX_PAGINAS} por capítulo y dentro del libro.`,
    cuerpo_no_valido: cuerpo?.detalle ? `El PDF no es válido: ${cuerpo.detalle}.` : "El PDF no es válido.",
    entrada_demasiado_grande: "El archivo es demasiado grande para el servicio.",
    modelo: `El modelo no respondió (${cuerpo?.codigo ?? "error"}).`,
    catalogo_no_configurado: "El servicio no tiene el catálogo CNEB configurado.",
  };
  return textos[codigo] ?? (typeof cuerpo?.error === "string" && cuerpo.error.includes(" ") ? cuerpo.error : `Error del servicio: ${codigo}.`);
}

function descargar(nombre: string, datos: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(datos, null, 2)], { type: "application/json" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = nombre;
  a.click();
  URL.revokeObjectURL(url);
}

function itemEn(paquete: Paquete, ruta: string): Item | null {
  if (ruta === "$.unidad") return paquete.unidad;
  const m = /^\$\.(metodos|procedimientos|ejercicios)\[(\d+)\]$/.exec(ruta);
  if (!m) return null;
  return (paquete[m[1] as "metodos" | "procedimientos" | "ejercicios"][Number(m[2])] as Item) ?? null;
}

function nombreDe(ruta: string, paquete: Paquete): string {
  if (ruta === "$.unidad") return "Tema e introducción";
  const m = /^\$\.(metodos|procedimientos|ejercicios)\[(\d+)\]$/.exec(ruta);
  if (!m) return ruta;
  const n = Number(m[2]) + 1;
  const item = itemEn(paquete, ruta);
  if (m[1] === "metodos") return `Método ${n}: ${String(item?.titulo ?? "")}`;
  if (m[1] === "procedimientos") return `Procedimiento ${n}: ${String(item?.titulo ?? "")}`;
  return `Ejercicio ${n}${item?.es_plantilla ? " (plantilla)" : ""} · ${String(item?.dificultad ?? "")}`;
}

/** «SEC-1-ALG-CAP82-V2_2» con el número de capítulo que dice el campo ahora. */
function codigoConCapitulo(codigo: string, numero: number): string {
  return Number.isInteger(numero) && numero >= 1 && numero <= 99
    ? codigo.replace(/-CAP\d{1,2}-/, `-CAP${String(numero).padStart(2, "0")}-`)
    : codigo;
}

interface GrupoDescarte {
  que: string;
  motivo: string;
  paginas: number[];
  detalles: string[];
  total: number;
}

/** Las líneas iguales (mismo qué y mismo motivo) se agrupan, con sus páginas y el ítem exacto de cada una. */
function agruparDescartes(descartes: Borrador["descartes"]): GrupoDescarte[] {
  const grupos = new Map<string, GrupoDescarte>();
  for (const d of descartes) {
    const clave = `${d.que}|${d.motivo}`;
    const g = grupos.get(clave) ?? { que: d.que, motivo: d.motivo, paginas: [], detalles: [], total: 0 };
    g.total++;
    if (d.pagina && !g.paginas.includes(d.pagina)) g.paginas.push(d.pagina);
    if (d.detalle) g.detalles.push(d.detalle);
    grupos.set(clave, g);
  }
  return [...grupos.values()];
}

/** Una plantilla con sus primeros valores puestos, para comprobar el reemplazo. */
function ejemploDePlantilla(enunciado: string, variables: Record<string, number[]>): { katex: string; valores: string } {
  const valores = Object.fromEntries(Object.entries(variables).map(([k, v]) => [k, v[Math.floor((v.length - 1) / 2)]]));
  return {
    katex: sustituir(enunciado, valores, { limpiar: false }),
    valores: Object.entries(valores).map(([k, v]) => `${k} = ${v}`).join(", "),
  };
}

/**
 * Una línea de la estructura mínima. `recomendado`: es una meta de calidad del
 * IC (D5, advertencia), no impide importar → ⚠ en ámbar, no ✗ en rojo (Kim,
 * 29-12-2026: «sigue marcado con ✗ pese a que el capítulo figura como válido»).
 */
function Marca({ ok, recomendado = false, children }: { ok: boolean; recomendado?: boolean; children: React.ReactNode }) {
  const aviso = !ok && recomendado;
  return (
    <li className="flex items-start gap-2" data-marca={ok ? "ok" : aviso ? "aviso" : "error"}>
      <span className={cn("mt-0.5 inline-block w-4 text-center font-bold",
        ok ? "text-emerald-700" : aviso ? "text-amber-600" : "text-red-700")} aria-hidden>
        {ok ? "✓" : aviso ? "⚠" : "✗"}
      </span>
      <span>
        {children}
        {aviso && <span className="text-xs text-muted-foreground"> · recomendado por el IC; no impide importar</span>}
      </span>
    </li>
  );
}

function PizarraYVoz({ pizarra, voz, etiqueta }: { pizarra: string; voz: string; etiqueta?: string }) {
  return (
    <div className="grid gap-2 border-t py-2 text-sm md:grid-cols-2" data-testid="pizarra-voz">
      <div>
        {etiqueta && <div className="text-xs text-muted-foreground">{etiqueta}</div>}
        <div className="overflow-x-auto rounded bg-muted/40 px-2 py-1" data-testid="pizarra">
          <Formula expresion={pizarra} />
        </div>
      </div>
      <div className="text-muted-foreground" data-testid="voz">
        <span className="mr-1" aria-hidden>🔊</span>
        {voz}
      </div>
    </div>
  );
}

export function SubirLibro() {
  const router = useRouter();
  const [pdf, setPdf] = useState<File | null>(null);
  const [capitulo, setCapitulo] = useState({ numero: 1, desde: 3, hasta: 5, rama: "Álgebra", grado: "1.º Grado", tema: "" });
  const [pasos, setPasos] = useState<Paso[]>([]);
  const [paginas, setPaginas] = useState<PaginaLeida[]>([]);
  const [borrador, setBorrador] = useState<Borrador | null>(null);
  const [revisado, setRevisado] = useState<Record<string, boolean>>({});
  // Fórmulas de pizarra de los métodos escritas a mano en la revisión
  // (p. ej. la regla general «a^m \cdot a^n = a^{m+n}» en vez del ejemplo).
  const [formulas, setFormulas] = useState<Record<number, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  const numPaginas = capitulo.hasta - capitulo.desde + 1;
  const rangoValido = capitulo.desde >= 1 && numPaginas >= 1 && numPaginas <= MAX_PAGINAS;

  function paso(id: string, cambios: Partial<Paso>) {
    setPasos((ps) => ps.map((p) => (p.id === id ? { ...p, ...cambios } : p)));
  }

  async function procesar() {
    if (!pdf || !rangoValido) return;
    setOcupado(true);
    setError(null);
    setBorrador(null);
    setPaginas([]);
    setRevisado({});
    const numeros = Array.from({ length: numPaginas }, (_, i) => capitulo.desde + i);
    setPasos([
      { id: "permiso", texto: "Permiso del servicio de ingesta", estado: "pendiente" },
      { id: "recorte", texto: `Separar las páginas ${capitulo.desde}–${capitulo.hasta} del PDF`, estado: "pendiente" },
      ...numeros.map((n) => ({ id: `p${n}`, texto: `Leer la página ${n} con IA`, estado: "pendiente" as Estado })),
      { id: "armar", texto: "Armar el capítulo y validarlo (SymPy, KaTeX, catálogo CNEB)", estado: "pendiente" },
    ]);
    let actual = "permiso";
    try {
      paso("permiso", { estado: "en_curso" });
      const rs = await fetch("/api/admin/ingesta/libro/sesion", { method: "POST" });
      if (!rs.ok) throw new Error(await errorDe(rs));
      const sesion = (await rs.json()) as { servicio: string; ticket: string };
      const cabeceras = { Authorization: `Ticket ${sesion.ticket}` };
      paso("permiso", { estado: "hecho" });

      actual = "recorte";
      paso("recorte", { estado: "en_curso" });
      const rr = await fetch(`${sesion.servicio}/libro/recortar?desde=${capitulo.desde}&hasta=${capitulo.hasta}`, {
        method: "POST",
        headers: { ...cabeceras, "Content-Type": "application/pdf" },
        body: pdf,
      });
      if (!rr.ok) throw new Error(await errorDe(rr));
      const recorte = await rr.blob();
      const total = rr.headers.get("X-Paginas-Libro");
      paso("recorte", { estado: "hecho", detalle: `${(recorte.size / 1024).toFixed(0)} KB${total ? ` · el libro tiene ${total} páginas` : ""}` });

      const leidas: PaginaLeida[] = [];
      for (const [i, n] of numeros.entries()) {
        actual = `p${n}`;
        paso(actual, { estado: "en_curso" });
        const rp = await fetch(`${sesion.servicio}/libro/pagina?pagina=${i + 1}&numero=${n}`, {
          method: "POST",
          headers: { ...cabeceras, "Content-Type": "application/pdf" },
          body: recorte,
        });
        if (!rp.ok) throw new Error(await errorDe(rp));
        const leida = (await rp.json()) as PaginaLeida & { error?: string };
        if (!leida.contenido) throw new Error(`La respuesta del modelo para la página ${n} no se pudo usar. Vuelve a intentarlo.`);
        leidas.push(leida);
        setPaginas([...leidas]);
        const bloques = Array.isArray((leida.contenido as { bloques?: unknown[] }).bloques)
          ? (leida.contenido as { bloques: unknown[] }).bloques.length
          : 0;
        paso(actual, {
          estado: "hecho",
          detalle: `${leida.modelo} · ${bloques} bloques · ${leida.uso.total.toLocaleString("es-PE")} fichas${leida.segundos ? ` · ${leida.segundos} s` : ""}`,
        });
      }

      actual = "armar";
      paso("armar", { estado: "en_curso" });
      const ra = await fetch(`${sesion.servicio}/libro/armar`, {
        method: "POST",
        headers: { ...cabeceras, "Content-Type": "application/json" },
        body: JSON.stringify({
          capitulo: {
            numero: capitulo.numero,
            rama: capitulo.rama,
            grado: capitulo.grado,
            ...(capitulo.tema.trim() ? { tema: capitulo.tema.trim() } : {}),
          },
          paginas: leidas.map((p) => p.contenido),
        }),
      });
      if (!ra.ok) throw new Error(await errorDe(ra));
      const b = (await ra.json()) as Borrador;
      setBorrador(b);
      const errores = b.informe?.hallazgos.filter((h) => h.severidad === "error" && h.codigo !== "revision_humana_pendiente").length ?? 0;
      paso("armar", {
        estado: errores ? "error" : "hecho",
        detalle: errores
          ? `${errores} error(es) de validación`
          : `válido · ${b.informe?.resumen.verificaciones_matematicas ?? 0} verificaciones con SymPy · ${b.resumen.pendientes_de_revision} por revisar`,
      });
    } catch (e) {
      paso(actual, { estado: "error" });
      setError(e instanceof Error && e.message !== "Failed to fetch" ? e.message : "No se pudo contactar con el servicio de ingesta.");
    } finally {
      setOcupado(false);
    }
  }

  const pendientes = useMemo(
    () => (borrador ? borrador.revision.filter((r) => !revisado[r.ruta]).length : 0),
    [borrador, revisado],
  );

  function paqueteRevisado(): Paquete | null {
    if (!borrador) return null;
    const copia = JSON.parse(JSON.stringify(borrador.paquete)) as Paquete;
    for (const r of borrador.revision) {
      const item = itemEn(copia, r.ruta);
      if (item?.revision_humana && revisado[r.ruta]) item.revision_humana.pendiente = false;
    }
    for (const [i, f] of Object.entries(formulas)) {
      const metodo = copia.metodos[Number(i)];
      if (metodo && f.trim()) metodo.formula_katex = f.trim();
    }
    // El código sigue al campo «N.º de capítulo» aunque se corrija después de
    // procesar (informe del cliente: salió «CAP82» por un número mal tecleado).
    copia.metadata_catalogo.codigo_paquete = codigoConCapitulo(String(copia.metadata_catalogo.codigo_paquete), capitulo.numero);
    return copia;
  }

  /**
   * El informe de validación se calculó al armar, antes de la revisión humana.
   * En el informe descargado se quitan los avisos «revision_humana_pendiente»
   * de los ítems ya revisados y se recalculan los totales; así el archivo no
   * contradice al paquete que lleva (informe del cliente, Potenciación I).
   */
  function informeRevisado(paquete: Paquete | null) {
    const inf = borrador?.informe;
    if (!inf || !paquete) return inf ?? null;
    const sigue = (h: { codigo: string; ruta: string }) => {
      if (h.codigo !== "revision_humana_pendiente") return true;
      const item = itemEn(paquete, h.ruta.replace(/\.revision_humana$/, ""));
      return item?.revision_humana?.pendiente !== false;
    };
    const hallazgos = inf.hallazgos.filter(sigue);
    const errores = hallazgos.filter((h) => h.severidad === "error").length;
    const advertencias = hallazgos.filter((h) => h.severidad !== "error").length;
    const quitados = inf.hallazgos.length - hallazgos.length;
    return {
      ...inf,
      ok: errores === 0,
      ...("importable" in inf ? { importable: errores === 0 } : {}),
      resumen: { ...inf.resumen, errores, advertencias },
      hallazgos,
      nota: `Validación hecha al armar el capítulo. Se quitaron ${quitados} aviso(s) de revisión humana ya resueltos en esta pantalla. ` +
        "La validación definitiva la repite «Importar paquete» con el paquete descargado.",
    };
  }

  function enviarAVistaPrevia() {
    const paquete = paqueteRevisado();
    if (!paquete || pendientes) return;
    const nombre = `capitulo-${String(capitulo.numero).padStart(2, "0")}-${String(paquete.metadata_catalogo.codigo_paquete)}.json`;
    sessionStorage.setItem(CLAVE_BORRADOR, JSON.stringify({ nombre, json: JSON.stringify(paquete, null, 2) }));
    router.push("/admin/importar?desde=libro");
  }

  const r = borrador?.resumen;
  // Lo que se ve es el paquete con lo editado en la revisión.
  const p = borrador ? paqueteRevisado() ?? undefined : undefined;
  const niveles = r ? Object.values(r.ejercicios_por_nivel).filter((n) => n > 0).length : 0;
  const plantillasAbc = p
    ? p.ejercicios.filter((e) => e.es_plantilla && ["a", "b", "c"].every((v) => v in ((e.variables as object) ?? {}))).length
    : 0;
  const erroresValidacion = borrador?.informe?.hallazgos.filter((h) => h.severidad === "error" && h.codigo !== "revision_humana_pendiente") ?? [];
  // El progreso dice lo mismo que el borrador: lo pendiente se cuenta en vivo,
  // no el número del momento del armado (Kim, 29-12-2026: «15 por revisar» vs «todo revisado»).
  const detalleArmado = borrador && erroresValidacion.length === 0
    ? `válido · ${borrador.informe?.resumen.verificaciones_matematicas ?? 0} verificaciones con SymPy · ${pendientes === 0 ? "todo revisado" : `${pendientes} por revisar`}`
    : null;

  return (
    <div className="space-y-6">
      <Card>
        <CardContent className="space-y-4 pt-6">
          <div className="space-y-2">
            <label htmlFor="libro-pdf" className="font-medium">1. El libro (PDF)</label>
            <input
              id="libro-pdf"
              type="file"
              accept="application/pdf,.pdf"
              data-testid="archivo-libro"
              className="block w-full text-sm"
              onChange={(e) => {
                const f = e.target.files?.[0] ?? null;
                setError(f && f.size > MAX_BYTES_PDF ? "El PDF supera 80 MB." : null);
                setPdf(f && f.size <= MAX_BYTES_PDF ? f : null);
              }}
            />
            {pdf && <p className="text-sm text-muted-foreground" data-testid="libro-elegido">{pdf.name} · {(pdf.size / 1024 / 1024).toFixed(1)} MB</p>}
          </div>

          <fieldset className="space-y-2">
            <legend className="font-medium">2. El capítulo</legend>
            <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <label className="space-y-1 text-sm">
                <span>N.º de capítulo</span>
                <input type="number" min={1} max={99} value={capitulo.numero} data-testid="capitulo-numero"
                  className="w-full rounded border px-2 py-1"
                  onChange={(e) => {
                    const n = Math.trunc(Number(e.target.value));
                    setCapitulo({ ...capitulo, numero: Number.isFinite(n) ? Math.min(99, Math.max(0, n)) : capitulo.numero });
                  }} />
              </label>
              <label className="space-y-1 text-sm">
                <span>Desde la página</span>
                <input type="number" min={1} value={capitulo.desde} data-testid="capitulo-desde"
                  className="w-full rounded border px-2 py-1"
                  onChange={(e) => setCapitulo({ ...capitulo, desde: Number(e.target.value) })} />
              </label>
              <label className="space-y-1 text-sm">
                <span>Hasta la página</span>
                <input type="number" min={1} value={capitulo.hasta} data-testid="capitulo-hasta"
                  className="w-full rounded border px-2 py-1"
                  onChange={(e) => setCapitulo({ ...capitulo, hasta: Number(e.target.value) })} />
              </label>
              <label className="space-y-1 text-sm">
                <span>Rama</span>
                <select value={capitulo.rama} className="w-full rounded border px-2 py-1" data-testid="capitulo-rama"
                  onChange={(e) => setCapitulo({ ...capitulo, rama: e.target.value })}>
                  {RAMAS.map((x) => <option key={x}>{x}</option>)}
                </select>
              </label>
              <label className="space-y-1 text-sm">
                <span>Grado</span>
                <select value={capitulo.grado} className="w-full rounded border px-2 py-1" data-testid="capitulo-grado"
                  onChange={(e) => setCapitulo({ ...capitulo, grado: e.target.value })}>
                  {GRADOS.map((x) => <option key={x}>{x}</option>)}
                </select>
              </label>
              <label className="space-y-1 text-sm">
                <span>Tema (opcional)</span>
                <input value={capitulo.tema} maxLength={200} placeholder="Se toma del libro"
                  className="w-full rounded border px-2 py-1" data-testid="capitulo-tema"
                  onChange={(e) => setCapitulo({ ...capitulo, tema: e.target.value })} />
              </label>
            </div>
            {!rangoValido && <p className="text-sm text-red-700">Un capítulo tiene de 1 a {MAX_PAGINAS} páginas.</p>}
          </fieldset>

          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={() => void procesar()} disabled={!pdf || !rangoValido || ocupado} data-testid="procesar-libro">
              {ocupado ? "Procesando…" : "3. Procesar capítulo"}
            </Button>
            <span className="text-sm text-muted-foreground">
              Una llamada al modelo por página. El PDF va directo al servicio de ingesta; nada se guarda todavía.
            </span>
          </div>
          {error && <p className="text-sm text-red-700" role="alert" data-testid="error-libro">{error}</p>}
        </CardContent>
      </Card>

      {pasos.length > 0 && (
        <Card>
          <CardContent className="pt-6">
            <h2 className="mb-3 text-lg font-semibold">Progreso</h2>
            <ol className="space-y-1 text-sm" data-testid="progreso-libro">
              {pasos.map((x) => (
                <li key={x.id} className="flex flex-wrap items-baseline gap-2" data-estado={x.estado}>
                  <span className={cn("inline-block w-5 text-center",
                    x.estado === "hecho" && "text-emerald-700", x.estado === "error" && "text-red-700")} aria-hidden>
                    {x.estado === "hecho" ? "✓" : x.estado === "error" ? "✗" : x.estado === "en_curso" ? "…" : "○"}
                  </span>
                  <span className={cn(x.estado === "pendiente" && "text-muted-foreground")}>{x.texto}</span>
                  {(x.id === "armar" && x.estado === "hecho" && detalleArmado ? detalleArmado : x.detalle) &&
                    <span className="text-xs text-muted-foreground">({x.id === "armar" && x.estado === "hecho" && detalleArmado ? detalleArmado : x.detalle})</span>}
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
      )}

      {borrador && r && p && (
        <>
          <Card>
            <CardContent className="space-y-4 pt-6">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-lg font-semibold">Borrador: {p.unidad.tema}</h2>
                <span className="font-mono text-xs text-muted-foreground">{String(p.metadata_catalogo.codigo_paquete)} · contrato v2.2</span>
              </div>
              <ul className="grid gap-1 text-sm md:grid-cols-2" data-testid="estructura-minima">
                <Marca ok={r.metodos >= 1}>{r.metodos} métodos, cada uno con su regla y un ejemplo verificado</Marca>
                <Marca recomendado={r.procedimientos >= 1} ok={r.procedimientos >= 3 && r.procedimientos <= 5 && r.procedimientos_con_ahora_tu === r.procedimientos}>
                  {r.procedimientos} procedimientos paso a paso, todos con «Ahora tú»
                </Marca>
                <Marca recomendado={r.ejercicios >= 1} ok={r.ejercicios >= 9 && r.ejercicios <= 12 && niveles === 3}>
                  {r.ejercicios} ejercicios: {Object.entries(r.ejercicios_por_nivel).map(([n, c]) => `${c} ${n.toLowerCase()}`).join(", ")}
                </Marca>
                <Marca recomendado ok={r.ejercicios_con_3_pistas === r.ejercicios}>{r.ejercicios_con_3_pistas} de {r.ejercicios} ejercicios con 3 pistas</Marca>
                <Marca recomendado ok={r.plantillas >= 3 && plantillasAbc >= 1}>
                  {r.plantillas} plantillas parametrizadas (es_plantilla: true, con {"{a}"}, {"{b}"}, {"{c}"})
                </Marca>
                <Marca ok={p.metadata_catalogo.es_catalogo_maestro === true && p.metadata_catalogo.institucion_id === null}>
                  Catálogo maestro (es_catalogo_maestro = true, institucion_id = null)
                </Marca>
                <Marca ok={erroresValidacion.length === 0}>
                  Validación SymPy y KaTeX: {erroresValidacion.length === 0
                    ? `sin errores (${borrador.informe?.resumen.verificaciones_matematicas ?? 0} verificaciones, ${borrador.informe?.resumen.combinaciones_verificadas ?? 0} combinaciones de plantillas)`
                    : `${erroresValidacion.length} errores`}
                </Marca>
                <Marca ok={pendientes === 0}>
                  Revisión humana: {pendientes === 0 ? "todo revisado" : `${pendientes} de ${borrador.revision.length} pendientes`}
                </Marca>
              </ul>
              {erroresValidacion.length > 0 && (
                <ul className="list-disc pl-5 text-sm text-red-700">
                  {erroresValidacion.slice(0, 10).map((h, i) => <li key={i}><code>{h.ruta}</code>: {h.mensaje}</li>)}
                </ul>
              )}
              <div className="flex flex-wrap gap-2">
                {/* El paquete solo, con lo revisado: es lo que acepta «Importar paquete JSON». */}
                <Button variant="outline" onClick={() => descargar(`${String(p.metadata_catalogo.codigo_paquete)}.json`, paqueteRevisado())}
                  data-testid="descargar-borrador">
                  Descargar paquete (JSON)
                </Button>
                <Button variant="outline" onClick={() => descargar(`capitulo-${String(capitulo.numero).padStart(2, "0")}-informe-armado.json`, (() => { const rev = paqueteRevisado(); return { ...borrador, paquete: rev, informe: informeRevisado(rev) }; })())}
                  data-testid="descargar-informe" title="Paquete, revisión, descartes e informe de validación. Para revisarlo, no para importarlo.">
                  Descargar informe del armado (JSON)
                </Button>
                <Button variant="outline" onClick={() => descargar(`capitulo-${String(capitulo.numero).padStart(2, "0")}-paginas.json`, paginas)}
                  data-testid="descargar-paginas">
                  Descargar páginas leídas (JSON)
                </Button>
                <Button onClick={enviarAVistaPrevia} disabled={pendientes > 0 || erroresValidacion.length > 0} data-testid="enviar-vista-previa">
                  Enviar a la vista previa de importación
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="space-y-3 pt-6" data-testid="revision-humana">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-lg font-semibold">Revisión humana ({borrador.revision.length - pendientes}/{borrador.revision.length})</h2>
                <Button variant="outline" size="sm" data-testid="marcar-todo"
                  onClick={() => setRevisado(Object.fromEntries(borrador.revision.map((x) => [x.ruta, true])))}>
                  Marcar todo como revisado
                </Button>
              </div>
              <p className="text-sm text-muted-foreground">
                Lo marcado aquí lo armó o lo corrigió el sistema. Compáralo con el libro antes de publicarlo: el paquete no se
                puede importar mientras quede algo pendiente.
              </p>
              <ul className="space-y-2">
                {borrador.revision.map((x) => (
                  <li key={x.ruta} className="rounded border p-2 text-sm">
                    <label className="flex items-start gap-2">
                      <input type="checkbox" className="mt-1" checked={!!revisado[x.ruta]} data-testid="casilla-revision"
                        onChange={(e) => setRevisado({ ...revisado, [x.ruta]: e.target.checked })} />
                      <span>
                        <span className="font-medium">{nombreDe(x.ruta, p)}</span>
                        <ul className="list-disc pl-5 text-muted-foreground">
                          {x.motivos.map((m, i) => <li key={i}>{m}</li>)}
                        </ul>
                      </span>
                    </label>
                    {(() => {
                      const m = /^\$\.metodos\[(\d+)\]$/.exec(x.ruta);
                      if (!m) return null;
                      const i = Number(m[1]);
                      const original = String(borrador.paquete.metodos[i]?.formula_katex ?? "");
                      const valor = formulas[i] ?? original;
                      return (
                        <div className="mt-2 space-y-1 pl-6">
                          <label className="block text-xs font-medium" htmlFor={`formula-metodo-${i}`}>Fórmula de la pizarra (KaTeX)</label>
                          <input id={`formula-metodo-${i}`} data-testid="formula-metodo"
                            className="w-full rounded border px-2 py-1 font-mono text-xs"
                            value={valor} maxLength={300}
                            onChange={(e) => setFormulas({ ...formulas, [i]: e.target.value })} />
                          <div className="overflow-x-auto rounded bg-muted/40 px-2 py-1" data-testid="formula-metodo-vista">
                            <Formula expresion={valor || original} />
                          </div>
                          {valor !== original && (
                            <button type="button" className="text-xs underline" onClick={() => {
                              const resto = { ...formulas };
                              delete resto[i];
                              setFormulas(resto);
                            }}>Volver al ejemplo del libro</button>
                          )}
                          <p className="text-xs text-muted-foreground">
                            Puedes escribir la regla general con letras, p. ej. <code>a^m \cdot a^n = a^&#123;m+n&#125;</code>. La vista previa de importación la vuelve a validar.
                          </p>
                        </div>
                      );
                    })()}
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="space-y-4 pt-6" data-testid="vista-capitulo">
              <h2 className="text-lg font-semibold">Pizarra y voz del avatar</h2>
              <p className="text-sm text-muted-foreground">
                A la izquierda, la fórmula limpia que se escribe en la pizarra (KaTeX). A la derecha, lo que dice el avatar:
                español natural, sin comandos LaTeX.
              </p>
              {p.unidad.introduccion && (
                <div className="text-sm"><span className="font-medium">Introducción: </span>{p.unidad.introduccion}</div>
              )}
              <section>
                <h3 className="font-semibold">Métodos</h3>
                {p.metodos.map((m, i) => (
                  <div key={i} className="mt-2">
                    <div className="text-sm font-medium">{i + 1}. {String(m.titulo)}</div>
                    <PizarraYVoz etiqueta="Regla" pizarra={String(m.formula_katex)} voz={String(m.explicacion_avatar)} />
                    <PizarraYVoz etiqueta="Ejemplo" pizarra={String(m.ejemplo_katex)} voz={String(m.locucion_avatar)} />
                  </div>
                ))}
              </section>
              <section>
                <h3 className="font-semibold">Procedimientos</h3>
                {p.procedimientos.map((x, i) => {
                  const pasosProc = (x.pasos as { formula_katex: string; locucion_avatar: string; titulo: string }[]) ?? [];
                  const ahora = x.ahora_tu as { enunciado_katex: string; respuesta_correcta: string; pista: string };
                  return (
                    <div key={i} className="mt-2">
                      <div className="text-sm font-medium">{i + 1}. {String(x.titulo)} · {String(x.dificultad)}</div>
                      <PizarraYVoz etiqueta="Enunciado" pizarra={String(x.enunciado_katex)} voz={String(x.introduccion_avatar)} />
                      {pasosProc.map((s, k) => (
                        <PizarraYVoz key={k} etiqueta={`Paso ${k + 1}`} pizarra={s.formula_katex} voz={s.locucion_avatar} />
                      ))}
                      <PizarraYVoz etiqueta={`Ahora tú (respuesta: ${ahora.respuesta_correcta})`} pizarra={ahora.enunciado_katex} voz={ahora.pista} />
                    </div>
                  );
                })}
              </section>
              <section>
                <h3 className="font-semibold">Banco de ejercicios</h3>
                {p.ejercicios.map((e, i) => (
                  <div key={i} className="mt-2" data-testid="ejercicio-borrador">
                    <div className="text-sm font-medium">
                      {i + 1}. {String(e.dificultad)}
                      {e.es_plantilla
                        ? ` · plantilla (${Object.entries(e.variables as Record<string, number[]>).map(([k, v]) => `${k} ∈ {${v.join(", ")}}`).join("; ")})`
                        : ` · respuesta ${String(e.respuesta_correcta)}`}
                    </div>
                    <PizarraYVoz pizarra={String(e.formula_katex ?? e.enunciado_katex)} voz={String(e.locucion_avatar ?? "")} />
                    {e.es_plantilla === true && (() => {
                      const ej = ejemploDePlantilla(String(e.enunciado_katex), e.variables as Record<string, number[]>);
                      return (
                        <div className="text-xs text-muted-foreground" data-testid="ejemplo-plantilla">
                          Ejemplo con {ej.valores}: <Formula expresion={ej.katex} />
                        </div>
                      );
                    })()}
                    <ol className="list-decimal pl-6 text-sm text-muted-foreground">
                      {(e.pistas as string[]).map((t, k) => <li key={k}>{t}</li>)}
                    </ol>
                  </div>
                ))}
              </section>
            </CardContent>
          </Card>

          {borrador.descartes.length > 0 && (
            <Card>
              <CardContent className="pt-6">
                <details>
                  <summary className="cursor-pointer font-semibold">Lo que no entró en el borrador ({borrador.descartes.length})</summary>
                  <ul className="mt-2 space-y-2 text-sm text-muted-foreground" data-testid="descartes">
                    {agruparDescartes(borrador.descartes).map((g, i) => (
                      <li key={i} className="rounded border p-2" data-testid="grupo-descarte">
                        <div>
                          <span className="font-medium text-foreground">{g.total > 1 ? `${g.total} × ` : ""}{g.que}</span>: {g.motivo}
                          <span className="text-xs"> · {g.paginas.length ? `pág. ${g.paginas.sort((a, b) => a - b).join(", ")}` : "validación"}</span>
                        </div>
                        {g.detalles.length > 0 && (
                          <ul className="mt-1 space-y-1 pl-4">
                            {g.detalles.map((dt, k) => (
                              <li key={k} className="overflow-x-auto">
                                {/[a-záéíóúñ]{4,}/i.test(dt.replace(/\\[a-z]+/gi, "")) ? <span>«{dt}»</span> : <Formula expresion={dt} />}
                              </li>
                            ))}
                          </ul>
                        )}
                      </li>
                    ))}
                  </ul>
                </details>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
