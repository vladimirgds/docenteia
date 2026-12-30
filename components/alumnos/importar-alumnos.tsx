"use client";

import { useRef, useState } from "react";
import { Upload } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { pedir } from "@/lib/docente/cliente";
import { cn } from "@/lib/utils";

export type Aviso = { tono: "ok" | "mal"; texto: string } | null;

interface ResultadoImportacion {
  resultados: (
    | { linea: number; email: string; nombre: string; estado: "creado"; aula: string; password: string; generada: boolean }
    | { linea: number; email: string; nombre: string; estado: "matriculado" | "ya-matriculado"; aula: string }
    | { linea: number; email: string; nombre: string; estado: "error"; error: string }
  )[];
  resumen: { creados: number; matriculados: number; yaMatriculados: number; errores: number };
}

// Columnas en el orden que pidió el cliente (21-12-2026): Nombre, Correo, DNI,
// Contraseña y Aula. DNI, contraseña y aula son opcionales (celda vacía).
const PLANTILLA_CSV =
  "Nombre;Correo;DNI;Contraseña;Aula\n" +
  "Ana Pérez;ana.perez@colegio.edu.pe;70123456;;\n" +
  "Luis Rojas;luis.rojas@colegio.edu.pe;;Clave-2026;\n";

function descargar(nombre: string, contenido: string) {
  const url = URL.createObjectURL(new Blob(["﻿" + contenido], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = nombre;
  a.click();
  URL.revokeObjectURL(url);
}

/** Bytes → base64 por tramos (sin desbordar la pila con archivos de 1 MB). */
function aBase64(bytes: Uint8Array): string {
  let binario = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binario += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binario);
}

/**
 * Tarjeta «Importar alumnos (Excel o CSV)». La usan el panel del gestor
 * (`/api/gestor/importar`, su colegio) y el panel del administrador
 * (`/api/admin/importar-alumnos`, el colegio elegido: va en `extra`).
 */
export function ImportarAlumnos({
  ruta,
  extra,
  aulasActivas,
  setAviso,
  recargar,
}: {
  ruta: string;
  extra?: Record<string, string>;
  aulasActivas: { id: string; nombre: string }[];
  setAviso: (a: Aviso) => void;
  recargar: () => Promise<void> | void;
}) {
  const archivo = useRef<HTMLInputElement>(null);
  const [aulaId, setAulaId] = useState(aulasActivas[0]?.id ?? "");
  const [nombreArchivo, setNombreArchivo] = useState("");
  // CSV como texto o Excel (.xlsx) en base64: el servidor lee los dos igual.
  const [contenido, setContenido] = useState<{ csv: string } | { xlsx: string } | null>(null);
  const [resultado, setResultado] = useState<ResultadoImportacion | null>(null);
  const [importando, setImportando] = useState(false);

  const importar = async () => {
    setImportando(true);
    setResultado(null);
    const r = await pedir<ResultadoImportacion>(ruta, { metodo: "POST", cuerpo: { ...extra, ...contenido, aulaId: aulaId || null } });
    setImportando(false);
    if (!r.ok) return setAviso({ tono: "mal", texto: r.error });
    setResultado(r.datos);
    const s = r.datos.resumen;
    setAviso({
      tono: s.errores ? "mal" : "ok",
      texto: `Importación terminada: ${s.creados} cuenta(s) nueva(s), ${s.matriculados} matrícula(s) de alumnos que ya tenían cuenta${s.yaMatriculados ? `, ${s.yaMatriculados} ya estaban matriculados` : ""}${s.errores ? ` y ${s.errores} fila(s) con error (ver detalle)` : ""}.`,
    });
    await recargar();
  };

  const credenciales = resultado?.resultados.filter((r) => r.estado === "creado") ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Importar alumnos (Excel o CSV)</CardTitle>
        <CardDescription>
          Una fila por alumno: nombre, correo, DNI (opcional, 8 dígitos; con él también entra por DNI), contraseña (opcional: si falta, se genera una) y aula (opcional: código o nombre; si falta, va al aula elegida aquí).
          Acepta Excel (.xlsx, primera hoja) o CSV. El grado del alumno es el del aula.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap items-end gap-3">
          <div className="space-y-1">
            <Label htmlFor="importar-aula">Aula por defecto</Label>
            <Select id="importar-aula" className="min-w-52" value={aulaId} onChange={(e) => setAulaId(e.target.value)}>
              {aulasActivas.map((a) => (
                <option key={a.id} value={a.id}>{a.nombre}</option>
              ))}
            </Select>
          </div>
          <input
            ref={archivo}
            id="importar-archivo"
            type="file"
            accept=".csv,.xlsx,text/csv,text/plain,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            className="sr-only"
            onChange={async (e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (!f) return;
              if (/\.xls$/i.test(f.name)) {
                return setAviso({ tono: "mal", texto: "Es un Excel antiguo (.xls): guárdalo como «Libro de Excel (.xlsx)» o como CSV." });
              }
              const esExcel = /\.xlsx$/i.test(f.name) || f.type === "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
              if (esExcel && f.size > 1024 * 1024) return setAviso({ tono: "mal", texto: "El archivo es demasiado grande (máx. 1 MB)." });
              if (!esExcel && f.size > 200_000) return setAviso({ tono: "mal", texto: "El archivo es demasiado grande (máx. 200 KB, unos 200 alumnos)." });
              setNombreArchivo(f.name);
              setContenido(esExcel ? { xlsx: aBase64(new Uint8Array(await f.arrayBuffer())) } : { csv: await f.text() });
              setResultado(null);
            }}
          />
          <Button type="button" variant="outline" onClick={() => archivo.current?.click()}>
            <Upload className="h-4 w-4" />
            Elegir archivo
          </Button>
          <Button type="button" variant="ghost" onClick={() => descargar("plantilla-alumnos.csv", PLANTILLA_CSV)}>
            Descargar plantilla
          </Button>
          <Button type="button" disabled={!contenido || importando} onClick={() => void importar()} data-testid="importar-alumnos">
            {importando ? "Importando…" : "Importar"}
          </Button>
        </div>
        {nombreArchivo && contenido && (
          <p className="text-xs text-muted-foreground">
            Archivo: {nombreArchivo} · {"csv" in contenido ? `${contenido.csv.split(/\r?\n/).filter((l) => l.trim()).length} línea(s)` : "Excel"}
          </p>
        )}

        {resultado && (
          <div className="space-y-2">
            {credenciales.length > 0 && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  descargar(
                    "credenciales-alumnos.csv",
                    "nombre;correo;contraseña;aula\n" + credenciales.map((c) => [c.nombre, c.email, c.estado === "creado" ? c.password : "", c.aula].join(";")).join("\n") + "\n",
                  )
                }
              >
                Descargar credenciales de las cuentas nuevas ({credenciales.length})
              </Button>
            )}
            <div className="max-h-72 overflow-auto rounded-md border">
              <table className="w-full text-xs" data-testid="resultado-importacion">
                <thead className="sticky top-0 bg-muted text-left">
                  <tr>
                    <th className="px-2 py-1">Línea</th>
                    <th className="px-2 py-1">Alumno</th>
                    <th className="px-2 py-1">Resultado</th>
                  </tr>
                </thead>
                <tbody>
                  {resultado.resultados.map((r) => (
                    <tr key={r.linea} className="border-t">
                      <td className="px-2 py-1 tabular-nums">{r.linea}</td>
                      <td className="px-2 py-1">{r.nombre || "—"} <span className="text-muted-foreground">{r.email}</span></td>
                      <td className={cn("px-2 py-1", r.estado === "error" && "text-red-700")}>
                        {r.estado === "error"
                          ? r.error
                          : r.estado === "creado"
                            ? `Cuenta creada y matriculada en ${r.aula}${r.generada ? " (contraseña generada)" : ""}`
                            : r.estado === "matriculado"
                              ? `Ya tenía cuenta: matriculado en ${r.aula}`
                              : `Ya estaba matriculado en ${r.aula}`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
