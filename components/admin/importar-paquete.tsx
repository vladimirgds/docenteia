"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { CLAVE_BORRADOR } from "@/components/admin/subir-libro";
import { cn } from "@/lib/utils";

/**
 * «Importar Paquete JSON» (T18). Dos pasos, como exige el servidor (T7):
 *
 *   1. Previsualizar: POST /api/admin/ingesta/previsualizar con el archivo tal
 *      cual. Valida (T1–T3 + importador) y describe; NO escribe nada.
 *   2. Importar: sólo si la vista previa dijo «importable». POST
 *      /api/admin/ingesta/importar con LOS MISMOS bytes y la cabecera
 *      `x-ingesta-confirmacion` = sha256 que mostró la vista previa. Si el
 *      archivo cambió, el servidor responde 409 y no importa.
 *
 * Si la función está apagada en el servidor, la vista previa responde 503
 * `ingesta_desactivada` y se muestra ese mensaje: esta pantalla no lee la
 * bandera (no la ve el navegador).
 *
 * El contenido entra en BORRADOR: no lo ve ningún alumno hasta que se revisa
 * y se publica. Ni el rol, ni el colegio, ni ningún id salen de aquí: el
 * servidor los toma de la sesión.
 */

const MAX_BYTES = 2 * 1024 * 1024;

interface Hallazgo {
  codigo: string;
  ruta: string;
  mensaje: string;
  componente: string;
}

interface Conteos {
  metodos: number;
  procedimientos: number;
  ejercicios: number;
  omitidos: number;
}

interface Identidad {
  capituloId: string;
  competenciaId: string;
  origen: "CATALOGO" | "DERIVADA";
}

interface Previsualizacion {
  estado: "importable" | "duplicado" | "rechazado" | "fallido";
  codigo: string | null;
  mensaje: string;
  sha256: string | null;
  identidad: Identidad | null;
  unidad: { codigoPaquete: string | null; etapa: string | null; grado: string | null; ciclo: string | null; rama: string | null; tema: string | null } | null;
  conteos: Conteos;
  efecto: { tipo: string; versionVigente: number | null; versionSiguiente: number | null };
  errores: Hallazgo[];
  advertencias: Hallazgo[];
  erroresOmitidos: number;
  advertenciasOmitidas: number;
}

interface Importacion {
  estado: "importado" | "duplicado" | "rechazado" | "fallido";
  codigo: string | null;
  mensaje: string;
  sha256: string | null;
  version: number | null;
  conteos: Conteos;
  cambiosEjercicios: { creados: number; reutilizados: number; actualizados: number; reactivados: number; archivados: number } | null;
  pendientePublicacion: boolean;
  errores: Hallazgo[];
  advertencias: Hallazgo[];
}

const EFECTOS: Record<string, string> = {
  nueva_unidad: "Unidad nueva: se creará la versión 1.",
  nueva_version: "Corrección de una unidad existente: se creará una versión nueva.",
  correccion_en_borrador: "Corrección de una unidad publicada: quedará en borrador, pendiente de publicar.",
  bloqueado_correccion_pendiente: "Bloqueado: esta unidad ya tiene una corrección pendiente de publicar.",
  identico: "Este archivo ya está importado: no hay nada que hacer.",
  bloqueado_clave_derivada: "Bloqueado: la unidad existe con otra clave de capítulo.",
  desconocido: "No se pudo determinar el efecto.",
};

const ESTADOS: Record<string, { texto: string; clase: string }> = {
  importable: { texto: "Listo para importar", clase: "bg-emerald-100 text-emerald-900" },
  importado: { texto: "Importado", clase: "bg-emerald-100 text-emerald-900" },
  duplicado: { texto: "Ya importado", clase: "bg-sky-100 text-sky-900" },
  rechazado: { texto: "Rechazado", clase: "bg-red-100 text-red-900" },
  fallido: { texto: "Falló", clase: "bg-amber-100 text-amber-900" },
};

function Estado({ estado }: { estado: string }) {
  const e = ESTADOS[estado] ?? { texto: estado, clase: "bg-muted" };
  return <span className={cn("rounded px-2 py-0.5 text-sm font-medium", e.clase)} data-testid="estado-ingesta">{e.texto}</span>;
}

function Hallazgos({ titulo, lista, omitidos = 0 }: { titulo: string; lista: Hallazgo[]; omitidos?: number }) {
  if (lista.length === 0) return null;
  return (
    <div className="space-y-1">
      <h3 className="font-medium">{titulo} ({lista.length + omitidos})</h3>
      <ul className="max-h-72 space-y-1 overflow-auto rounded border p-2 text-sm">
        {lista.map((h, i) => (
          <li key={i}>
            <code className="text-xs">{h.ruta}</code> · <span className="font-mono text-xs">{h.codigo}</span> — {h.mensaje}
          </li>
        ))}
        {omitidos > 0 && <li className="text-muted-foreground">…y {omitidos} más.</li>}
      </ul>
    </div>
  );
}

function Conteo({ conteos }: { conteos: Conteos }) {
  return (
    <p className="text-sm">
      {conteos.metodos} métodos · {conteos.procedimientos} procedimientos · {conteos.ejercicios} ejercicios
    </p>
  );
}

async function leerError(r: Response): Promise<string> {
  try {
    const cuerpo = await r.json();
    if (cuerpo?.error?.mensaje) return String(cuerpo.error.mensaje);
  } catch {
    /* sin cuerpo JSON */
  }
  return `El servidor respondió ${r.status}.`;
}

/**
 * El informe del armado de «Subir libro» (`{version: "capitulo-…", paquete, …}`)
 * → los bytes del paquete que contiene. Cualquier otro archivo → `null` (se
 * envía tal cual y lo juzga el servidor).
 */
function paqueteDeInformeDelLibro(bytes: ArrayBuffer): ArrayBuffer | null {
  try {
    const raiz = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)) as Record<string, unknown>;
    const esInforme =
      raiz && typeof raiz === "object" && !Array.isArray(raiz) && typeof raiz.version === "string" &&
      raiz.version.startsWith("capitulo-") && raiz.paquete && typeof raiz.paquete === "object" && !("metadata_catalogo" in raiz);
    if (!esInforme) return null;
    const salida = new TextEncoder().encode(JSON.stringify(raiz.paquete, null, 2));
    return salida.buffer.slice(salida.byteOffset, salida.byteOffset + salida.byteLength) as ArrayBuffer;
  } catch {
    return null;
  }
}

export function ImportarPaquete() {
  const router = useRouter();
  const entrada = useRef<HTMLInputElement>(null);
  const [archivo, setArchivo] = useState<{ nombre: string; bytes: ArrayBuffer } | null>(null);
  const [previa, setPrevia] = useState<Previsualizacion | null>(null);
  const [resultado, setResultado] = useState<Importacion | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState<"previsualizando" | "importando" | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  async function elegir(f: File | undefined) {
    setPrevia(null);
    setResultado(null);
    setError(null);
    setAviso(null);
    setArchivo(null);
    if (!f) return;
    if (f.size > MAX_BYTES) {
      setError("El archivo supera 2 MB.");
      return;
    }
    const bytes = await f.arrayBuffer();
    // Informe del cliente (21-12-2026): el JSON que descargaba «Subir libro»
    // era el INFORME del armado (version, paquete, revision, descartes…), no el
    // paquete, y aquí se rechazaba. Si llega ese informe, se importa el
    // paquete que lleva dentro, y se avisa.
    const paquete = paqueteDeInformeDelLibro(bytes);
    if (paquete) {
      setAviso("Este archivo es el informe del armado de «Subir libro»: se toma el paquete que contiene.");
      setArchivo({ nombre: f.name, bytes: paquete });
      return;
    }
    setArchivo({ nombre: f.name, bytes });
  }

  // T23: el borrador revisado en «Subir libro (PDF)» llega aquí ya elegido y se
  // previsualiza solo; importar sigue pidiendo la confirmación de siempre.
  useEffect(() => {
    if (!window.location.search.includes("desde=libro")) return;
    const crudo = sessionStorage.getItem(CLAVE_BORRADOR);
    if (!crudo) return;
    sessionStorage.removeItem(CLAVE_BORRADOR);
    try {
      const { nombre, json } = JSON.parse(crudo) as { nombre: string; json: string };
      const bytes = new TextEncoder().encode(json);
      if (bytes.byteLength > MAX_BYTES) {
        setError("El borrador supera 2 MB.");
        return;
      }
      const elegido = { nombre, bytes: bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer };
      setArchivo(elegido);
      void previsualizar(elegido);
    } catch {
      setError("No se pudo leer el borrador del capítulo.");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function previsualizar(elegido: { nombre: string; bytes: ArrayBuffer } | null = archivo) {
    const archivo = elegido;
    if (!archivo) return;
    setOcupado("previsualizando");
    setError(null);
    setPrevia(null);
    setResultado(null);
    try {
      const r = await fetch("/api/admin/ingesta/previsualizar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: archivo.bytes,
      });
      const cuerpo = await r.clone().json().catch(() => null);
      if (cuerpo?.previsualizacion) setPrevia(cuerpo.previsualizacion as Previsualizacion);
      else setError(await leerError(r));
    } catch {
      setError("No se pudo contactar con el servidor.");
    } finally {
      setOcupado(null);
    }
  }

  async function importar() {
    if (!archivo || !previa?.sha256 || previa.estado !== "importable") return;
    const efecto = EFECTOS[previa.efecto.tipo] ?? "";
    if (!window.confirm(`¿Importar «${archivo.nombre}»?\n\n${efecto}\nEl contenido entra en BORRADOR: ningún alumno lo verá hasta que se publique.`)) return;
    setOcupado("importando");
    setError(null);
    try {
      const r = await fetch("/api/admin/ingesta/importar", {
        method: "POST",
        headers: { "Content-Type": "application/json", "x-ingesta-confirmacion": previa.sha256 },
        body: archivo.bytes,
      });
      const cuerpo = await r.clone().json().catch(() => null);
      if (cuerpo?.importacion) {
        setResultado(cuerpo.importacion as Importacion);
        // La tabla «Últimos intentos» la pinta el servidor: sin esto seguía
        // diciendo «todavía no se ha importado ningún paquete» hasta recargar.
        router.refresh();
      } else setError(await leerError(r));
    } catch {
      setError("No se pudo contactar con el servidor.");
    } finally {
      setOcupado(null);
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardContent className="space-y-4 pt-6">
          <div className="space-y-2">
            <label htmlFor="paquete-json" className="font-medium">Paquete curricular (JSON v2.2, hasta 2 MB)</label>
            <input
              ref={entrada}
              id="paquete-json"
              type="file"
              accept=".json,application/json"
              data-testid="archivo-paquete"
              className="block w-full text-sm"
              onChange={(e) => void elegir(e.target.files?.[0])}
            />
            {archivo && (
              <p className="text-sm text-muted-foreground" data-testid="archivo-elegido">Archivo: {archivo.nombre}</p>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => void previsualizar()} disabled={!archivo || ocupado !== null} variant="outline" data-testid="previsualizar-paquete">
              {ocupado === "previsualizando" ? "Validando…" : "1. Previsualizar"}
            </Button>
            <Button
              onClick={() => void importar()}
              disabled={!archivo || previa?.estado !== "importable" || ocupado !== null || resultado !== null}
              data-testid="importar-paquete"
            >
              {ocupado === "importando" ? "Importando…" : "2. Importar Paquete JSON"}
            </Button>
          </div>
          <p className="text-sm text-muted-foreground">
            La vista previa valida el archivo completo sin guardar nada. «Importar» sólo se habilita si el paquete es
            importable, y vuelve a validarlo en el servidor.
          </p>
          {aviso && <p className="text-sm text-amber-800" role="status" data-testid="aviso-ingesta">{aviso}</p>}
          {error && <p className="text-sm text-red-700" role="alert" data-testid="error-ingesta">{error}</p>}
        </CardContent>
      </Card>

      {previa && !resultado && (
        <Card data-testid="resultado-previsualizacion">
          <CardContent className="space-y-3 pt-6">
            <div className="flex items-center gap-3">
              <h2 className="text-lg font-semibold">Vista previa</h2>
              <Estado estado={previa.estado} />
            </div>
            <p className="text-sm">{previa.mensaje}</p>
            {previa.unidad && (
              <p className="text-sm">
                <strong>{previa.unidad.tema ?? "—"}</strong> · {previa.unidad.etapa ?? "—"} {previa.unidad.grado ?? ""} · {previa.unidad.rama ?? "—"}
                {previa.unidad.codigoPaquete && <> · código {previa.unidad.codigoPaquete}</>}
              </p>
            )}
            {previa.identidad && (
              <p className="text-sm">
                Capítulo <code>{previa.identidad.capituloId}</code> ({previa.identidad.origen === "CATALOGO" ? "oficial" : "derivado"}) · competencia{" "}
                <code>{previa.identidad.competenciaId}</code>
              </p>
            )}
            {previa.estado !== "duplicado" && <Conteo conteos={previa.conteos} />}
            {previa.estado !== "duplicado" && previa.estado !== "rechazado" && EFECTOS[previa.efecto.tipo] && <p className="text-sm">{EFECTOS[previa.efecto.tipo]}</p>}
            {previa.sha256 && <p className="break-all font-mono text-xs text-muted-foreground">sha256 {previa.sha256}</p>}
            <Hallazgos titulo="Errores" lista={previa.errores} omitidos={previa.erroresOmitidos} />
            <Hallazgos titulo="Advertencias" lista={previa.advertencias} omitidos={previa.advertenciasOmitidas} />
          </CardContent>
        </Card>
      )}

      {resultado && (
        <Card data-testid="resultado-importacion">
          <CardContent className="space-y-3 pt-6">
            <div className="flex items-center gap-3">
              <h2 className="text-lg font-semibold">Importación</h2>
              <Estado estado={resultado.estado} />
            </div>
            <p className="text-sm">{resultado.mensaje}</p>
            {resultado.version !== null && <p className="text-sm">Versión {resultado.version} de la unidad.</p>}
            <Conteo conteos={resultado.conteos} />
            {resultado.cambiosEjercicios && (
              <p className="text-sm">
                Ejercicios: {resultado.cambiosEjercicios.creados} nuevos · {resultado.cambiosEjercicios.reutilizados} sin cambios ·{" "}
                {resultado.cambiosEjercicios.actualizados} actualizados · {resultado.cambiosEjercicios.reactivados} reactivados ·{" "}
                {resultado.cambiosEjercicios.archivados} archivados
              </p>
            )}
            {resultado.pendientePublicacion && (
              <p className="text-sm">Es la corrección de una unidad publicada: queda pendiente de publicar; los alumnos siguen viendo la versión anterior.</p>
            )}
            {resultado.estado === "importado" && (
              <p className="text-sm">
                El contenido quedó en <strong>borrador</strong>. Revísalo y publícalo desde{" "}
                <Link href="/admin/ejercicios" className="underline">Ejercicios</Link> y <Link href="/admin/temas" className="underline">Temas</Link>.
              </p>
            )}
            <Hallazgos titulo="Errores" lista={resultado.errores} />
            <Hallazgos titulo="Advertencias" lista={resultado.advertencias} />
            <Button
              variant="outline"
              onClick={() => {
                setArchivo(null);
                setPrevia(null);
                setResultado(null);
                if (entrada.current) entrada.current.value = "";
              }}
            >
              Importar otro paquete
            </Button>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
