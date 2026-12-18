"use client";

import type { EtapaEducativa } from "@prisma/client";
import Link from "next/link";
import { useEffect, useState, useTransition } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { pedir } from "@/lib/docente/cliente";
import { ConfirmarEliminacion } from "@/components/admin/confirmar-eliminacion";
import { ETAPAS, etiquetaCurso } from "@/lib/curriculo/etapas";
import { ROLES, ETIQUETA_ROL } from "@/lib/rbac";
import { cn } from "@/lib/utils";

interface MatriculaVista {
  institucion: string;
  grado: number;
  seccion: string;
  aula: string;
  origen: "CODIGO_INVITACION" | "ADMIN" | "DOCENTE";
}

// Observación del cliente, cierre HITO 4: "auditar la vía de enrolamiento
// del estudiante". Se muestra junto a cada matrícula, sin que el admin
// tenga que ir hasta /admin/auditoria para algo que ya está mirando aquí.
const ETIQUETA_ORIGEN: Record<MatriculaVista["origen"], string> = {
  CODIGO_INVITACION: "código",
  ADMIN: "admin",
  DOCENTE: "docente",
};

interface UsuarioVista {
  id: string;
  nombre: string;
  email: string;
  /** Bloque B (T22): DNI de 8 dígitos, si lo tiene. */
  dni?: string | null;
  rol: (typeof ROLES)[number];
  activo: boolean;
  creadoEn: string;
  institucionId: string | null;
  institucion: string | null;
  // Optativo: la respuesta de PATCH /api/admin/usuarios/[id] no lo trae de
  // vuelta (sólo cambia activo/rol/institución), así que la fila se queda
  // sin este dato hasta el próximo `cargar()` —nunca se inventa una lista
  // vacía donde podría haber matrículas reales—.
  matriculas?: MatriculaVista[];
}

interface AulaParaMatricular {
  id: string;
  nombre: string;
  etapa: EtapaEducativa | null;
  grado: number;
  seccion: string;
  activa: boolean;
  institucionId: string;
}

interface Props {
  /** El id de quien está viendo el panel: sus propios controles se desactivan. */
  miPropioId: string;
  /**
   * El colegio activo del panel (ver `lib/admin/colegio-activo.ts`). Con él,
   * la lista, los selectores de institución y de aula, y las altas quedan
   * dentro de ese colegio.
   */
  colegio?: { id: string; nombre: string } | null;
}

// Mismo criterio que `rolUsaInstitucion` en lib/admin/usuarios.ts: un
// SUPERADMIN también puede vincularse a un colegio, para crear aulas o
// entrar a un panel institucional con su propia cuenta.
const USA_INSTITUCION = new Set(["DOCENTE", "DIRECTOR", "GESTOR", "SUPERADMIN"]);

/**
 * "3.B Control de Accesos y Gestión de Usuarios" (HITO 4 — cierre PMV2):
 * listado filtrable por rol, activar/suspender, reasignar rol, vincular a
 * una institución.
 */
/** Respuesta de GET /api/admin/usuarios/[id] (ver `analizarUsuario`). */
interface AnalisisEliminarUsuario {
  usuario: { activo: boolean };
  conHistorial: boolean;
  historialLegible: string[];
  efectos: { matriculas: number; aulasComoTitular: number; contenidoCreado: number };
}

export function GestorUsuarios({ miPropioId, colegio = null }: Props) {
  const [usuarios, setUsuarios] = useState<UsuarioVista[] | "cargando">("cargando");
  const [instituciones, setInstituciones] = useState<{ id: string; nombre: string }[]>([]);
  const [aulas, setAulas] = useState<AulaParaMatricular[]>([]);
  const [filtroRol, setFiltroRol] = useState("");
  const [filtroInstitucion, setFiltroInstitucion] = useState(colegio?.id ?? "");
  const [busqueda, setBusqueda] = useState("");
  const [aviso, setAviso] = useState<{ tono: "ok" | "mal"; texto: string } | null>(null);
  const [guardando, setGuardando] = useState<string | null>(null);
  const [, iniciar] = useTransition();

  const cargar = () => {
    setUsuarios("cargando");
    iniciar(async () => {
      const parametros = new URLSearchParams();
      if (filtroRol) parametros.set("rol", filtroRol);
      if (filtroInstitucion) parametros.set("institucion", filtroInstitucion);
      if (busqueda.trim()) parametros.set("q", busqueda.trim());
      const r = await pedir<{ usuarios: UsuarioVista[]; instituciones: { id: string; nombre: string }[] }>(
        `/api/admin/usuarios?${parametros.toString()}`,
      );
      if (r.ok) {
        setUsuarios(r.datos.usuarios);
        setInstituciones(r.datos.instituciones);
      } else {
        setUsuarios([]);
        setAviso({ tono: "mal", texto: r.error });
      }
    });
  };

  // Las aulas disponibles para matricular alumnos (requisito del cliente:
  // "para el alumno, la interfaz debe permitir seleccionar la Institución y,
  // a partir de ella, desplegar el selector de su Aula correspondiente").
  // Independiente de `cargar()` —no depende de los filtros de la tabla de
  // usuarios—, así que se pide una sola vez, al montar.
  useEffect(() => {
    iniciar(async () => {
      const r = await pedir<{ aulas: AulaParaMatricular[] }>("/api/admin/aulas");
      if (r.ok) setAulas(r.datos.aulas);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Se recarga cuando cambian los filtros —con un pequeño respiro para la
  // búsqueda de texto, que si no dispara una petición por cada tecla—.
  useEffect(() => {
    const t = setTimeout(cargar, busqueda ? 300 : 0);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filtroRol, filtroInstitucion, busqueda]);

  // Con un colegio activo, sólo él se ofrece para vincular o matricular, y
  // sólo sus aulas.
  const institucionesVisibles = colegio ? [{ id: colegio.id, nombre: colegio.nombre }] : instituciones;
  const aulasVisibles = colegio ? aulas.filter((a) => a.institucionId === colegio.id) : aulas;

  // Un docente, director o gestor creado con un colegio activo nace ya
  // vinculado a él (mismo PATCH que el selector de la tabla, así queda
  // también en la auditoría).
  const vincularAlColegio = async (usuarioId: string): Promise<string | null> => {
    if (!colegio) return null;
    const r = await pedir(`/api/admin/usuarios/${usuarioId}`, { metodo: "PATCH", cuerpo: { institucionId: colegio.id } });
    return r.ok ? null : r.error;
  };

  const actualizar = async (id: string, cambios: Record<string, unknown>) => {
    setGuardando(id);
    const r = await pedir<{ usuario: UsuarioVista }>(`/api/admin/usuarios/${id}`, {
      metodo: "PATCH",
      cuerpo: cambios,
    });
    setGuardando(null);
    if (!r.ok) {
      setAviso({ tono: "mal", texto: r.error });
      return;
    }
    // `r.datos.usuario` no trae `matriculas` de vuelta —PATCH sólo cambia
    // activo/rol/institución—, así que se conserva la que ya tenía la fila en
    // vez de perderla al fusionar.
    setUsuarios((us) =>
      us === "cargando" ? us : us.map((u) => (u.id === id ? { ...r.datos.usuario, matriculas: u.matriculas } : u)),
    );
    setAviso(null);
  };

  // ── Eliminar una cuenta (pedido de Virrey, 18-12-2026) ─────────────────
  // Sin historial se borra; con historial, el servidor responde 409 y aquí se
  // ofrece darla de baja (suspenderla), que conserva entregas y progreso. Ver
  // la regla en `lib/admin/eliminacion.ts`.
  const [eliminando, setEliminando] = useState<UsuarioVista | null>(null);
  const [analisisEliminar, setAnalisisEliminar] = useState<AnalisisEliminarUsuario | null>(null);
  const [errorEliminar, setErrorEliminar] = useState<string | null>(null);
  const [ocupadoEliminar, setOcupadoEliminar] = useState(false);

  const abrirEliminar = async (u: UsuarioVista) => {
    setEliminando(u);
    setAnalisisEliminar(null);
    setErrorEliminar(null);
    const r = await pedir<AnalisisEliminarUsuario>(`/api/admin/usuarios/${u.id}`);
    if (r.ok) setAnalisisEliminar(r.datos);
    else setErrorEliminar(r.error);
  };
  const cerrarEliminar = () => {
    setEliminando(null);
    setAnalisisEliminar(null);
    setErrorEliminar(null);
  };
  const eliminarUsuario = async (confirmacion: string) => {
    if (!eliminando) return;
    setOcupadoEliminar(true);
    const r = await pedir<{ eliminado: { nombre: string } }>(`/api/admin/usuarios/${eliminando.id}`, {
      metodo: "DELETE",
      cuerpo: { confirmacion },
    });
    setOcupadoEliminar(false);
    if (!r.ok) {
      setErrorEliminar(r.error);
      return;
    }
    const id = eliminando.id;
    setUsuarios((us) => (us === "cargando" ? us : us.filter((x) => x.id !== id)));
    setAviso({ tono: "ok", texto: `Se eliminó la cuenta de ${r.datos.eliminado.nombre}. Queda registrado en Auditoría.` });
    cerrarEliminar();
  };
  const darDeBaja = async () => {
    if (!eliminando) return;
    const u = eliminando;
    setOcupadoEliminar(true);
    await actualizar(u.id, { activo: false });
    setOcupadoEliminar(false);
    cerrarEliminar();
    setAviso({
      tono: "ok",
      texto: `${u.nombre} quedó dado de baja (cuenta suspendida): ya no puede entrar y su historial se conserva. Queda registrado en Auditoría.`,
    });
  };

  // ── Matricular un alumno en un aula, desde la institución (requisito del ──
  // cliente): el alumno no tiene `institucionId` propio —ver `USA_INSTITUCION`
  // y el comentario de `rolUsaInstitucion`—, la tiene por aula, así que aquí
  // se elige institución sólo para ACOTAR qué aulas mostrar en el segundo
  // selector; lo que de verdad se guarda es la matrícula (POST, igual que
  // hace /admin/aulas con "Matricular").
  const [matriculando, setMatriculando] = useState<Record<string, { institucionId: string; aulaId: string }>>({});
  const seleccionVacia = { institucionId: colegio?.id ?? "", aulaId: "" };

  const matricularAlumno = (estudianteId: string, aulaId: string) => {
    setGuardando(estudianteId);
    iniciar(async () => {
      const r = await pedir("/api/admin/matriculas", { metodo: "POST", cuerpo: { estudianteId, aulaId } });
      setGuardando(null);
      if (r.ok) {
        setMatriculando((m) => ({ ...m, [estudianteId]: seleccionVacia }));
        setAviso({ tono: "ok", texto: "Alumno matriculado." });
        cargar();
      } else {
        setAviso({ tono: "mal", texto: r.error });
      }
    });
  };

  // ── Formulario de Docentes (checklist actualizado): entidad maestra, ──────
  // independiente de a qué institución o a qué aula vaya a parar —eso se
  // decide después, aquí mismo (institución) o en /admin/aulas (aula)—.
  const [creandoDocente, setCreandoDocente] = useState(false);
  const [nuevoDocente, setNuevoDocente] = useState({ nombre: "", email: "", dni: "", password: "" });
  const [guardandoAlta, setGuardandoAlta] = useState(false);

  const crearDocente = () => {
    if (!nuevoDocente.nombre.trim()) return setAviso({ tono: "mal", texto: "El docente necesita un nombre." });
    if (!nuevoDocente.email.trim()) return setAviso({ tono: "mal", texto: "El docente necesita un correo." });
    if (nuevoDocente.password.length < 8) {
      return setAviso({ tono: "mal", texto: "La contraseña debe tener al menos 8 caracteres." });
    }
    setGuardandoAlta(true);
    iniciar(async () => {
      const r = await pedir<{ usuario: { id: string } }>("/api/admin/usuarios", {
        metodo: "POST",
        cuerpo: { ...nuevoDocente, nombre: nuevoDocente.nombre.trim(), email: nuevoDocente.email.trim(), rol: "DOCENTE" },
      });
      const errorVinculo = r.ok ? await vincularAlColegio(r.datos.usuario.id) : null;
      setGuardandoAlta(false);
      if (r.ok) {
        setNuevoDocente({ nombre: "", email: "", dni: "", password: "" });
        setCreandoDocente(false);
        setAviso(
          errorVinculo
            ? { tono: "mal", texto: `Docente "${nuevoDocente.nombre.trim()}" creado, pero no se pudo vincular al colegio: ${errorVinculo}` }
            : {
                tono: "ok",
                texto: colegio
                  ? `Docente "${nuevoDocente.nombre.trim()}" creado en ${colegio.nombre}.`
                  : `Docente "${nuevoDocente.nombre.trim()}" creado. Vincúlalo a una institución en la tabla de abajo.`,
              },
        );
        cargar();
      } else {
        setAviso({ tono: "mal", texto: r.error });
      }
    });
  };

  // ── Formulario de Directores: mismos tres campos que el de Docentes —la ──
  // institución se vincula después, en la tabla de abajo, igual que ya hace
  // un docente—. SUPERADMIN se queda fuera a propósito: ver el comentario de
  // `crearUsuarioSchema`.
  // El gestor académico (ronda 6) usa este mismo formulario: mismos tres
  // campos, y también se vincula a su colegio en la tabla de abajo.
  const [creandoDirector, setCreandoDirector] = useState(false);
  const [cargoNuevo, setCargoNuevo] = useState<"DIRECTOR" | "GESTOR">("DIRECTOR");
  const nombreCargo = cargoNuevo === "GESTOR" ? "gestor académico" : "director";
  const [nuevoDirector, setNuevoDirector] = useState({ nombre: "", email: "", dni: "", password: "" });

  const crearDirector = () => {
    if (!nuevoDirector.nombre.trim()) return setAviso({ tono: "mal", texto: `El ${nombreCargo} necesita un nombre.` });
    if (!nuevoDirector.email.trim()) return setAviso({ tono: "mal", texto: `El ${nombreCargo} necesita un correo.` });
    if (nuevoDirector.password.length < 8) {
      return setAviso({ tono: "mal", texto: "La contraseña debe tener al menos 8 caracteres." });
    }
    setGuardandoAlta(true);
    iniciar(async () => {
      const r = await pedir<{ usuario: { id: string } }>("/api/admin/usuarios", {
        metodo: "POST",
        cuerpo: { ...nuevoDirector, nombre: nuevoDirector.nombre.trim(), email: nuevoDirector.email.trim(), rol: cargoNuevo },
      });
      const errorVinculo = r.ok ? await vincularAlColegio(r.datos.usuario.id) : null;
      setGuardandoAlta(false);
      if (r.ok) {
        const cargo = cargoNuevo === "GESTOR" ? "Gestor académico" : "Director";
        setNuevoDirector({ nombre: "", email: "", dni: "", password: "" });
        setCreandoDirector(false);
        setAviso(
          errorVinculo
            ? { tono: "mal", texto: `${cargo} "${nuevoDirector.nombre.trim()}" creado, pero no se pudo vincular al colegio: ${errorVinculo}` }
            : {
                tono: "ok",
                texto: colegio
                  ? `${cargo} "${nuevoDirector.nombre.trim()}" creado en ${colegio.nombre}.`
                  : `${cargo} "${nuevoDirector.nombre.trim()}" creado. Vincúlalo a una institución en la tabla de abajo.`,
              },
        );
        cargar();
      } else {
        setAviso({ tono: "mal", texto: r.error });
      }
    });
  };

  // Los colegios (alta, edición, ubicación y logo) tienen su propio módulo,
  // /admin/colegios: «Crear colegio» lleva allí con el formulario ya abierto.

  // ── Formulario de Alumnos: entidad maestra, con su etapa/curso ya ────────
  // listos de una vez si el administrador los sabe —si no, el propio
  // alumno los completa en su primer inicio de sesión—.
  const [creandoAlumno, setCreandoAlumno] = useState(false);
  const [nuevoAlumno, setNuevoAlumno] = useState({ nombre: "", email: "", dni: "", password: "", etapa: "", curso: "" });
  // Con un colegio activo, el alumno se matricula al crearlo en un aula de
  // ese colegio: es la matrícula la que lo hace «del colegio» (no tiene
  // `institucionId` propio), y sin ella no aparecería en esta lista.
  const [aulaNuevoAlumno, setAulaNuevoAlumno] = useState("");

  const etapaDelAlumno = ETAPAS.find((e) => e.valor === nuevoAlumno.etapa);

  const crearAlumno = () => {
    if (!nuevoAlumno.nombre.trim()) return setAviso({ tono: "mal", texto: "El alumno necesita un nombre." });
    if (!nuevoAlumno.email.trim()) return setAviso({ tono: "mal", texto: "El alumno necesita un correo." });
    if (nuevoAlumno.password.length < 8) {
      return setAviso({ tono: "mal", texto: "La contraseña debe tener al menos 8 caracteres." });
    }
    setGuardandoAlta(true);
    iniciar(async () => {
      const r = await pedir<{ usuario: { id: string } }>("/api/admin/usuarios", {
        metodo: "POST",
        cuerpo: {
          nombre: nuevoAlumno.nombre.trim(),
          email: nuevoAlumno.email.trim(),
          dni: nuevoAlumno.dni.trim(),
          password: nuevoAlumno.password,
          rol: "ESTUDIANTE",
          ...(nuevoAlumno.etapa ? { etapa: nuevoAlumno.etapa } : {}),
          ...(nuevoAlumno.etapa && nuevoAlumno.curso ? { curso: Number(nuevoAlumno.curso) } : {}),
        },
      });
      const m =
        r.ok && colegio && aulaNuevoAlumno
          ? await pedir("/api/admin/matriculas", { metodo: "POST", cuerpo: { estudianteId: r.datos.usuario.id, aulaId: aulaNuevoAlumno } })
          : null;
      setGuardandoAlta(false);
      if (r.ok) {
        const nombre = nuevoAlumno.nombre.trim();
        setNuevoAlumno({ nombre: "", email: "", dni: "", password: "", etapa: "", curso: "" });
        setAulaNuevoAlumno("");
        setCreandoAlumno(false);
        setAviso(
          !colegio
            ? { tono: "ok", texto: `Alumno "${nombre}" creado.` }
            : m && !m.ok
              ? { tono: "mal", texto: `Alumno "${nombre}" creado, pero no se pudo matricular: ${m.error}` }
              : m
                ? { tono: "ok", texto: `Alumno "${nombre}" creado y matriculado en ${colegio.nombre}.` }
                : {
                    tono: "ok",
                    texto: `Alumno "${nombre}" creado, sin aula: no aparecerá en ${colegio.nombre} hasta que lo matricules (búscalo en «Aulas» → «Matricular»).`,
                  },
        );
        cargar();
      } else {
        setAviso({ tono: "mal", texto: r.error });
      }
    });
  };

  return (
    <div className="space-y-4">
      {aviso && (
        <div
          role="status"
          className={cn(
            "rounded-md border px-4 py-3 text-sm",
            aviso.tono === "ok"
              ? "border-emerald-600/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300"
              : "border-destructive/30 bg-destructive/10 text-destructive",
          )}
        >
          {aviso.texto}
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        <Button variant="outline" size="sm" onClick={() => setCreandoDocente((v) => !v)}>
          {creandoDocente ? "Cancelar" : "Crear docente"}
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            setCreandoDirector((v) => !(v && cargoNuevo === "DIRECTOR"));
            setCargoNuevo("DIRECTOR");
          }}
        >
          {creandoDirector && cargoNuevo === "DIRECTOR" ? "Cancelar" : "Crear director"}
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            setCreandoDirector((v) => !(v && cargoNuevo === "GESTOR"));
            setCargoNuevo("GESTOR");
          }}
        >
          {creandoDirector && cargoNuevo === "GESTOR" ? "Cancelar" : "Crear gestor académico"}
        </Button>
        <Button variant="outline" size="sm" onClick={() => setCreandoAlumno((v) => !v)}>
          {creandoAlumno ? "Cancelar" : "Crear alumno"}
        </Button>
        <Button asChild variant="outline" size="sm">
          <Link href="/admin/colegios?nuevo=1">Crear colegio</Link>
        </Button>
      </div>

      {creandoDocente && (
        <Card>
          <CardContent className="space-y-3 pt-6">
            <p className="text-sm font-medium">Formulario de Docentes</p>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-docente-nombre">Nombre</Label>
                <Input
                  id="nuevo-docente-nombre"
                  value={nuevoDocente.nombre}
                  onChange={(e) => setNuevoDocente({ ...nuevoDocente, nombre: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-docente-email">Correo</Label>
                <Input
                  id="nuevo-docente-email"
                  type="email"
                  placeholder="docente@colegio.edu"
                  value={nuevoDocente.email}
                  onChange={(e) => setNuevoDocente({ ...nuevoDocente, email: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-docente-dni">DNI (opcional)</Label>
                <Input
                  id="nuevo-docente-dni"
                  inputMode="numeric"
                  maxLength={8}
                  placeholder="8 dígitos"
                  value={nuevoDocente.dni}
                  onChange={(e) => setNuevoDocente({ ...nuevoDocente, dni: e.target.value.replace(/\D/g, "") })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-docente-password">Contraseña</Label>
                <Input
                  id="nuevo-docente-password"
                  type="password"
                  placeholder="Al menos 8 caracteres"
                  value={nuevoDocente.password}
                  onChange={(e) => setNuevoDocente({ ...nuevoDocente, password: e.target.value })}
                />
              </div>
            </div>
            <Button onClick={crearDocente} disabled={guardandoAlta}>
              Crear docente
            </Button>
          </CardContent>
        </Card>
      )}

      {creandoDirector && (
        <Card>
          <CardContent className="space-y-3 pt-6">
            <p className="text-sm font-medium">{cargoNuevo === "GESTOR" ? "Formulario de Gestores académicos" : "Formulario de Directores"}</p>
            {cargoNuevo === "GESTOR" && (
              <p className="text-xs text-muted-foreground">
                Crea aulas, registra docentes y matricula o importa alumnos de su colegio. No ve calificaciones, progreso ni libretas.
              </p>
            )}
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-director-nombre">Nombre</Label>
                <Input
                  id="nuevo-director-nombre"
                  value={nuevoDirector.nombre}
                  onChange={(e) => setNuevoDirector({ ...nuevoDirector, nombre: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-director-email">Correo</Label>
                <Input
                  id="nuevo-director-email"
                  type="email"
                  placeholder={cargoNuevo === "GESTOR" ? "gestion@colegio.edu" : "director@colegio.edu"}
                  value={nuevoDirector.email}
                  onChange={(e) => setNuevoDirector({ ...nuevoDirector, email: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-director-dni">DNI (opcional)</Label>
                <Input
                  id="nuevo-director-dni"
                  inputMode="numeric"
                  maxLength={8}
                  placeholder="8 dígitos"
                  value={nuevoDirector.dni}
                  onChange={(e) => setNuevoDirector({ ...nuevoDirector, dni: e.target.value.replace(/\D/g, "") })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-director-password">Contraseña</Label>
                <Input
                  id="nuevo-director-password"
                  type="password"
                  placeholder="Al menos 8 caracteres"
                  value={nuevoDirector.password}
                  onChange={(e) => setNuevoDirector({ ...nuevoDirector, password: e.target.value })}
                />
              </div>
            </div>
            <Button onClick={crearDirector} disabled={guardandoAlta}>
              {cargoNuevo === "GESTOR" ? "Crear gestor académico" : "Crear director"}
            </Button>
          </CardContent>
        </Card>
      )}

      {creandoAlumno && (
        <Card>
          <CardContent className="space-y-3 pt-6">
            <p className="text-sm font-medium">Formulario de Alumnos</p>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-alumno-nombre">Nombre</Label>
                <Input
                  id="nuevo-alumno-nombre"
                  value={nuevoAlumno.nombre}
                  onChange={(e) => setNuevoAlumno({ ...nuevoAlumno, nombre: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-alumno-email">Correo</Label>
                <Input
                  id="nuevo-alumno-email"
                  type="email"
                  placeholder="alumno@correo.com"
                  value={nuevoAlumno.email}
                  onChange={(e) => setNuevoAlumno({ ...nuevoAlumno, email: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-alumno-dni">DNI (opcional)</Label>
                <Input
                  id="nuevo-alumno-dni"
                  inputMode="numeric"
                  maxLength={8}
                  placeholder="8 dígitos"
                  value={nuevoAlumno.dni}
                  onChange={(e) => setNuevoAlumno({ ...nuevoAlumno, dni: e.target.value.replace(/\D/g, "") })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-alumno-password">Contraseña</Label>
                <Input
                  id="nuevo-alumno-password"
                  type="password"
                  placeholder="Al menos 8 caracteres"
                  value={nuevoAlumno.password}
                  onChange={(e) => setNuevoAlumno({ ...nuevoAlumno, password: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="nuevo-alumno-etapa">Etapa (opcional)</Label>
                <Select
                  id="nuevo-alumno-etapa"
                  value={nuevoAlumno.etapa}
                  onChange={(e) => setNuevoAlumno({ ...nuevoAlumno, etapa: e.target.value, curso: "" })}
                >
                  <option value="">Sin definir —lo elige el alumno</option>
                  {ETAPAS.map((e) => (
                    <option key={e.valor} value={e.valor}>
                      {e.nombre}
                    </option>
                  ))}
                </Select>
              </div>
              {etapaDelAlumno && (
                <div className="space-y-1.5">
                  <Label htmlFor="nuevo-alumno-curso">{etapaDelAlumno.unidad}</Label>
                  <Select
                    id="nuevo-alumno-curso"
                    value={nuevoAlumno.curso}
                    onChange={(e) => setNuevoAlumno({ ...nuevoAlumno, curso: e.target.value })}
                  >
                    <option value="">Elige uno</option>
                    {Array.from({ length: etapaDelAlumno.cursos }, (_, i) => i + 1).map((c) => (
                      <option key={c} value={c}>
                        {c}.º {etapaDelAlumno.unidad}
                      </option>
                    ))}
                  </Select>
                </div>
              )}
              {colegio && (
                <div className="space-y-1.5">
                  <Label htmlFor="nuevo-alumno-aula">Aula en {colegio.nombre}</Label>
                  <Select id="nuevo-alumno-aula" value={aulaNuevoAlumno} onChange={(e) => setAulaNuevoAlumno(e.target.value)}>
                    <option value="">Sin aula por ahora</option>
                    {aulasVisibles
                      .filter((a) => a.activa)
                      .map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.etapa ? etiquetaCurso(a.etapa, a.grado) : `${a.grado}.º`} {a.seccion} — {a.nombre}
                        </option>
                      ))}
                  </Select>
                </div>
              )}
            </div>
            <Button onClick={crearAlumno} disabled={guardandoAlta}>
              Crear alumno
            </Button>
          </CardContent>
        </Card>
      )}

      <div className="flex flex-wrap items-end gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="filtro-rol">Rol</Label>
          <Select id="filtro-rol" value={filtroRol} onChange={(e) => setFiltroRol(e.target.value)}>
            <option value="">Todos los roles</option>
            {ROLES.map((r) => (
              <option key={r} value={r}>
                {ETIQUETA_ROL[r]}
              </option>
            ))}
          </Select>
        </div>
        {colegio ? (
          <div className="space-y-1.5">
            <Label>Colegio</Label>
            <p className="flex h-9 items-center text-sm font-medium" data-testid="filtro-colegio-fijo">
              {colegio.nombre}
            </p>
          </div>
        ) : (
          <div className="space-y-1.5">
            <Label htmlFor="filtro-institucion">Colegio</Label>
            <Select
              id="filtro-institucion"
              value={filtroInstitucion}
              onChange={(e) => setFiltroInstitucion(e.target.value)}
            >
              <option value="">Todos los colegios</option>
              {instituciones.map((i) => (
                <option key={i.id} value={i.id}>
                  {i.nombre}
                </option>
              ))}
            </Select>
          </div>
        )}
        <div className="space-y-1.5">
          <Label htmlFor="filtro-busqueda">Buscar</Label>
          <Input
            id="filtro-busqueda"
            placeholder="Nombre o correo"
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
            className="w-64"
          />
        </div>
      </div>

      {usuarios === "cargando" ? (
        <p className="text-sm text-muted-foreground">Cargando…</p>
      ) : usuarios.length === 0 ? (
        <p className="text-sm text-muted-foreground">No hay usuarios que coincidan con el filtro.</p>
      ) : (
        <div className="overflow-x-auto rounded-md border">
          <table className="w-full text-sm">
            <thead className="bg-muted/50 text-left text-xs uppercase text-muted-foreground">
              <tr>
                <th className="px-3 py-2">Nombre</th>
                <th className="px-3 py-2">Correo</th>
                <th className="px-3 py-2">Rol</th>
                <th className="px-3 py-2">Institución</th>
                <th className="px-3 py-2">Acceso</th>
                <th className="px-3 py-2">
                  <span className="sr-only">Eliminar</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {usuarios.map((u) => {
                const esUnoMismo = u.id === miPropioId;
                return (
                  <tr key={u.id} className="border-t">
                    <td className="px-3 py-2 font-medium">
                      {u.nombre}
                      {esUnoMismo && (
                        <Badge variant="contorno" className="ml-2 text-[0.65rem]">
                          tú
                        </Badge>
                      )}
                    </td>
                    <td className="px-3 py-2 text-muted-foreground">
                      {u.email}
                      <div className="text-xs">
                        {u.dni ? `DNI ${u.dni}` : "Sin DNI"}{" "}
                        <button
                          type="button"
                          className="text-primary hover:underline disabled:opacity-50"
                          disabled={guardando === u.id}
                          data-testid="editar-dni"
                          onClick={() => {
                            const valor = window.prompt(`DNI de ${u.nombre} (8 dígitos; vacío para quitarlo):`, u.dni ?? "");
                            if (valor !== null) void actualizar(u.id, { dni: valor.trim() });
                          }}
                        >
                          {u.dni ? "cambiar" : "añadir"}
                        </button>
                      </div>
                    </td>
                    <td className="px-3 py-2">
                      <Select
                        value={u.rol}
                        disabled={esUnoMismo || guardando === u.id}
                        onChange={(e) => actualizar(u.id, { rol: e.target.value })}
                        className="h-8 py-0 text-xs"
                      >
                        {ROLES.map((r) => (
                          <option key={r} value={r}>
                            {ETIQUETA_ROL[r]}
                          </option>
                        ))}
                      </Select>
                    </td>
                    <td className="px-3 py-2">
                      {USA_INSTITUCION.has(u.rol) ? (
                        <Select
                          value={u.institucionId ?? ""}
                          disabled={guardando === u.id}
                          onChange={(e) => actualizar(u.id, { institucionId: e.target.value || null })}
                          className="h-8 py-0 text-xs"
                        >
                          <option value="">Sin institución</option>
                          {institucionesVisibles.map((i) => (
                            <option key={i.id} value={i.id}>
                              {i.nombre}
                            </option>
                          ))}
                        </Select>
                      ) : (
                        (() => {
                          const seleccion = matriculando[u.id] ?? seleccionVacia;
                          const aulasDeLaInstitucion = aulasVisibles.filter(
                            (a) => a.institucionId === seleccion.institucionId && a.activa,
                          );
                          return (
                            <div className="space-y-1.5">
                              {u.matriculas && u.matriculas.length > 0 && (
                                <ul className="space-y-0.5 text-xs text-muted-foreground">
                                  {u.matriculas.map((m, i) => (
                                    <li key={i}>
                                      {m.institucion} · {m.grado}.º {m.seccion}{" "}
                                      <span className="text-[0.65rem]">({ETIQUETA_ORIGEN[m.origen]})</span>
                                    </li>
                                  ))}
                                </ul>
                              )}
                              <div className="flex flex-wrap gap-1.5">
                                <Select
                                  value={seleccion.institucionId}
                                  disabled={guardando === u.id}
                                  onChange={(e) =>
                                    setMatriculando((m) => ({
                                      ...m,
                                      [u.id]: { institucionId: e.target.value, aulaId: "" },
                                    }))
                                  }
                                  className="h-8 py-0 text-xs"
                                >
                                  <option value="">Matricular en…</option>
                                  {institucionesVisibles.map((i) => (
                                    <option key={i.id} value={i.id}>
                                      {i.nombre}
                                    </option>
                                  ))}
                                </Select>
                                {seleccion.institucionId && (
                                  <Select
                                    value={seleccion.aulaId}
                                    disabled={guardando === u.id}
                                    onChange={(e) => {
                                      const aulaId = e.target.value;
                                      setMatriculando((m) => ({ ...m, [u.id]: { ...seleccion, aulaId } }));
                                      if (aulaId) matricularAlumno(u.id, aulaId);
                                    }}
                                    className="h-8 py-0 text-xs"
                                  >
                                    <option value="">Elige el aula</option>
                                    {aulasDeLaInstitucion.map((a) => (
                                      <option key={a.id} value={a.id}>
                                        {a.etapa ? etiquetaCurso(a.etapa, a.grado) : `${a.grado}.º`} {a.seccion} —{" "}
                                        {a.nombre}
                                      </option>
                                    ))}
                                  </Select>
                                )}
                              </div>
                              {seleccion.institucionId && aulasDeLaInstitucion.length === 0 && (
                                <p className="text-xs text-muted-foreground">Esa institución no tiene aulas activas.</p>
                              )}
                            </div>
                          );
                        })()
                      )}
                    </td>
                    <td className="px-3 py-2">
                      <Button
                        size="sm"
                        variant={u.activo ? "outline" : "destructive"}
                        disabled={esUnoMismo || guardando === u.id}
                        onClick={() => actualizar(u.id, { activo: !u.activo })}
                      >
                        {u.activo ? "Activo" : "Suspendido"}
                      </Button>
                    </td>
                    <td className="px-3 py-2">
                      <Button
                        size="sm"
                        variant="ghost"
                        className="text-destructive hover:text-destructive"
                        disabled={esUnoMismo || guardando === u.id}
                        title={esUnoMismo ? "No puedes eliminar tu propia cuenta." : `Eliminar la cuenta de ${u.nombre}`}
                        data-testid="eliminar-usuario"
                        onClick={() => void abrirEliminar(u)}
                      >
                        Eliminar
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {eliminando && (
        <ConfirmarEliminacion
          titulo={`Eliminar la cuenta de ${eliminando.nombre}`}
          textoEsperado={eliminando.email}
          etiquetaCampo={`Para confirmar, escribe el correo de la cuenta: ${eliminando.email}`}
          ocupado={ocupadoEliminar}
          error={errorEliminar}
          bloqueo={
            analisisEliminar?.conHistorial
              ? `Esta cuenta tiene historial (${analisisEliminar.historialLegible.join(", ")}). Eliminarla lo borraría y dejaría huecos en los reportes del colegio, así que no se elimina. ${
                  analisisEliminar.usuario.activo
                    ? "Puedes darla de baja: ya no podrá entrar y su historial se conserva."
                    : "Ya está dada de baja (suspendida): no puede entrar y su historial se conserva."
                }`
              : null
          }
          alternativa={
            analisisEliminar?.conHistorial && analisisEliminar.usuario.activo
              ? { etiqueta: "Dar de baja (suspender)", onClick: () => void darDeBaja() }
              : null
          }
          onEliminar={(c) => void eliminarUsuario(c)}
          onCerrar={cerrarEliminar}
          detalle={
            analisisEliminar ? (
              <>
                <p>
                  {eliminando.email} · {ETIQUETA_ROL[eliminando.rol as keyof typeof ETIQUETA_ROL] ?? eliminando.rol}
                </p>
                {analisisEliminar.conHistorial ? null : (
                  <ul className="list-disc space-y-1 pl-5 text-muted-foreground">
                    <li>La cuenta se borra y ya no podrá entrar. Esto no se puede deshacer.</li>
                    {analisisEliminar.efectos.matriculas > 0 && (
                      <li>Deja de estar matriculado en {analisisEliminar.efectos.matriculas} aula(s).</li>
                    )}
                    {analisisEliminar.efectos.aulasComoTitular > 0 && (
                      <li>{analisisEliminar.efectos.aulasComoTitular} aula(s) que dirigía quedan sin docente titular.</li>
                    )}
                    {analisisEliminar.efectos.contenidoCreado > 0 && (
                      <li>
                        El contenido que escribió ({analisisEliminar.efectos.contenidoCreado}) se conserva, sin autor.
                      </li>
                    )}
                    <li>Queda registrado en Auditoría.</li>
                  </ul>
                )}
              </>
            ) : errorEliminar ? (
              <p className="text-muted-foreground">No se pudo comprobar la cuenta.</p>
            ) : null
          }
        />
      )}
    </div>
  );
}
