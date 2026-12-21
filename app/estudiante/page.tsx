import Link from "next/link";
import { redirect } from "next/navigation";
import type { Metadata } from "next";
import {
  ArrowRight,
  Award,
  BookOpen,
  ClipboardList,
  Flame,
  GraduationCap,
  History,
  Lightbulb,
  ListChecks,
  PencilLine,
  Presentation,
  Sparkles,
  Target,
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
import { Mascota } from "@/components/estudiante/mascota";

/** Las actividades del alumno, cada una con su icono y su color. Los textos de los botones no cambian. */
const ACTIVIDADES: {
  titulo: string;
  descripcion: string;
  href: string;
  boton: string;
  icono: LucideIcon;
  tono: string;
}[] = [
  {
    titulo: "Lecciones",
    descripcion:
      "El tutor te explica el tema paso a paso en la pizarra, con voz, y después practicas con corrección inmediata.",
    href: "/estudiante/leccion",
    boton: "Empezar una lección",
    icono: BookOpen,
    tono: "bg-[#e8f6eb] text-[#1f8a39]",
  },
  {
    titulo: "Explicaciones en la pizarra",
    descripcion:
      "Un profesor virtual te explica ejemplos paso a paso: toca un término para oír qué significa, pide pistas y responde escribiendo o hablando.",
    href: "/estudiante/pizarra",
    boton: "Abrir la pizarra",
    icono: Presentation,
    tono: "bg-sky-50 text-sky-700",
  },
  {
    titulo: "Práctica guiada",
    descripcion:
      "Resuelve una ecuación paso a paso: el tutor comprueba cada paso, te explica el error y te da pistas.",
    href: "/estudiante/practica-guiada",
    boton: "Practicar paso a paso",
    icono: PencilLine,
    tono: "bg-amber-50 text-amber-700",
  },
  {
    titulo: "Métodos de tu profesor",
    descripcion:
      "Practica los métodos que ha publicado tu profesor: resuelve un problema y recibe pistas si te olvidas de algún paso.",
    href: "/estudiante/metodos",
    boton: "Practicar métodos",
    icono: ListChecks,
    tono: "bg-violet-50 text-violet-700",
  },
  {
    titulo: "Tareas asignadas",
    descripcion: "Lo que tu profesor te dejó, con su plazo y cuántos ejercicios tiene.",
    href: "/estudiante/tareas",
    boton: "Ver mis tareas",
    icono: ClipboardList,
    tono: "bg-rose-50 text-rose-700",
  },
];

/** Cabecera verde del panel: saludo, una frase de ánimo y la mascota. */
function Bienvenida({
  nombre,
  subtitulo,
  mensaje,
  children,
}: {
  nombre: string;
  subtitulo: string;
  mensaje: string;
  children?: React.ReactNode;
}) {
  return (
    <section className="za-sube relative overflow-hidden rounded-3xl bg-gradient-to-br from-[#2ca447] via-[#1f8a39] to-[#145a27] p-6 text-white shadow-[0_24px_48px_-24px_rgba(20,90,39,0.7)] sm:p-8">
      <div className="pointer-events-none absolute -right-16 -top-20 h-64 w-64 rounded-full bg-white/10" aria-hidden="true" />
      <div className="pointer-events-none absolute -bottom-24 right-40 h-48 w-48 rounded-full bg-white/5" aria-hidden="true" />
      <div className="relative flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="max-w-xl space-y-3">
          <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Hola, {nombre} 👋</h1>
          <p className="text-white/80">{subtitulo}</p>
          <p className="inline-flex items-start gap-2 rounded-2xl bg-white/15 px-4 py-2.5 text-sm font-medium ring-1 ring-white/20">
            <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-[#d4f5da]" aria-hidden="true" />
            {mensaje}
          </p>
          {children}
        </div>
        <Mascota id="mascota-panel" animo="celebra" birrete decorativa className="mx-auto h-36 w-36 shrink-0 drop-shadow-xl sm:mx-0 sm:h-44 sm:w-44" />
      </div>
    </section>
  );
}

/** Una cifra del panel con su icono. */
function Cifra({
  icono: Icono,
  tono,
  etiqueta,
  valor,
  children,
  retraso,
}: {
  icono: LucideIcon;
  tono: string;
  etiqueta: string;
  valor: React.ReactNode;
  children: React.ReactNode;
  retraso: number;
}) {
  return (
    <Card className="za-sube" style={{ animationDelay: `${retraso}ms` }}>
      <CardHeader className="space-y-3 pb-3">
        <div className="flex items-center justify-between gap-3">
          <CardDescription className="font-semibold text-slate-600">{etiqueta}</CardDescription>
          <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-2xl ${tono}`}>
            <Icono className="h-5 w-5" aria-hidden="true" />
          </span>
        </div>
        <CardTitle className="text-3xl font-extrabold tabular-nums text-slate-900">{valor}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">{children}</CardContent>
    </Card>
  );
}

export const metadata: Metadata = { title: "Mi progreso" };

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
    // mismo intento sirve para el % global de aciertos acumulado.
    prisma.registroProgreso.findMany({
      where: { perfilId: sesion.user.perfilId },
      select: { creadoEn: true, acierto: true },
    }),
    prisma.sesionAprendizaje.findMany({
      where: { perfilId: sesion.user.perfilId, finalizadaEn: { not: null } },
      select: { finalizadaEn: true },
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

  // Sin nivel asignado, lo único que toca es el diagnóstico.
  if (!perfil.nivelActual) {
    return (
      <div className="space-y-6">
        <Bienvenida
          nombre={nombre}
          subtitulo="Antes de empezar necesitamos saber de dónde partes."
          mensaje="Son sólo cinco preguntas. ¡Tú puedes!"
        />

        <Card className="za-sube" style={{ animationDelay: "120ms" }}>
          <CardHeader className="flex-row items-start gap-4 space-y-0">
            <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-[#e8f6eb] text-[#1f8a39]">
              <Target className="h-6 w-6" aria-hidden="true" />
            </span>
            <div className="space-y-1.5">
              <CardTitle>Evaluación diagnóstica</CardTitle>
              <CardDescription>
                Cinco preguntas, una por cada tema. No se puntúa para aprobar: sirve
                para ajustar las lecciones a tu nivel.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <Button asChild size="lg" className="rounded-xl font-semibold">
              <Link href="/estudiante/diagnostico">
                Empezar la evaluación
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  const ultimo = perfil.intentosDiagnostico[0];
  const mensaje =
    racha === 0
      ? "Practica hoy y empieza una racha. ¡Cada día suma!"
      : racha === 1
        ? "¡Hoy ya practicaste! Vuelve mañana para mantener tu racha."
        : `¡Llevas ${racha} días seguidos practicando! Sigue así.`;

  return (
    <div className="space-y-8">
      <Bienvenida
        nombre={nombre}
        subtitulo={
          perfil.ciclo || perfil.grado
            ? [perfil.ciclo, perfil.grado].filter(Boolean).join(" · ")
            : "Perfil académico sin ciclo ni grado indicados."
        }
        mensaje={mensaje}
      >
        <div className="flex flex-wrap gap-2 pt-1">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-sm font-bold text-[#1f8a39]">
            <GraduationCap className="h-4 w-4" aria-hidden="true" />
            Nivel {ETIQUETA_NIVEL[perfil.nivelActual]}
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-sm font-semibold ring-1 ring-white/25">
            <Flame className="h-4 w-4 text-amber-300" aria-hidden="true" />
            {racha} día{racha === 1 ? "" : "s"} de racha
          </span>
        </div>
      </Bienvenida>

      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Cifra icono={Flame} tono="bg-orange-50 text-orange-600" etiqueta="Racha de práctica" valor={`${racha} día${racha === 1 ? "" : "s"}`} retraso={60}>
          <p className="text-sm text-muted-foreground">
            {racha === 0
              ? "Practica hoy para empezar una racha."
              : `${leccionesCompletadas} lección${leccionesCompletadas === 1 ? "" : "es"} completada${leccionesCompletadas === 1 ? "" : "s"} en total.`}
          </p>
        </Cifra>

        <Cifra
          icono={Target}
          tono="bg-[#e8f6eb] text-[#1f8a39]"
          etiqueta="Aciertos acumulados"
          valor={tasaAciertosGlobal == null ? "—" : `${tasaAciertosGlobal}%`}
          retraso={120}
        >
          {tasaAciertosGlobal != null && (
            <div className="h-2 overflow-hidden rounded-full bg-[#e8f6eb]" aria-hidden="true">
              <div className="h-full rounded-full bg-gradient-to-r from-[#4fbb66] to-[#1f8a39]" style={{ width: `${Math.min(100, tasaAciertosGlobal)}%` }} />
            </div>
          )}
          <p className="text-sm text-muted-foreground">
            {tasaAciertosGlobal == null ? "Todavía no has practicado." : "De toda tu práctica calificada."}
          </p>
        </Cifra>

        <Cifra
          icono={Award}
          tono="bg-amber-50 text-amber-600"
          etiqueta="Promedio de notas"
          valor={promedioDeNotas == null ? "—" : `${promedioDeNotas}/100`}
          retraso={180}
        >
          <p className="text-sm text-muted-foreground">
            {promedioDeNotas == null ? "Aún no tienes tareas calificadas." : "De tus tareas entregadas."}
          </p>
        </Cifra>

        <Cifra icono={GraduationCap} tono="bg-sky-50 text-sky-700" etiqueta="Nivel asignado" valor={ETIQUETA_NIVEL[perfil.nivelActual]} retraso={240}>
          <p className="text-sm text-muted-foreground">
            {DESCRIPCION_NIVEL[perfil.nivelActual]}
          </p>
          {ultimo && (
            <p className="text-sm">
              Diagnóstico:{" "}
              <span className="font-medium">
                {ultimo.aciertos} de {ultimo.totalPreguntas}
              </span>{" "}
              aciertos.
            </p>
          )}
        </Cifra>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <section className="space-y-4 lg:col-span-2" aria-labelledby="titulo-actividades">
          <h2 id="titulo-actividades" className="text-xl font-extrabold tracking-tight text-slate-900">
            ¿Qué quieres hacer hoy?
          </h2>
          <div className="grid gap-5 sm:grid-cols-2">
            {ACTIVIDADES.map(({ titulo, descripcion, href, boton, icono: Icono, tono }, i) => (
              <Card
                key={href}
                className="za-sube group flex flex-col transition-all hover:-translate-y-0.5 hover:border-[#9fd9ab]"
                style={{ animationDelay: `${300 + i * 60}ms` }}
              >
                <CardHeader className="space-y-3">
                  <span className={`grid h-12 w-12 place-items-center rounded-2xl ${tono}`}>
                    <Icono className="h-6 w-6" aria-hidden="true" />
                  </span>
                  <CardTitle className="text-lg font-bold">{titulo}</CardTitle>
                  <CardDescription>{descripcion}</CardDescription>
                </CardHeader>
                <CardContent className="mt-auto">
                  <Button asChild size="lg" className="w-full rounded-xl font-semibold sm:w-auto">
                    <Link href={href}>
                      {boton}
                      <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
                    </Link>
                  </Button>
                </CardContent>
              </Card>
            ))}
          </div>
        </section>

        <aside className="space-y-4">
          <h2 className="text-xl font-extrabold tracking-tight text-slate-900">Tu camino</h2>
          <Card className="za-sube" style={{ animationDelay: "360ms" }}>
            <CardHeader className="flex-row items-start gap-3 space-y-0">
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-2xl bg-[#e8f6eb] text-[#1f8a39]">
                <History className="h-5 w-5" aria-hidden="true" />
              </span>
              <div className="space-y-1.5">
                <CardTitle className="text-lg">Historial de nivel</CardTitle>
                <CardDescription>
                  Cada cambio queda registrado con su motivo.
                </CardDescription>
              </div>
            </CardHeader>
            <CardContent>
              <ol className="relative space-y-4 border-l-2 border-[#d6eadb] pl-5 text-sm">
                {perfil.historialNivel.map((h, i) => (
                  <li key={h.id} className="relative flex justify-between gap-4">
                    <span
                      className={`absolute -left-[27px] top-1 h-3 w-3 rounded-full ring-4 ring-white ${i === 0 ? "bg-[#2ca447]" : "bg-[#b4e7bd]"}`}
                      aria-hidden="true"
                    />
                    <span className={i === 0 ? "font-semibold text-slate-900" : undefined}>
                      {h.nivelAnterior
                        ? `${ETIQUETA_NIVEL[h.nivelAnterior]} → ${ETIQUETA_NIVEL[h.nivelNuevo]}`
                        : ETIQUETA_NIVEL[h.nivelNuevo]}
                    </span>
                    <span className="shrink-0 text-muted-foreground">
                      {h.creadoEn.toLocaleDateString("es")}
                    </span>
                  </li>
                ))}
              </ol>
            </CardContent>
          </Card>

          <div className="za-sube relative overflow-hidden rounded-3xl bg-[#11431f] p-5 text-white" style={{ animationDelay: "420ms" }}>
            <Lightbulb className="pointer-events-none absolute -right-4 -top-4 h-24 w-24 text-white/5" aria-hidden="true" />
            <p className="flex items-center gap-2 text-sm font-bold text-[#84d494]">
              <Lightbulb className="h-4 w-4" aria-hidden="true" />
              Consejo del tutor
            </p>
            <p className="mt-2 text-sm text-white/85">
              Si te trabas, pide una pista: el tutor te guía con preguntas para que llegues tú a la respuesta.
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
