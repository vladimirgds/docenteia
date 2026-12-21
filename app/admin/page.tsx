import type { Metadata } from "next";

import { Cabecera } from "@/components/cabecera";
import { NavegacionAdmin } from "@/components/admin/navegacion";
import { prisma } from "@/lib/prisma";
import { colegioActivoAdmin, perfilesDelColegio, usuariosDelColegio } from "@/lib/admin/colegio-activo";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export const metadata: Metadata = { title: "Administración" };

// Muestra el estado real de la base de datos en cada visita: prerenderizarla
// en el build la congelaría con las cifras del momento de compilar (y obligaría
// a tener la base disponible para poder compilar).
export const dynamic = "force-dynamic";

/**
 * Panel de administración — versión del Paso 1: estado del sistema.
 * Comprueba de un vistazo que la persistencia y la semilla están en su sitio.
 */
export default async function PanelAdmin() {
  // Con un colegio activo (ver `lib/admin/colegio-activo.ts`), las cifras de
  // personas, aulas y diagnósticos son sólo de ese colegio; las del catálogo
  // (preguntas, temas, ejercicios) son las compartidas por todos.
  const colegio = await colegioActivoAdmin();
  const deUsuarios = colegio ? usuariosDelColegio(colegio.id) : {};
  const [usuarios, estudiantes, docentes, directivos, aulas, preguntas, nodos, ejercicios, diagnosticos] =
    await Promise.all([
      prisma.usuario.count({ where: deUsuarios }),
      prisma.usuario.count({ where: { AND: [deUsuarios, { rol: "ESTUDIANTE" }] } }),
      prisma.usuario.count({ where: { AND: [deUsuarios, { rol: "DOCENTE" }] } }),
      prisma.usuario.count({ where: { AND: [deUsuarios, { rol: { in: ["DIRECTOR", "GESTOR"] } }] } }),
      prisma.aula.count({ where: colegio ? { institucionId: colegio.id } : {} }),
      prisma.preguntaDiagnostico.count({ where: { activa: true } }),
      prisma.nodoConocimiento.count({ where: { origenMaestroId: null } }),
      prisma.ejercicio.count(),
      prisma.intentoDiagnostico.count({
        where: { completado: true, ...(colegio ? { perfil: perfilesDelColegio(colegio.id) } : {}) },
      }),
    ]);

  const fichas = [
    { etiqueta: "Usuarios", valor: usuarios },
    { etiqueta: "Estudiantes", valor: estudiantes },
    { etiqueta: "Docentes", valor: docentes },
    { etiqueta: "Directores y gestores", valor: directivos },
    { etiqueta: "Aulas", valor: aulas },
    { etiqueta: "Diagnósticos completados", valor: diagnosticos },
  ];
  const fichasCatalogo = [
    // Pedido del cliente (21-12-2026): «he borrado toda información pero siguen
    // apareciendo preguntas activas». Son el banco del test diagnóstico, que la
    // semilla vuelve a cargar en cada despliegue: cada ficha dice qué es y que
    // no depende de los usuarios ni de las aulas.
    { etiqueta: "Preguntas del test diagnóstico", valor: preguntas, nota: "Fijas: vienen con la plataforma y se recargan en cada actualización." },
    { etiqueta: "Temas del árbol de conocimiento", valor: nodos, nota: "Los temas base de la plataforma y los importados." },
    { etiqueta: "Ejercicios en banco", valor: ejercicios, nota: "Los ejercicios del catálogo." },
  ];

  return (
    <div className="min-h-screen">
      <Cabecera />
      <NavegacionAdmin />
      <main className="mx-auto max-w-5xl space-y-6 px-6 py-10">
        <div className="space-y-2">
          <h1 className="text-3xl font-bold tracking-tight">Administración</h1>
          <p className="text-muted-foreground">
            {colegio ? `Estado de ${colegio.nombre}.` : "Estado del sistema: todos los colegios."}
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" data-testid="fichas-colegio">
          {fichas.map((f) => (
            <Card key={f.etiqueta}>
              <CardHeader className="pb-2">
                <CardDescription>{f.etiqueta}</CardDescription>
              </CardHeader>
              <CardContent>
                <p className="text-3xl font-semibold tabular-nums">{f.valor}</p>
              </CardContent>
            </Card>
          ))}
        </div>

        <div className="space-y-3">
          <h2 className="text-sm font-medium text-muted-foreground">
            Catálogo de contenidos{colegio ? " (compartido por todos los colegios)" : ""}
          </h2>
          <p className="text-xs text-muted-foreground" data-testid="nota-catalogo">
            El catálogo es de la plataforma, no de un colegio: eliminar usuarios o aulas no lo cambia.
          </p>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {fichasCatalogo.map((f) => (
              <Card key={f.etiqueta}>
                <CardHeader className="pb-2">
                  <CardDescription>{f.etiqueta}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-1">
                  <p className="text-3xl font-semibold tabular-nums">{f.valor}</p>
                  <p className="text-xs text-muted-foreground">{f.nota}</p>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>

        {preguntas === 0 && (
          <Card>
            <CardHeader>
              <CardTitle>Falta la semilla</CardTitle>
              <CardDescription>
                No hay preguntas de diagnóstico activas. Ejecuta{" "}
                <code className="rounded bg-muted px-1 py-0.5">npm run db:seed</code>.
              </CardDescription>
            </CardHeader>
          </Card>
        )}
      </main>
    </div>
  );
}
