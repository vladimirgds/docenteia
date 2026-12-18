// Marca de Next.js: si un componente de cliente importa este módulo, la
// compilación falla.
import "server-only";

import { prisma } from "@/lib/prisma";

import { crearAlmacenPrisma } from "./almacen-prisma.ts";

import {
  ingestaHabilitada,
  type DependenciasRutaIngesta,
  type EventoAuditoriaIngesta,
  type UsuarioSesion,
} from "./admin-importacion.ts";
import type { AlmacenImportacion } from "./importacion-tipos.ts";
import { validarPaqueteCurricular } from "./servidor.ts";

/**
 * CABLEADO DEL SERVIDOR PARA LAS RUTAS /api/admin/ingesta/* (T7).
 *
 * - La bandera se lee del entorno DEL SERVIDOR en cada petición
 *   (`INGESTA_CURRICULAR_HABILITADA`); el navegador no la ve ni la cambia.
 * - El validador es el puente T4 (`validarPaqueteCurricular`): no hay un
 *   segundo validador.
 * - ALMACÉN: Prisma real (T18). El bloque A del esquema (`PaqueteCurricular`,
 *   `paqueteId`…) lo aprobó el cliente el 14-12-2026 y está en la migración
 *   `20261215100000_paquetes_curriculares`. El cliente generado encaja en
 *   `ClientePrismaImportacion` sin `as any` (lo comprueba
 *   `qa/ingesta-tipos-prisma.mjs`). La función sigue APAGADA salvo que el
 *   servidor tenga `INGESTA_CURRICULAR_HABILITADA=true`.
 * - Auditoría: `LogAuditoria` (ya existe). Sólo metadatos; nunca el paquete.
 */

const ALMACEN: AlmacenImportacion = crearAlmacenPrisma(prisma);

const ACCIONES: Record<string, string> = {
  "previsualizar:importable": "INGESTA_PREVISUALIZADA",
  "previsualizar:duplicado": "INGESTA_PREVISUALIZADA",
  "importar:importado": "INGESTA_IMPORTADA",
  "importar:duplicado": "INGESTA_SIN_CAMBIOS",
};

export function accionAuditoria(e: Pick<EventoAuditoriaIngesta, "operacion" | "estado">): string {
  return ACCIONES[`${e.operacion}:${e.estado}`] ?? (e.estado === "rechazado" ? "INGESTA_RECHAZADA" : "INGESTA_FALLIDA");
}

async function auditar(e: EventoAuditoriaIngesta): Promise<void> {
  await prisma.logAuditoria.create({
    data: {
      usuarioId: e.usuarioId,
      accion: accionAuditoria(e),
      entidad: "PaqueteCurricular",
      // El hash identifica el archivo sin guardar su contenido.
      entidadId: e.sha256 ?? "sin_hash",
      datosNuevos: {
        operacion: e.operacion,
        estado: e.estado,
        codigo: e.codigo,
        sha256: e.sha256,
        codigoPaquete: e.codigoPaquete,
        capituloId: e.capituloId,
        competenciaId: e.competenciaId,
        origenCapitulo: e.origenCapitulo,
        version: e.version,
        cuando: e.cuando.toISOString(),
      },
    },
  });
}

export function dependenciasIngesta(usuario: UsuarioSesion | null): DependenciasRutaIngesta {
  return {
    usuario,
    habilitada: ingestaHabilitada(process.env),
    validar: validarPaqueteCurricular,
    almacen: ALMACEN,
    auditar,
    // Registro operativo: sólo evento, código y hash (nunca contenido).
    registrar: (e) => console.info("[ingesta-t7]", e.evento, e.codigo, e.sha256 ?? "-"),
  };
}
