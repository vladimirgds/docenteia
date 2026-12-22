// T23 — «SUBIR LIBRO (PDF)» EN EL NAVEGADOR, de punta a punta.
//
//   DATABASE_URL=<base DESECHABLE local> BASE_URL=http://localhost:3000 \
//   ADMIN_EMAIL=… ADMIN_PASSWORD=… QA_GRABACIONES=<carpeta> INGESTA_VALIDADOR_URL=… \
//     node --experimental-strip-types --no-warnings qa/t23-subir-libro-navegador.mjs
//
// Necesita el servicio de ingesta (ingesta/servicio.py) en INGESTA_VALIDADOR_URL
// con INGESTA_PILOTO_HABILITADO=1, INGESTA_ORIGENES_PERMITIDOS=<BASE_URL> e
// INGESTA_EXTRACCION_GRABADA=<QA_GRABACIONES>: así la «lectura con IA» devuelve
// páginas grabadas y la prueba no gasta fichas ni necesita clave. La app,
// INGESTA_CURRICULAR_HABILITADA=true y el mismo INGESTA_VALIDADOR_URL/_TOKEN.
//
// Datos 100 % SINTÉTICOS: un PDF en blanco generado aquí y páginas inventadas
// (ningún texto del libro). Borra al final lo que importó, así que SÓLO acepta
// una base en localhost.

import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import path from "node:path";

import { PrismaClient } from "@prisma/client";

import { BASE_URL as BASE, exigirServidor } from "./base-url.mjs";
import { iniciarSesion } from "./sesion.mjs";

const require = createRequire(import.meta.url);
const CHROME =
  process.env.CHROME ||
  [
    path.join(process.env.LOCALAPPDATA ?? "", "ms-playwright/chromium-1255/chrome-win64/chrome.exe"),
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
  ].find((ruta) => existsSync(ruta));

let ok = 0;
const fallos = [];
function check(nombre, condicion, detalle = "") {
  if (condicion) {
    ok++;
    console.log(`  ✓ ${nombre}`);
  } else {
    fallos.push(`${nombre}${detalle ? ` — ${detalle}` : ""}`);
    console.log(`  ✗ ${nombre}${detalle ? ` — ${detalle}` : ""}`);
  }
}

const url = process.env.DIRECT_URL || process.env.DATABASE_URL || "";
if (!["127.0.0.1", "localhost"].includes(new URL(url || "postgresql://x@invalido/x").hostname)) {
  console.log("✗ Esta prueba borra lo que importa: sólo se ejecuta contra una base en localhost.");
  process.exit(1);
}
const GRABACIONES = process.env.QA_GRABACIONES;
const SERVICIO = (process.env.INGESTA_VALIDADOR_URL || "").replace(/\/+$/, "");
if (!GRABACIONES || !SERVICIO) {
  console.log("✗ Faltan QA_GRABACIONES e INGESTA_VALIDADOR_URL (ver cabecera).");
  process.exit(1);
}
await exigirServidor();
if (!CHROME) {
  console.log("T23 · navegador: OMITIDA — no hay Chrome/Chromium.");
  process.exit(0);
}
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
const prisma = new PrismaClient();
const CODIGO = "SEC-1-ALG-CAP42-V2_2";

// ── Datos sintéticos ────────────────────────────────────────────────────────
const b = (tipo, extra = {}) => ({ tipo, texto: null, katex: null, respuesta: null, nivel: null, parafraseado: false,
  alternativas_omitidas: false, pasos: [], grafico: null, ...extra });
const pasos = (lista) => lista.map(([katex, explicacion]) => ({ katex, explicacion }));
const PAGINAS = {
  3: { pagina: 3, tipo_pagina: "contenido", descartado: ["logotipo"], bloques: [
    b("titulo", { texto: "MATEMÁTICA" }), b("titulo", { texto: "Cálculo Con Enteros" }),
    b("introduccion", { texto: "Aquí combinamos sumas, restas, productos y cocientes de números enteros." }),
    b("regla", { texto: "SUMA DE IGUAL SIGNO. Si dos enteros tienen el mismo signo, se suman y se conserva el signo." }),
    b("ejercicio", { texto: "Resuelve:" }),
    b("ejercicio", { katex: "-3 - 6 =" }), b("ejercicio", { katex: "-7 + 2 =" }), b("ejercicio", { katex: "+11 - 4 =" }),
    b("ejemplo_resuelto", { texto: "Ejemplo:", pasos: pasos([["-2 - 9 = -(2 + 9) = -11", "Se suman y se conserva el signo."]]) }),
    b("definicion", { texto: "El orden de las operaciones es:" }),
    b("regla", { texto: "Primero los signos de colección: ( ), [ ], { }." }),
    b("regla", { texto: "Luego multiplicaciones y divisiones: ×, ÷." }),
    b("regla", { texto: "Al final sumas y restas: +, −." }),
    b("ejemplo_resuelto", { texto: "Calcula:", pasos: pasos([["6 + 4 - 3 + 9 - 2", "Se escriben los términos."],
      ["(6 + 4 + 9) - (3 + 2)", "Se agrupan por signo."], ["19 - 5", "Se suman los grupos."], ["14", "Se restan."]]) }),
    b("ejemplo_resuelto", { texto: "Calcula:", pasos: pasos([["30 \\div 5 + 7 - 12 \\div 3 - 2 \\times 3", "Primero divisiones y multiplicaciones."],
      ["6 + 7 - 4 - 6", "Se resuelven."], ["13 - 10", "Se agrupan."], ["3", "Se resta."]]) }),
  ] },
  4: { pagina: 4, tipo_pagina: "contenido", descartado: [], bloques: [
    b("ejemplo_resuelto", { texto: "Reduce:", pasos: pasos([["24 \\div (2 + 4) + 5 \\times (6 - 3) - 8", "Paréntesis primero."],
      ["24 \\div 6 + 5 \\times 3 - 8", "Se resuelven los paréntesis."], ["4 + 15 - 8", "Productos y cocientes."], ["11", "Sumas y restas."]]) }),
    b("ejemplo_resuelto", { texto: "Reduce:", pasos: pasos([["40 - 3 \\times [12 - (9 - 6 \\div 2)]", "Se empieza por dentro."],
      ["40 - 3 \\times [12 - 6]", "División y resta del paréntesis."], ["40 - 3 \\times [6]", "Resta del corchete."],
      ["40 - 3[2]", "Mal leído."], ["34", "Final."]]) }),
  ] },
  5: { pagina: 5, tipo_pagina: "evaluacion", descartado: [], bloques: [
    "-12 + 5 - 9 + 12 - 20", "48 \\div 4 \\div 3 + 45 \\div 9 \\times 2", "72 \\div [4 \\times 4 - 3 + 2(5 - 3) + 1] + 7",
    "(9 - 2) - (14 - 8) + 6 - 3 + 8 - 5 + (12 - 7) - 4", "(17 - 5) 3 + 4(8 \\div 4) - 27 \\div (11 - 2)",
    "-6 + 9 - (-10) \\cdot 3 \\div (-5)", "21 \\div [-4 + (-2 \\cdot 3 + 7)]", "[(8 - 3) \\div 5 + 7] + 9 \\times 4 12 + 1",
    // Sobran ejercicios (como en el libro real): sus descartes «sobra…» se agrupan.
    "8 - 3 + 2", "5 \\times 4 - 6", "(7 + 3) \\div 2", "-4 + 9 - 1",
  ].map((katex) => b("ejercicio", { texto: "Calcula:", katex, alternativas_omitidas: true })) },
};

async function limpiar() {
  const paquetes = await prisma.paqueteCurricular.findMany({ where: { codigoPaquete: CODIGO }, select: { id: true } });
  const ids = paquetes.map((p) => p.id);
  if (ids.length === 0) return;
  await prisma.$transaction([
    prisma.paqueteEjercicio.deleteMany({ where: { paqueteId: { in: ids } } }),
    prisma.ejercicio.deleteMany({ where: { paqueteId: { in: ids } } }),
    prisma.procedimiento.deleteMany({ where: { paqueteId: { in: ids } } }),
    prisma.nodoConocimiento.deleteMany({ where: { paqueteId: { in: ids } } }),
    prisma.paqueteCurricular.deleteMany({ where: { id: { in: ids } } }),
  ]);
}

const temporal = mkdtempSync(path.join(tmpdir(), "t23-libro-"));
const navegador = await chromium.launch({ executablePath: CHROME, headless: true });
try {
  await limpiar();
  mkdirSync(path.join(GRABACIONES, "paginas"), { recursive: true });
  for (const [n, contenido] of Object.entries(PAGINAS)) {
    writeFileSync(path.join(GRABACIONES, "paginas", `p${String(n).padStart(4, "0")}.json`),
      JSON.stringify({ modelo: "grabacion-qa", uso: { entrada: 1200, salida: 900 }, contenido }));
  }
  // PDF sintético de 6 páginas en blanco, con el Python del proyecto (Pillow).
  const pdf = path.join(temporal, "libro-sintetico.pdf");
  const python = process.platform === "win32" ? ".venv/Scripts/python.exe" : ".venv/bin/python";
  const r = spawnSync(python, ["-c",
    "import sys;from PIL import Image;p=[Image.new('RGB',(595,842),'white') for _ in range(6)];p[0].save(sys.argv[1],save_all=True,append_images=p[1:])",
    pdf]);
  check("PDF sintético generado", r.status === 0 && existsSync(pdf), String(r.stderr));

  // Puertas: sin sesión no hay ticket; el servicio no acepta tickets falsos ni orígenes ajenos.
  const sinSesion = await fetch(`${BASE}/api/admin/ingesta/libro/sesion`, { method: "POST" });
  check("sin sesión, la ruta del ticket responde 401", sinSesion.status === 401, String(sinSesion.status));
  const falso = await fetch(`${SERVICIO}/libro/armar`, { method: "POST", headers: { Authorization: "Ticket v1.9999999999.0123456789abcdef." + "0".repeat(64) }, body: "{}" });
  check("el servicio rechaza un ticket mal firmado (401)", falso.status === 401, String(falso.status));
  const ajeno = await fetch(`${SERVICIO}/libro/recortar`, { method: "OPTIONS", headers: { Origin: "https://otro-sitio.example" } });
  check("el servicio no abre CORS a otros orígenes (403)", ajeno.status === 403, String(ajeno.status));

  const admin = await iniciarSesion(BASE, process.env.ADMIN_EMAIL || "admin@mentoriamath.local", process.env.ADMIN_PASSWORD || "Admin-2026");
  check("sesión de SUPERADMIN", Boolean(admin));
  const contexto = await navegador.newContext({ viewport: { width: 1280, height: 1000 } });
  await contexto.addCookies(admin.split(";").map((par) => {
    const [nombre, ...resto] = par.trim().split("=");
    return { name: nombre, value: resto.join("="), url: BASE };
  }));
  const pagina = await contexto.newPage();
  // La primera visita a cada página compila en el servidor de desarrollo.
  pagina.setDefaultNavigationTimeout(120_000);
  pagina.setDefaultTimeout(60_000);
  const erroresConsola = [];
  pagina.on("pageerror", (e) => erroresConsola.push(String(e)));
  pagina.on("dialog", (d) => d.accept());

  await pagina.goto(`${BASE}/admin/importar`, { waitUntil: "networkidle" });
  await pagina.getByRole("link", { name: "Subir libro (PDF)" }).click();
  await pagina.waitForURL(/\/admin\/importar\/libro$/);
  check("«Importar Paquete JSON» tiene el botón «Subir libro (PDF)»", (await pagina.locator("h1").innerText()) === "Subir libro (PDF)");
  check("«Procesar capítulo» empieza deshabilitado (falta el PDF)", await pagina.getByTestId("procesar-libro").isDisabled());

  await pagina.getByTestId("archivo-libro").setInputFiles(pdf);
  await pagina.getByTestId("capitulo-numero").fill("42");
  await pagina.getByTestId("capitulo-desde").fill("3");
  await pagina.getByTestId("capitulo-hasta").fill("5");
  await pagina.getByTestId("procesar-libro").click();
  await pagina.getByTestId("estructura-minima").waitFor({ timeout: 240_000 });

  const progreso = pagina.getByTestId("progreso-libro").locator("li");
  const estados = await progreso.evaluateAll((li) => li.map((x) => x.getAttribute("data-estado")));
  const textoProgreso = await pagina.getByTestId("progreso-libro").innerText();
  check("progreso: permiso, recorte, 3 páginas leídas y armado, todo ✓", estados.length === 6 && estados.every((e) => e === "hecho"), `${estados} · ${textoProgreso}`);
  check("el recorte informa el total del libro (6 páginas)", /el libro tiene 6 páginas/.test(textoProgreso), textoProgreso);
  check("cada página informa modelo y fichas", (textoProgreso.match(/grabacion-qa · \d+ bloques · 2[.,]?100 fichas/g) ?? []).length === 3, textoProgreso);

  const estructura = await pagina.getByTestId("estructura-minima").innerText();
  const marcas = await pagina.getByTestId("estructura-minima").locator("li span[aria-hidden]").allInnerTexts();
  check("estructura mínima: todo ✓ salvo la revisión humana pendiente",
    marcas.length === 8 && marcas.slice(0, 7).every((m) => m === "✓") && marcas[7] === "✗", `${marcas} · ${estructura}`);
  check("…3 a 5 procedimientos con «Ahora tú»", /[345] procedimientos paso a paso, todos con «Ahora tú»/.test(estructura), estructura);
  check("…banco en tres niveles con 3 pistas", /ejercicios: \d+ básico, \d+ intermedio, \d+ avanzado/.test(estructura) && /con 3 pistas/.test(estructura), estructura);
  check("…catálogo maestro con institucion_id = null", /es_catalogo_maestro = true, institucion_id = null/.test(estructura));
  check("…validación SymPy y KaTeX sin errores", /Validación SymPy y KaTeX: sin errores \(\d+ verificaciones/.test(estructura), estructura);

  const pizarras = await pagina.getByTestId("pizarra").count();
  const katex = await pagina.locator("[data-testid=pizarra] .katex").count();
  check("la pizarra se dibuja con KaTeX", pizarras > 20 && katex === pizarras, `${katex}/${pizarras}`);
  const voces = await pagina.getByTestId("voz").allInnerTexts();
  const conMarcado = voces.filter((v) => /[\\$^]|\\[a-z]+|[{}]/.test(v.replace(/\{[abc]\}/g, "")));
  check("la voz del avatar no lleva LaTeX", voces.length === pizarras && conMarcado.length === 0, conMarcado.slice(0, 3).join(" | "));
  const descartes = await pagina.getByTestId("descartes").textContent().catch(() => "");
  check("lo ambiguo se informa como descartado («número tras otro sin operador»)", /número tras otro sin operador/.test(descartes), descartes.slice(0, 300));
  // 21-12-2026: los descartes iguales se agrupan y cada grupo dice qué ítem exacto falló.
  const grupos = pagina.getByTestId("grupo-descarte");
  const resumenDescartes = await pagina.locator("summary", { hasText: "Lo que no entró" }).innerText();
  const totalDescartes = Number(/\((\d+)\)/.exec(resumenDescartes)?.[1] ?? 0);
  check("los descartes repetidos se agrupan («N × …»)", (await grupos.count()) < totalDescartes && /\d+ × /.test(descartes), `${await grupos.count()} grupos / ${totalDescartes}`);
  check("…y cada grupo muestra el ítem exacto (fórmula)", (await pagina.locator("[data-testid=grupo-descarte] .katex").count()) >= 1);
  const ejemplos = pagina.getByTestId("ejemplo-plantilla");
  check("cada plantilla muestra un ejemplo con los valores puestos", (await ejemplos.count()) >= 3 && /Ejemplo con a = \d+/.test(await ejemplos.first().innerText()) && (await ejemplos.first().locator(".katex").count()) === 1);

  check("con revisiones pendientes no se puede enviar a importar", await pagina.getByTestId("enviar-vista-previa").isDisabled());
  const casillas = pagina.getByTestId("casilla-revision");
  const totalCasillas = await casillas.count();
  check("hay marcadores de revisión humana (alternativas, plantillas, paso recortado…)", totalCasillas >= 5, String(totalCasillas));
  const revision = await pagina.getByTestId("revision-humana").innerText();
  check("…incluye el paso que no cuadraba y las respuestas calculadas", /no cuadraba/.test(revision) && /alternativas/.test(revision), revision.slice(0, 300));
  await casillas.first().check();
  check("marcar uno no basta", await pagina.getByTestId("enviar-vista-previa").isDisabled());
  await pagina.getByTestId("marcar-todo").click();
  check("con todo revisado se habilita «Enviar a la vista previa»", await pagina.getByTestId("enviar-vista-previa").isEnabled());

  // La fórmula de un método se puede escribir con letras en la revisión.
  const campoFormula = pagina.getByTestId("formula-metodo").first();
  check("cada método tiene el campo «Fórmula de la pizarra»", (await pagina.getByTestId("formula-metodo").count()) >= 1);
  await campoFormula.fill("a + b = b + a");
  check("…con su vista KaTeX al escribir", (await pagina.getByTestId("formula-metodo-vista").first().locator(".katex").count()) === 1);
  check("…y la pizarra del método la usa", (await pagina.getByTestId("vista-capitulo").innerText()).includes("b+a") ||
    (await pagina.locator("[data-testid=vista-capitulo] .katex-mathml annotation").allTextContents()).some((t) => t.trim() === "a + b = b + a"));

  // El número de capítulo corregido después de procesar cambia el código.
  await pagina.getByTestId("capitulo-numero").fill("43");
  check("el código del paquete sigue al campo «N.º de capítulo»", (await pagina.locator("text=SEC-1-ALG-CAP43-V2_2").count()) === 1);
  await pagina.getByTestId("capitulo-numero").fill("42");

  const [descarga] = await Promise.all([pagina.waitForEvent("download"), pagina.getByTestId("descargar-borrador").click()]);
  const rutaDescarga = path.join(temporal, "paquete.json");
  await descarga.saveAs(rutaDescarga);
  const descargado = JSON.parse((await import("node:fs")).readFileSync(rutaDescarga, "utf8"));
  check("«Descargar paquete» da el paquete importable (raíz con metadata_catalogo…, sin envoltorio)",
    descarga.suggestedFilename() === `${CODIGO}.json` && descargado.metadata_catalogo?.codigo_paquete === CODIGO && !("version" in descargado) && !("revision" in descargado),
    `${descarga.suggestedFilename()} · ${Object.keys(descargado)}`);
  check("…con la fórmula editada y lo revisado", descargado.metodos[0].formula_katex === "a + b = b + a" &&
    [descargado.unidad, ...descargado.metodos, ...descargado.procedimientos, ...descargado.ejercicios].every((x) => !x.revision_humana?.pendiente));
  const [informe] = await Promise.all([pagina.waitForEvent("download"), pagina.getByTestId("descargar-informe").click()]);
  const rutaInforme = path.join(temporal, "informe.json");
  await informe.saveAs(rutaInforme);
  check("el informe del armado se descarga aparte", /capitulo-42-informe-armado\.json$/.test(informe.suggestedFilename()));
  // Informe del cliente: el informe descargado decía 17 «revision_humana_pendiente»
  // aunque su paquete ya estaba revisado.
  const inf = JSON.parse((await import("node:fs")).readFileSync(rutaInforme, "utf8")).informe;
  check("el informe descargado no contradice la revisión (sin «revision_humana_pendiente», con nota)",
    inf && !inf.hallazgos.some((h) => h.codigo === "revision_humana_pendiente") && typeof inf.nota === "string" &&
    inf.resumen.errores === inf.hallazgos.filter((h) => h.severidad === "error").length,
    JSON.stringify(inf?.resumen));

  await pagina.getByTestId("enviar-vista-previa").click();
  await pagina.waitForURL(/\/admin\/importar\?desde=libro$/);
  await pagina.getByTestId("resultado-previsualizacion").waitFor({ timeout: 180_000 });
  const estadoPrev = await pagina.getByTestId("estado-ingesta").innerText();
  const textoPrev = await pagina.getByTestId("resultado-previsualizacion").innerText();
  check("la vista previa recibe el borrador revisado: «Listo para importar»", estadoPrev === "Listo para importar", `${estadoPrev} · ${textoPrev.slice(0, 300)}`);
  check("…con el nombre del capítulo", (await pagina.getByTestId("archivo-elegido").innerText()).includes(CODIGO));

  const maestrasAntes = await prisma.ejercicio.count({ where: { institucionId: null } });
  await pagina.getByTestId("importar-paquete").click();
  await pagina.getByTestId("resultado-importacion").waitFor({ timeout: 180_000 });
  check("importado en borrador", (await pagina.getByTestId("estado-ingesta").innerText()) === "Importado");
  const paquete = await prisma.paqueteCurricular.findFirst({ where: { codigoPaquete: CODIGO }, select: { id: true, estado: true } });
  const ejercicios = await prisma.ejercicio.findMany({ where: { paqueteId: paquete?.id }, select: { institucionId: true, plantilla: true, ambito: true } });
  check("…sus ejercicios son del catálogo maestro (institucionId = null, ámbito MAESTRO)", ejercicios.length >= 9 && ejercicios.every((e) => e.institucionId === null && e.ambito === "MAESTRO"), String(ejercicios.length));
  check("…con al menos 3 plantillas", ejercicios.filter((e) => e.plantilla).length >= 3);
  const maestrasDespues = await prisma.ejercicio.count({ where: { institucionId: null } });
  check("…el resto del catálogo maestro no cambia (sólo se suman los nuevos)", maestrasDespues === maestrasAntes + ejercicios.length, `${maestrasAntes} → ${maestrasDespues}`);
  // El informe del armado subido en «Importar Paquete JSON» ya no se rechaza:
  // se toma el paquete que lleva dentro.
  await pagina.goto(`${BASE}/admin/importar`, { waitUntil: "networkidle" });
  await pagina.locator("input[type=file]").first().setInputFiles(rutaInforme);
  check("el informe del armado subido a «Importar paquete» se reconoce y se avisa",
    /informe del armado/.test(await pagina.getByTestId("aviso-ingesta").innerText().catch(() => "")));
  await pagina.getByTestId("previsualizar-paquete").click();
  await pagina.getByTestId("estado-ingesta").waitFor({ timeout: 180_000 });
  const estadoInforme = await pagina.getByTestId("estado-ingesta").innerText();
  const textoInforme = await pagina.getByTestId("resultado-previsualizacion").innerText().catch(() => "");
  check("…y su paquete se previsualiza sin «campos faltantes en la raíz»", !/metadata_catalogo|campo desconocido/i.test(textoInforme) && estadoInforme !== "Rechazado",
    `${estadoInforme} · ${textoInforme.slice(0, 200)}`);

  check("sin errores de JavaScript en la página", erroresConsola.length === 0, erroresConsola.join(" | "));
} catch (e) {
  fallos.push(`excepción: ${e?.stack ?? e}`);
  console.log(`  ✗ excepción: ${e?.stack ?? e}`);
} finally {
  await navegador.close();
  await limpiar().catch(() => {});
  await prisma.$disconnect();
  rmSync(temporal, { recursive: true, force: true });
}

console.log(`\nT23 · Subir libro (PDF) en el navegador: ${ok} OK, ${fallos.length} fallos`);
if (fallos.length) {
  for (const f of fallos) console.log(`  - ${f}`);
  process.exit(1);
}
