# T9 — Matriz de requisitos (estado verificado en código y pruebas)

Documento interno. Fuente de los requisitos: «Ingesta Curricular JSON» (IC),
Anexos 1–3, «Esquema e Ingesta» y el historial del cliente (en `docs/`, sólo
lectura). Las decisiones pendientes Dn están en `T3_CLIENT_DECISIONS.md`; las
preguntas de activación, en `DECISIONES_CLIENTE_T7_1.md`.

Un requisito sólo figura como «implementado» si está en el código **y** lo
cubre una prueba. Que lo describa un documento no basta.

Estado a la fecha del commit que añade este archivo (rama
`feat/ingesta-curriculo-b2b`).

**Actualización 2026-12-12.** El cliente confirmó que la referencia del trabajo
es el documento «Ingesta Curricular JSON» (IC). Lo que IC ya define
(Copy-on-Write por docente, generación de SVG, método de extracción, branding,
DNI) deja de figurar como decisión del cliente y pasa a «pendiente de
desarrollo». Siguen dependiendo del cliente: material (PDFs, catálogos,
sílabos), acceso al LLM y la aprobación de las migraciones.

## Clasificación

| # | Requisito (fuente) | Estado | Evidencia / motivo |
|---|---|---|---|
| 1 | Contrato JSON v2.2: estructura, tipos, campos requeridos (A2, IC) | **Implementado** | `ingesta/contrato/` · `tests/test_contrato_t3.py` |
| 2 | Alineación CNEB: competencia y capacidades literales; ciclo deducido del grado (IC, catálogo) | **Implementado** | `contrato/catalogo.py`, `validar.py` · pruebas T3 · paquete real: coinciden |
| 3 | SymPy obligatorio, sin fiarse de claves ni de `verificado_sympy` (IC §A) | **Implementado** | `ingesta/verificador/` (T1) · `test_verificar.py`, `test_plantillas.py`; `qa:revision-curricular` comprueba que `verificado_sympy` se ignora |
| 4 | Plantillas: combinaciones verificadas (IC §B.3) | **Implementado** | T1 · paquete real: 43 combinaciones |
| 5 | Linter/normalizador KaTeX (`\lbrace`, `\rbrace`, `\text`, `\mbox`) (IC §A) | **Implementado** | `verificador/latex.py` (alias `\mbox`→`\text`, `\lbrace`/`\rbrace`) · `test_latex_t2.py` |
| 6 | Pizarra vs. voz: cero LaTeX en la locución (IC §B) | **Implementado** | T2 `latex_en_locucion` · pruebas T2 y `qa:revision-curricular` |
| 7 | SVG < 5 KB sin scripts (A3) | **Implementado** (validación) | `contrato/svg.py` · `test_contrato_t3.py` |
| 8 | «Ahora tú» con respuesta exacta y pista (IC §B.2) | **Implementado** | `validar.py` (`ahora_tu`) · pruebas T3 |
| 9 | 3 pistas por ejercicio (Virrey) | **Valor por defecto conservador** | Regla `pistas` = exactamente 3 (`validar.py`), hoy aviso (D5); estricto = error. Insignia «Pistas: n/3» en la revisión |
| 10 | Revisión Admin: subir JSON, tres pestañas, vista previa KaTeX, validación real | **Implementado** | `/admin/revision` · `qa:revision-curricular`, `qa:revision-curricular-http`, navegador |
| 11 | Identidad del capítulo sin inventar ids del MINEDU (D2) | **Implementado** (derivada `der.…`) | `lib/ingesta/identidad.ts` · pruebas U2/U3 |
| 12 | **Lista de correcciones accionable** (este incremento) | **Implementado** | pestaña «Correcciones» · secciones C/C2/C3 de `qa:revision-curricular` |
| 13 | Separar validado / importable / importado / publicado | **Implementado** (en revisión) | «Estado del paquete» en «Correcciones»; importado/publicado son siempre «no» porque nada se importa desde aquí |
| 14 | Reproducibilidad del resultado | **Implementado** | Huella SHA-256 del archivo en pantalla y en el informe descargable; prueba C3: mismo archivo → misma huella y lista |
| 15 | Cantidades mínimas: 3–5 procedimientos, 9–12 ejercicios, ≥ 3 plantillas, 3 niveles (IC §B) | **Valor por defecto conservador** | Avisos (D5); la política estricta los vuelve errores. Ahora se puede **simular** sin cambiar la vigente |
| 16 | `formula_katex`/`locucion_avatar` en ejercicios (IC sí, A2 no) | **Valor por defecto conservador** | Opcionales + aviso (D1). Ver «Incoherencia conocida» |
| 17 | Desempeño literal del catálogo (D3) | **Valor por defecto conservador** | Aviso; estricto = error |
| 18 | Política de lote: revertir u omitir (A3, D6) | **Valor por defecto conservador** | `revertir` |
| 19 | Campos fuera del contrato (D7) | **Valor por defecto conservador** | Aviso; estricto = rechazo |
| 20 | Ids oficiales de capítulo | **Bloqueado: decisión del cliente** | El catálogo recibido no trae `capitulos[]` (D2, T7.1 P4) |
| 21 | Capítulos con varias competencias y marca de revisión docente | **Bloqueado: decisión del cliente** | D4 |
| 22 | Copy-on-Write con «Restaurar versión original» (IC §C, Hito 3) | **Implementado** (T22, bloque E) | Migración `20261218130000_copy_on_write`. El docente que edita un ejercicio, un ejemplo o el guion de un tema del catálogo guarda la versión de su colegio; el original se oculta sólo allí; «Restaurar versión original» la archiva. `qa/t22-copia-escritura.mjs` 40/40. Ver [`T22_PENDIENTES_CERRADOS.md`](T22_PENDIENTES_CERRADOS.md) |
| 23 | Cambio de motor de un tema y ejercicios privados (mitad pendiente de R7) | **Bloqueado: decisión del cliente** | `S1_AUTORIZACION.md` |
| 24 | Flujo guardar → validar → publicar por capítulo | **Bloqueado: decisión del cliente** | T7.1 P6; la pantalla no publica |
| 25 | Importar a la base (botón «Importar Paquete JSON», una transacción) (IC §A) | **Bloqueado: aprobación de migración (cliente)** | Importador T6 y ruta T7 hechos y probados en PGlite/PostgreSQL desechable, pero desactivados: `ALMACEN = null` (`lib/ingesta/admin-servidor.ts`), bandera de importación apagada, migración T5 sin aprobar. Falta el botón en el panel (sólo hay API). Los `subitems` aún no se guardan |
| 26 | `prisma/seed-libros.ts` (IC §A) | **Bloqueado: infraestructura** | Depende de la migración y del almacén (25) |
| 27 | Validador Python en el servidor desplegado | **Implementado** (T14) | Servicio `ingesta/servicio.py` en Render + modo remoto del puente (`INGESTA_VALIDADOR_URL`/`_TOKEN`). Verificado por el cliente en staging (2026-12-12): cap01 0 errores, 31 verificaciones. `qa:ingesta-remoto`, `test_servicio_t14.py`. Ver `T14_SERVICIO_VALIDADOR.md` |
| 28 | Catálogos de Primaria (5.º–6.º) y Superior (Matemática Básica, Cálculo I/II, Álgebra Lineal) | **Bloqueado: cliente (material)** | D8: sólo hay catálogo oficial de Secundaria. Los archivos por grado recibidos no coinciden con la redacción oficial (el de 4.º está truncado). Superior no tiene CNEB: hacen falta los sílabos |
| 29 | Extracción multimodal de PDFs (IC §A) | **En curso (T16): extracción por página implementada; falta el ensamblado del capítulo y la ejecución real del piloto** | `ingesta/extraccion` · `test_extraccion_t16.py` · [`T16_PILOTO_GEMINI.md`](T16_PILOTO_GEMINI.md): página → PNG (pypdfium2), Gemini con `GEMINI_API_KEY`/`GEMINI_MODEL` del entorno, descarte de material ajeno, paráfrasis, sin opción múltiple; tope de páginas y de fichas, una página a la vez, sin reprocesar, registro de fichas. El cliente aprobó el piloto (13-12-2026) y envió el PDF de Álgebra 1.º |
| 30 | Generador programático de SVG / JSXGraph (IC §A, Hitos 1–2) | **Implementado** (generador T16 y columna `grafico_svg`, aprobada el 14-12-2026); **pendiente** los íconos neutros | `ingesta/graficos` · `test_graficos_t16.py` · `qa/t16-graficos-svg.mjs` · [`T16_GENERADOR_SVG.md`](T16_GENERADOR_SVG.md): recta numérica e intervalos, conjuntos (Venn 2–3), plano cartesiano (rectas, parábolas), polígonos; < 5 KB y aceptado por `lib/ingesta/svg.ts`. El importador guarda el SVG seguro en `grafico_svg` (rechaza el peligroso con `svg_inseguro`), la app lo vuelve a comprobar y lo muestra sólo como `<img>` (T16 §5) |
| 31 | Matrícula masiva con `max_alumnos`, licencias (IC §D, Hito 2) | **Implementado** (T11 CSV, T15 Excel; `fecha_expiracion` aplicada en T22, `qa/t22-licencia.mjs` 32/32) | Migración aditiva `20261209100000_instituciones_licencia` (`max_alumnos`, `fecha_expiracion`, NULL). Tope aplicado con el colegio bloqueado (`FOR UPDATE`) en las 5 vías de matrícula; lote todo o nada respecto a la capacidad; contraseña inicial generada; el grado del alumno es el del aula. **T15**: Excel (.xlsx, primera hoja) por la misma ruta y las mismas reglas que el CSV (`lib/gestor/xlsx.ts`). Pruebas: `qa/t11-capacidad.mjs` (PGlite y PostgreSQL, con sección XLSX), `qa/t11-1-concurrencia-pg.mjs`, `qa/t15-importar-xlsx.mjs`, `qa/t15-importar-xlsx-navegador.mjs` (Chrome). La expiración se aplica desde T22 (aviso, sin matrículas nuevas y, tras 15 días de gracia, sin acceso; ver `lib/instituciones/licencia.ts`). Ver `T11_CAPACIDAD_INSTITUCIONAL.md`, `T11_1_CAPACIDAD_ADMINISTRACION.md` y `T15_IMPORTAR_XLSX.md` |
| 32 | Smart Auto-Branding (IC §D, Hito 3) | **Implementado** (T22, bloque C) | Columnas `color_*` (migración `20261218110000_instituciones_marca`); paleta sacada del logo, 2 variantes con vista previa, WCAG AA en OKLCH, variables `--brand-*`. `qa/t22-marca.mjs` 28/28 |
| 33 | **Login cerrado, sin autocreación** (IC §D, Hito 1) | **Implementado** (T10 y T22) | Servidor: `/api/registro` → 410 sin tocar la BD; `/registro` → `/login?aviso=registro-cerrado`. UI: sin «Regístrate» ni «Mira los tutoriales» (retirado al integrar staging, `de74075`); aviso de contacto. Pruebas: `qa/paso1.mjs` §C, `qa/t10-registro-cerrado.mjs`, `qa/pmv3-ronda7.mjs`. Ingreso con **DNI** implementado en T22 (bloque B, `qa/t22-dni.mjs` 33/33). Ver `T10_LOGIN_CERRADO.md` y `T22_PENDIENTES_CERRADOS.md` |
| 34 | Rol Director/Coordinador: activar/desactivar unidades según su sílabo (IC §C, Hito 3) | **Implementado** (T22, bloque D) | Tabla `institucion_temas`; `/director/colegio`; lo desactivado deja de ofrecerse a los alumnos del colegio sin borrar nada. `qa/t22-unidades.mjs` 23/23 |
| 35 | Ejercicios de opción múltiple | **Bloqueado: decisión del cliente** (fuera de IC) | IC no los define; el capítulo 1 del cliente trae 11. En la conversión de prueba se verificó el valor de la alternativa correcta y se omitieron las alternativas |

## Incoherencia conocida (D1) — sin cambiar

En modo predeterminado, el aviso agregado `voz_ejercicio_ausente` cuenta sólo
los ejercicios **sin `locucion_avatar`** (`contrato/validar.py`). Un ejercicio
con locución pero sin `formula_katex` no genera aviso, aunque el mensaje del
aviso nombre ambos campos.

No se ha cambiado porque ninguna especificación lo autoriza:

- `CONTRATO_V2_2.md` (fila `locucion_avatar`) documenta exactamente este
  comportamiento («su ausencia produce una única advertencia»).
- IC define el **contenido** de ambos campos, pero no los hace obligatorios en
  los ejercicios. A2 no los trae.
- La pregunta está abierta como D1.

Mitigación en la revisión: la insignia «Pizarra: falta» se calcula del propio
contenido y aparece igualmente. Si el cliente responde D1, se ajusta el
validador y la prueba correspondiente.

## Siguiente incremento recomendado

~~Cerrar el registro libre (requisito 33)~~ — hecho en T10
(`T10_LOGIN_CERRADO.md`). Las baterías crean ahora sus alumnos por
`POST /api/admin/usuarios` con el SUPERADMIN de la semilla.
