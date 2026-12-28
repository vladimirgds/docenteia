import Link from "next/link";
import { redirect } from "next/navigation";
import type { Metadata } from "next";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  ClipboardList,
  Clock,
  Flame,
  GraduationCap,
  ListChecks,
  PencilLine,
  Play,
  Presentation,
  Puzzle,
  Star,
  Trophy,
  type LucideIcon,
} from "lucide-react";

import { auth } from "@/auth";
import { prisma } from "@/lib/prisma";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { DESCRIPCION_NIVEL, ETIQUETA_NIVEL } from "@/lib/diagnostico/clasificar";
import { rachaDeDiasConsecutivos } from "@/lib/estudiante/racha";
import { cursoDelPerfil, describirCurso } from "@/lib/curriculo/etapas";
import { temasDisponiblesPara } from "@/lib/leccion/disponibles";
import { temasDesactivadosParaAlumno } from "@/lib/colegio/unidades";
import { dondeFichasDelAlumno } from "@/lib/docente/fichas-servidor";
import { dondeProcedimientosDelAlumno } from "@/lib/docente/procedimientos-servidor";
import { TEMAS_LECCION, type TemaLeccion } from "@/lib/leccion/temas";
import { Mascota } from "@/components/estudiante/mascota";
import { CuboRecomendado, EscenaPizarra, InsigniaLogro } from "@/components/estudiante/ilustraciones";

export const metadata: Metadata = { title: "Mi progreso" };

/*
 * EL PANEL DEL ALUMNO sigue el diseño verde que eligió el cliente
 * («MentorIA Math Learning Dashboard»): saludo, encabezado con la pizarra y
 * «Continuar aprendiendo», cuatro cifras, la tarjeta del tutor, «Mi ruta de
 * aprendizaje», actividad reciente, recomendación y logros. Todo sale de los
 * datos reales del alumno; nada es de ejemplo. Debajo, los accesos a cada
 * actividad con los textos de botón de siempre (las baterías de qa/ los usan).
 */

/** El glifo de cada tema en «Mi ruta de aprendizaje». */
const GLIFO_TEMA: Record<string, string> = {
  ARITMETICA: "+×",
  FRACCIONES: "½",
  ECUACIONES_LINEALES: "x=",
  FACTORIZACION: "( )",
  DERIVADAS: "f′",
};

/** Los accesos a cada actividad. Los textos de los botones no cambian. */
const ACTIVIDADES: { titulo: string; href: string; boton: string; icono: LucideIcon; tono: string }[] = [
  { titulo: "Lecciones", href: "/estudiante/leccion", boton: "Empezar una lección", icono: BookOpen, tono: "bg-[#e8f6eb] text-[#1f8a39]" },
  { titulo: "Explicaciones en la pizarra", href: "/estudiante/pizarra", boton: "Abrir la pizarra", icono: Presentation, tono: "bg-sky-50 text-sky-700" },
  { titulo: "Práctica guiada", href: "/estudiante/practica-guiada", boton: "Practicar paso a paso", icono: PencilLine, tono: "bg-amber-50 text-amber-700" },
  { titulo: "Métodos de tu profesor", href: "/estudiante/metodos", boton: "Practicar métodos", icono: ListChecks, tono: "bg-violet-50 text-violet-700" },
  { titulo: "Tareas asignadas", href: "/estudiante/tareas", boton: "Ver mis tareas", icono: ClipboardList, tono: "bg-rose-50 text-rose-700" },
];

const relativo = new Intl.RelativeTimeFormat("es", { numeric: "auto" });

/** «Hace 2 horas», «Ayer», «Hace 3 días»… con mayúscula inicial. */
function haceCuanto(fecha: Date, ahora: number): string {
  const min = Math.round((fecha.getTime() - ahora) / 60000);
  const texto =
    Math.abs(min) < 60
      ? relativo.format(Math.min(-1, min), "minute")
      : Math.abs(min) < 60 * 24
        ? relativo.format(Math.round(min / 60), "hour")
        : relativo.format(Math.round(min / (60 * 24)), "day");
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

const tarjeta = "rounded-3xl border border-[#dcefe0] bg-white/80 shadow-[0_18px_40px_-28px_rgba(20,90,39,0.45)] backdrop-blur";

/** Anillo de progreso (aciertos). */
function Anillo({ valor }: { valor: number | null }) {
  const r = 26;
  const c = 2 * Math.PI * r;
  const v = Math.max(0, Math.min(100, valor ?? 0));
  return (
    <span className="relative grid h-16 w-16 place-items-center">
      <svg viewBox="0 0 64 64" className="absolute inset-0 -rotate-90" aria-hidden="true">
        <circle cx="32" cy="32" r={r} fill="none" stroke="#e1f3e5" strokeWidth="7" />
        <circle cx="32" cy="32" r={r} fill="none" stroke="#2ca447" strokeWidth="7" strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - v / 100)} />
      </svg>
      <span className="text-sm font-extrabold text-slate-900">{valor == null ? "—" : `${Math.round(valor)}%`}</span>
    </span>
  );
}

/** Una de las cuatro cifras: icono grande, número, etiqueta y flecha. */
function Cifra({
  icono,
  valor,
  etiqueta,
  detalle,
  href,
  retraso,
}: {
  icono: React.ReactNode;
  valor: React.ReactNode;
  etiqueta: string;
  detalle: string;
  href: string;
  retraso: number;
}) {
  return (
    <Link
      href={href}
      className={`za-sube group flex flex-col gap-2 p-5 transition-all hover:-translate-y-0.5 hover:border-[#9fd9ab] ${tarjeta}`}
      style={{ animationDelay: `${retraso}ms` }}
    >
      {icono}
      <span className="text-3xl font-extrabold tabular-nums text-slate-900">{valor}</span>
      <span className="flex items-end justify-between gap-2">
        <span>
          <span className="block font-semibold leading-snug text-slate-800">{etiqueta}</span>
          <span className="block text-xs text-slate-500">{detalle}</span>
        </span>
        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-[#f0f8f1] text-[#1f8a39] transition-colors group-hover:bg-[#2ca447] group-hover:text-white">
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </span>
      </span>
    </Link>
  );
}

/** Encabezado de una tarjeta: icono, título y, si hay, «Ver todo →». */
function TituloTarjeta({ icono: Icono, tono, titulo, verTodo }: { icono: LucideIcon; tono: string; titulo: string; verTodo?: string }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <h2 className="flex items-center gap-2 text-lg font-extrabold tracking-tight text-[#11431f]">
        <Icono className={`h-5 w-5 ${tono}`} aria-hidden="true" />
        {titulo}
      </h2>
      {verTodo && (
        <Link href={verTodo} className="inline-flex items-center gap-1 text-sm font-semibold text-slate-600 hover:text-[#1f8a39]">
          Ver todo <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      )}
    </div>
  );
}

export default async function PanelEstudiante() {
  const sesion = await auth();
  if (!sesion?.user?.perfilId) redirect("/login");

  const [perfil, progreso, fechasSesiones, notas] = await Promise.all([
    prisma.perfilEstudiante.findUnique({
      where: { id: sesion.user.perfilId },
      include: {
        historialNivel: { orderBy: { creadoEn: "desc" }, take: 5 },
        intentosDiagnostico: {
          orderBy: { iniciadoEn: "desc" },
          take: 1,
          include: { respuestas: true },
        },
      },
    }),
    // Racha de días consecutivos (HITO 4, 2.A): cualquier rastro de práctica
    // calificada cuenta, sin importar en qué lección ni tarea haya sido. El
    // mismo intento sirve para el % global de aciertos acumulado, el avance por
    // tema de «Mi ruta» y la actividad reciente.
    prisma.registroProgreso.findMany({
      where: { perfilId: sesion.user.perfilId },
      select: { creadoEn: true, acierto: true, tema: true },
    }),
    prisma.sesionAprendizaje.findMany({
      where: { perfilId: sesion.user.perfilId, finalizadaEn: { not: null } },
      select: { finalizadaEn: true, tema: true },
    }),
    // "Promedio de notas acumulado" (HITO 4, 2.A): el puntaje de sus tareas
    // entregadas, no la tasa de aciertos de la práctica libre —son dos
    // señales distintas, como en el panel docente (aciertos vs. entrega)—.
    prisma.entregaTarea.aggregate({
      where: { estudianteId: sesion.user.id, puntaje: { not: null } },
      _avg: { puntaje: true },
    }),
  ]);

  if (!perfil) redirect("/login");

  const racha = rachaDeDiasConsecutivos([
    ...progreso.map((p) => p.creadoEn),
    ...fechasSesiones.map((s) => s.finalizadaEn as Date),
  ]);
  const leccionesCompletadas = fechasSesiones.length;
  const tasaAciertosGlobal =
    progreso.length === 0 ? null : Math.round((progreso.filter((p) => p.acierto).length / progreso.length) * 1000) / 10;
  const promedioDeNotas = notas._avg.puntaje == null ? null : Math.round(notas._avg.puntaje * 10) / 10;
  const nombre = sesion.user.name?.split(" ")[0] ?? "";

  const Saludo = (
    <div className="za-sube flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-[#11431f] sm:text-3xl">¡Hola, {nombre}! 👋</h1>
        <p className="mt-1 text-slate-600">¿Listo para aprender algo nuevo hoy?</p>
      </div>
      <p className="text-sm font-medium text-slate-500">
        {perfil.ciclo || perfil.grado
          ? [perfil.ciclo, perfil.grado].filter(Boolean).join(" · ")
          : perfil.etapa
            ? describirCurso(perfil.etapa, perfil.curso)
            : "Perfil académico sin ciclo ni grado indicados."}
      </p>
    </div>
  );

  // Sin nivel asignado, lo único que toca es el diagnóstico.
  if (!perfil.nivelActual) {
    return (
      <div className="space-y-6">
        {Saludo}
        <section className={`za-sube relative overflow-hidden bg-gradient-to-br from-[#eef9f0] via-[#e3f5e7] to-[#cdeed4] p-6 sm:p-8 ${tarjeta}`}>
          <div className="relative z-10 max-w-xl space-y-4">
            <h2 className="text-3xl font-extrabold leading-tight tracking-tight text-[#11431f] sm:text-4xl">
              Tu próximo gran descubrimiento <span className="text-[#2ca447]">comienza aquí.</span>
            </h2>
            <Card className="border-[#cfe9d5] bg-white/90">
              <CardHeader>
                <CardTitle>Evaluación diagnóstica</CardTitle>
                <CardDescription>
                  Cinco preguntas, una por cada tema. No se puntúa para aprobar: sirve
                  para ajustar las lecciones a tu nivel.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Button asChild size="lg" className="rounded-full px-6 font-semibold shadow-[0_10px_24px_-10px_rgba(31,138,57,0.8)]">
                  <Link href="/estudiante/diagnostico">
                    Empezar la evaluación
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </Button>
              </CardContent>
            </Card>
          </div>
          <Mascota id="mascota-diagnostico" birrete animo="celebra" decorativa className="pointer-events-none absolute -bottom-4 right-4 hidden h-60 w-60 lg:block" />
        </section>
      </div>
    );
  }

  // ── «Mi ruta de aprendizaje»: los temas con lección que le corresponden, con su avance.
  let temas: TemaLeccion[] = [];
  let temasSinMotor = 0;
  try {
    const disponibles = await temasDisponiblesPara(cursoDelPerfil(perfil), sesion.user.id);
    temas = disponibles.temas;
    temasSinMotor = disponibles.sinMotor.length;
  } catch (e) {
    console.error("[panel alumno] no se pudieron cargar los temas:", e);
  }

  // ── Qué secciones tienen hoy algo que abrir. Sin contenido publicado, los
  // botones de «aprender» llevan a la Práctica guiada (que no depende del
  // temario) y cada acceso dice qué falta, en vez de abrir una pantalla vacía.
  const userId = sesion.user.id;
  const contar = (p: Promise<number>) => p.catch(() => 0);
  const desactivados = [...(await temasDesactivadosParaAlumno(userId).catch(() => new Set<string>()))];
  const [explicaciones, metodos, aulas] = await Promise.all([
    contar(
      prisma.procedimiento.count({
        where: { AND: [dondeProcedimientosDelAlumno(userId), desactivados.length ? { NOT: { nodoId: { in: desactivados } } } : {}] },
      }),
    ),
    contar(prisma.fichaMetodo.count({ where: dondeFichasDelAlumno(userId) })),
    prisma.matricula.findMany({ where: { estudianteId: userId }, select: { aulaId: true } }).catch(() => []),
  ]);
  const tareas = aulas.length ? await contar(prisma.tarea.count({ where: { aulaId: { in: aulas.map((a) => a.aulaId) } } })) : 0;
  const hayLecciones = temas.length > 0 || temasSinMotor > 0;
  const destinoAprender = hayLecciones ? "/estudiante/leccion" : "/estudiante/practica-guiada";
  const avisoDe: Record<string, string | null> = {
    "/estudiante/leccion": hayLecciones ? null : "Disponible cuando tu profesor publique temas",
    "/estudiante/pizarra": explicaciones > 0 ? null : "Disponible cuando tu profesor publique explicaciones",
    "/estudiante/practica-guiada": null,
    "/estudiante/metodos": metodos > 0 ? null : "Disponible cuando tu profesor publique métodos",
    "/estudiante/tareas": aulas.length === 0 ? "Únete a tu clase para recibir tareas" : tareas > 0 ? null : "Aún no tienes tareas asignadas",
  };
  const avance = new Map<string, { aciertos: number; intentos: number }>();
  for (const p of progreso) {
    const a = avance.get(p.tema) ?? { aciertos: 0, intentos: 0 };
    a.intentos += 1;
    if (p.acierto) a.aciertos += 1;
    avance.set(p.tema, a);
  }
  const ruta = temas.map((t) => {
    const a = avance.get(t.tema);
    return { ...t, porcentaje: a && a.intentos > 0 ? Math.round((a.aciertos / a.intentos) * 100) : 0, intentos: a?.intentos ?? 0 };
  });

  // ── «Recomendado para ti»: el tema que más le cuesta; si aún no practicó ninguno, el primero sin empezar.
  const practicados = ruta.filter((t) => t.intentos > 0).sort((x, y) => x.porcentaje - y.porcentaje);
  const recomendado = practicados[0] ?? ruta.find((t) => t.intentos === 0) ?? null;

  // ── «Actividad reciente»: práctica (agrupada por tema y día), lecciones terminadas y cambios de nivel.
  const ahora = Date.now();
  // Nombre de cada tema: el del currículo del alumno y, si no lo tiene publicado, el de fábrica.
  const tituloDe = new Map<string, string>([...TEMAS_LECCION, ...temas].map((t) => [t.tema as string, t.titulo]));
  const nombreTema = (t: string | null) => (t ? (tituloDe.get(t) ?? t.replace(/_/g, " ").toLowerCase()) : "matemáticas");
  const porDia = new Map<string, { fecha: Date; tema: string; aciertos: number; total: number }>();
  for (const p of progreso) {
    const clave = `${p.tema}|${p.creadoEn.toISOString().slice(0, 10)}`;
    const g = porDia.get(clave) ?? { fecha: p.creadoEn, tema: p.tema, aciertos: 0, total: 0 };
    g.total += 1;
    if (p.acierto) g.aciertos += 1;
    if (p.creadoEn > g.fecha) g.fecha = p.creadoEn;
    porDia.set(clave, g);
  }
  const actividad = [
    ...[...porDia.values()].map((g) => ({
      fecha: g.fecha,
      texto: `Practicaste ${nombreTema(g.tema)}: ${g.aciertos} de ${g.total} correctos`,
    })),
    ...fechasSesiones.map((s) => ({ fecha: s.finalizadaEn as Date, texto: `Completaste una lección de ${nombreTema(s.tema)}` })),
    ...perfil.historialNivel.map((h) => ({
      fecha: h.creadoEn,
      texto: h.nivelAnterior
        ? `Tu nivel cambió: ${ETIQUETA_NIVEL[h.nivelAnterior]} → ${ETIQUETA_NIVEL[h.nivelNuevo]}`
        : `Nivel asignado: ${ETIQUETA_NIVEL[h.nivelNuevo]}`,
    })),
  ]
    .sort((x, y) => y.fecha.getTime() - x.fecha.getTime())
    .slice(0, 3);

  // ── «Tus logros», calculados de su práctica real.
  const aciertosTotales = progreso.filter((p) => p.acierto).length;
  const logros = [
    { tipo: "primeros-pasos" as const, nombre: "Primeros pasos", lograda: progreso.length > 0, pista: "Resuelve tu primer ejercicio" },
    { tipo: "resolvedor" as const, nombre: "Resolvedor", lograda: aciertosTotales >= 10, pista: `${Math.min(aciertosTotales, 10)} de 10 aciertos` },
    { tipo: "explorador" as const, nombre: "Explorador matemático", lograda: avance.size >= 3, pista: `${Math.min(avance.size, 3)} de 3 temas` },
    { tipo: "racha" as const, nombre: "Racha de 7 días", lograda: racha >= 7, pista: `${Math.min(racha, 7)} de 7 días` },
  ];

  const ultimo = perfil.intentosDiagnostico[0];

  return (
    <div className="space-y-6">
      {Saludo}

      {/* Encabezado: «Tu próximo gran descubrimiento comienza aquí.» */}
      <section className={`za-sube relative overflow-hidden bg-gradient-to-br from-[#f1faf2] via-[#e4f6e8] to-[#cfeed6] ${tarjeta}`} style={{ animationDelay: "60ms" }}>
        <div className="grid items-center gap-4 p-6 sm:p-8 lg:grid-cols-[1.05fr_1fr]">
          <div className="relative z-10 space-y-4">
            <h2 className="text-3xl font-extrabold leading-[1.1] tracking-tight text-[#11431f] sm:text-[2.6rem]">
              Tu próximo gran descubrimiento <span className="text-[#2ca447]">comienza aquí.</span>
            </h2>
            <p className="max-w-md text-slate-700">
              Continúa aprendiendo y alcanza tus objetivos con la ayuda de tu tutor inteligente.
            </p>
            <div className="flex flex-wrap items-center gap-4">
              <Button asChild size="lg" className="rounded-full px-6 font-semibold shadow-[0_10px_24px_-10px_rgba(31,138,57,0.8)]">
                <Link href={destinoAprender}>
                  <Play className="h-4 w-4 fill-current" aria-hidden="true" />
                  Continuar aprendiendo
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </Button>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/80 px-3 py-1.5 text-sm font-bold text-[#1f8a39] ring-1 ring-[#cfe9d5]">
                <GraduationCap className="h-4 w-4" aria-hidden="true" />
                Nivel {ETIQUETA_NIVEL[perfil.nivelActual]}
              </span>
            </div>
          </div>
          <EscenaPizarra className="mx-auto hidden h-auto w-full max-w-[460px] sm:block" />
        </div>
      </section>

      {/* Las cuatro cifras. */}
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        <Cifra
          href={destinoAprender}
          retraso={120}
          icono={<BookOpen className="h-10 w-10 fill-[#b7f0c3] text-[#1f8a39]" aria-hidden="true" />}
          valor={leccionesCompletadas}
          etiqueta={leccionesCompletadas === 1 ? "Lección completada" : "Lecciones completadas"}
          detalle="Con el tutor en la pizarra."
        />
        <Cifra
          href={destinoAprender}
          retraso={180}
          icono={<Anillo valor={tasaAciertosGlobal} />}
          valor={<span className="sr-only">{tasaAciertosGlobal == null ? "—" : `${tasaAciertosGlobal}%`}</span>}
          etiqueta="Aciertos acumulados"
          detalle={tasaAciertosGlobal == null ? "Todavía no has practicado." : "De toda tu práctica calificada."}
        />
        <Cifra
          href="/estudiante/practica-guiada"
          retraso={240}
          icono={<Puzzle className="h-10 w-10 fill-[#b7f0c3] text-[#1f8a39]" aria-hidden="true" />}
          valor={progreso.length}
          etiqueta={`Ejercicio${progreso.length === 1 ? "" : "s"} resuelto${progreso.length === 1 ? "" : "s"}`}
          detalle={`${aciertosTotales} correcto${aciertosTotales === 1 ? "" : "s"}.`}
        />
        <Cifra
          href="/estudiante/practica-guiada"
          retraso={300}
          icono={<Flame className="h-10 w-10 fill-amber-300 text-orange-500" aria-hidden="true" />}
          valor={`${racha} día${racha === 1 ? "" : "s"}`}
          etiqueta="Racha de práctica"
          detalle={
            racha === 0
              ? "Practica hoy para empezar una racha."
              : `${leccionesCompletadas} ${leccionesCompletadas === 1 ? "lección completada" : "lecciones completadas"} en total.`
          }
        />
      </div>

      {/* Tutor + Mi ruta de aprendizaje. */}
      <div className="grid gap-6 xl:grid-cols-[1.15fr_1fr]">
        <section className={`za-sube relative overflow-hidden bg-gradient-to-br from-[#f1faf2] to-[#ddf3e2] p-6 sm:p-8 ${tarjeta}`} style={{ animationDelay: "360ms" }}>
          <div className="relative z-10 max-w-sm space-y-4">
            <h2 className="text-2xl font-extrabold tracking-tight text-[#11431f]">Tu tutor inteligente está listo.</h2>
            <ul className="space-y-2.5 text-slate-700">
              {["Resuelve ejercicios paso a paso", "Recibe explicaciones en la pizarra", "Obtén pistas personalizadas", "Comprende tus errores"].map((t) => (
                <li key={t} className="flex items-center gap-2.5">
                  <CheckCircle2 className="h-5 w-5 shrink-0 fill-[#2ca447] text-white" aria-hidden="true" />
                  {t}
                </li>
              ))}
            </ul>
            <Button asChild size="lg" className="rounded-full px-6 font-semibold shadow-[0_10px_24px_-10px_rgba(31,138,57,0.8)]">
              <Link href={explicaciones > 0 ? "/estudiante/pizarra" : "/estudiante/practica-guiada"}>
                <Play className="h-4 w-4 fill-current" aria-hidden="true" />
                Hablar con mi tutor
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
          </div>
          <Mascota
            id="mascota-tutor"
            birrete
            tableta
            decorativa
            className="pointer-events-none absolute -bottom-6 right-2 hidden h-64 w-64 sm:block"
          />
        </section>

        <section className={`za-sube space-y-4 p-5 sm:p-6 ${tarjeta}`} style={{ animationDelay: "420ms" }}>
          <TituloTarjeta icono={GraduationCap} tono="text-[#2ca447]" titulo="Mi ruta de aprendizaje" verTodo={destinoAprender} />
          {ruta.length === 0 ? (
            <div className="space-y-3 rounded-2xl bg-[#f3faf4] p-4 text-sm text-slate-600">
              <p>Todavía no hay temas publicados para tu curso. Cuando tu profesor publique uno, aparecerá aquí.</p>
              <p>Mientras tanto, puedes resolver ecuaciones paso a paso con el tutor.</p>
              <Button asChild size="sm" className="rounded-full px-4 font-semibold">
                <Link href="/estudiante/practica-guiada">
                  Empezar a practicar
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          ) : (
            <ul className="grid gap-3 sm:grid-cols-2">
              {ruta.slice(0, 4).map((t) => (
                <li key={t.clave} className="flex items-center gap-3 rounded-2xl border border-[#e1f1e4] bg-white p-3.5">
                  <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-[#4fbb66] to-[#1f8a39] font-serif text-lg font-bold text-white shadow-inner">
                    {GLIFO_TEMA[t.tema] ?? "∑"}
                  </span>
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <p className="text-sm font-bold leading-tight text-slate-900">{t.titulo}</p>
                    <div className="flex items-center gap-2">
                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-[#e1f3e5]">
                        <div className="h-full rounded-full bg-[#2ca447]" style={{ width: `${t.porcentaje}%` }} />
                      </div>
                      <span className="text-xs font-semibold tabular-nums text-slate-600">{t.porcentaje}%</span>
                    </div>
                    <Link
                      href="/estudiante/leccion"
                      className="inline-flex items-center gap-1 rounded-full bg-[#2ca447] px-3 py-1 text-xs font-semibold text-white hover:bg-[#1f8a39]"
                      aria-label={`${t.intentos > 0 ? "Continuar" : "Empezar"} ${t.titulo}`}
                    >
                      {t.intentos > 0 ? "Continuar" : "Empezar"}
                      <ArrowRight className="h-3 w-3" aria-hidden="true" />
                    </Link>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Actividad reciente · Recomendado para ti · Tus logros. */}
      <div className="grid gap-6 lg:grid-cols-3">
        <section className={`za-sube space-y-4 p-5 sm:p-6 ${tarjeta}`} style={{ animationDelay: "480ms" }}>
          <TituloTarjeta icono={Clock} tono="text-[#2ca447]" titulo="Actividad reciente" />
          {actividad.length === 0 ? (
            <p className="text-sm text-slate-600">Aquí verás lo que vayas haciendo: tu práctica, tus lecciones y tus cambios de nivel.</p>
          ) : (
            <ol className="relative space-y-4 border-l-2 border-[#cfe9d5] pl-5">
              {actividad.map((a, i) => (
                <li key={i} className="relative flex items-start justify-between gap-3 text-sm">
                  <span className="absolute -left-[27px] top-1 h-3 w-3 rounded-full border-2 border-[#2ca447] bg-white" aria-hidden="true" />
                  <span className="font-semibold text-slate-800">{a.texto}</span>
                  <span className="shrink-0 text-xs text-slate-500">{haceCuanto(a.fecha, ahora)}</span>
                </li>
              ))}
            </ol>
          )}
        </section>

        <section className={`za-sube space-y-4 p-5 sm:p-6 ${tarjeta}`} style={{ animationDelay: "540ms" }}>
          <TituloTarjeta icono={Star} tono="fill-amber-400 text-amber-400" titulo="Recomendado para ti" />
          {recomendado ? (
            <div className="flex items-center gap-4">
              <CuboRecomendado className="h-24 w-24 shrink-0" />
              <div className="space-y-2">
                <p className="font-extrabold text-slate-900">{recomendado.titulo}</p>
                <p className="text-sm text-slate-600">
                  {recomendado.intentos > 0
                    ? `Es el tema que más te cuesta (${recomendado.porcentaje}% de aciertos). ¡Un repaso y lo dominas!`
                    : recomendado.descripcion}
                </p>
                <Button asChild size="sm" className="rounded-full px-4 font-semibold">
                  <Link href="/estudiante/leccion">
                    Comenzar ahora
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </Button>
              </div>
            </div>
          ) : (
            <div className="flex items-center gap-4">
              <CuboRecomendado className="h-24 w-24 shrink-0" />
              <div className="space-y-2">
                <p className="font-extrabold text-slate-900">Ecuaciones con el tutor</p>
                <p className="text-sm text-slate-600">
                  Cuando tu profesor publique temas para tu curso, te recomendaremos por dónde seguir. Hoy puedes practicar
                  ecuaciones con ayuda paso a paso.
                </p>
                <Button asChild size="sm" className="rounded-full px-4 font-semibold">
                  <Link href="/estudiante/practica-guiada">
                    Comenzar ahora
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </Button>
              </div>
            </div>
          )}
        </section>

        <section className={`za-sube space-y-4 p-5 sm:p-6 ${tarjeta}`} style={{ animationDelay: "600ms" }}>
          <TituloTarjeta icono={Trophy} tono="fill-amber-300 text-amber-500" titulo="Tus logros" />
          <ul className="grid grid-cols-4 gap-2">
            {logros.map((l) => (
              <li key={l.tipo} className="flex flex-col items-center gap-1.5 text-center" title={l.lograda ? `${l.nombre}: ¡logrado!` : `${l.nombre}: ${l.pista}`}>
                <InsigniaLogro tipo={l.tipo} lograda={l.lograda} className="h-14 w-14" />
                <span className={`text-xs font-semibold leading-tight ${l.lograda ? "text-slate-800" : "text-slate-400"}`}>{l.nombre}</span>
                <span className="sr-only">{l.lograda ? "Logrado" : `Bloqueado: ${l.pista}`}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      {/* Nivel, notas y accesos a cada actividad (los mismos de siempre). */}
      <div className="grid gap-6 lg:grid-cols-3">
        <section className={`za-sube space-y-3 p-5 sm:p-6 ${tarjeta}`} style={{ animationDelay: "660ms" }}>
          <p className="text-sm font-semibold text-slate-500">Nivel asignado</p>
          <p className="text-2xl font-extrabold text-[#11431f]">{ETIQUETA_NIVEL[perfil.nivelActual]}</p>
          <p className="text-sm text-slate-600">{DESCRIPCION_NIVEL[perfil.nivelActual]}</p>
          {ultimo && (
            <p className="text-sm">
              Diagnóstico:{" "}
              <span className="font-medium">
                {ultimo.aciertos} de {ultimo.totalPreguntas}
              </span>{" "}
              aciertos.
            </p>
          )}
          <div className="border-t border-[#e1f1e4] pt-3">
            <p className="text-sm font-semibold text-slate-500">Promedio de notas</p>
            <p className="text-xl font-extrabold tabular-nums text-slate-900">{promedioDeNotas == null ? "—" : `${promedioDeNotas}/100`}</p>
            <p className="text-xs text-slate-500">
              {promedioDeNotas == null ? "Aún no tienes tareas calificadas." : "De tus tareas entregadas."}
            </p>
          </div>
        </section>

        <section className="space-y-3 lg:col-span-2" aria-labelledby="titulo-accesos">
          <h2 id="titulo-accesos" className="text-lg font-extrabold tracking-tight text-[#11431f]">
            Todas tus actividades
          </h2>
          <ul className="grid gap-3 sm:grid-cols-2">
            {ACTIVIDADES.map(({ titulo, href, boton, icono: Icono, tono }, i) => (
              <li
                key={href}
                className={`za-sube flex items-center gap-3 p-3.5 ${tarjeta}`}
                style={{ animationDelay: `${700 + i * 40}ms` }}
              >
                <span className={`grid h-11 w-11 shrink-0 place-items-center rounded-2xl ${tono}`}>
                  <Icono className="h-5 w-5" aria-hidden="true" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-bold text-slate-900">{titulo}</p>
                  <Link href={href} className="inline-flex items-center gap-1 text-sm font-semibold text-[#1f8a39] hover:underline">
                    {boton}
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                  {avisoDe[href] ? (
                    <p className="mt-1 text-xs text-slate-500" data-testid="aviso-actividad">
                      {avisoDe[href]}
                    </p>
                  ) : (
                    <p className="mt-1 flex items-center gap-1 text-xs font-semibold text-[#2ca447]">
                      <span className="h-1.5 w-1.5 rounded-full bg-[#2ca447]" aria-hidden="true" />
                      Disponible ahora
                    </p>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
