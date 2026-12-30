# T23 · «Subir libro (PDF)»: del PDF al borrador del capítulo (contrato v2.2)

Pedido del cliente (18-12-2026), para cerrar el tramo de ingesta:

1. piloto real con Gemini (Álgebra 1.º, cap. 1) con capturas y el JSON real;
2. pantalla «Subir libro (PDF)» que genera el borrador JSON por capítulo bajo
   el contrato v2.2: KaTeX saneado, validación SymPy y marcadores de revisión
   humana para ejercicios y SVG;
3. separación voz y pizarra: `formula_katex` limpia y `locucion_avatar` en
   español natural, sin LaTeX;
4. estructura mínima por capítulo:
   - métodos con regla y ejemplo;
   - 3–5 procedimientos con «Ahora tú»;
   - 9–12 ejercicios en 3 niveles, con 3 pistas;
   - ≥ 3 plantillas con `{a}`, `{b}`, `{c}`;
5. verificación posterior a la fusión en staging, sin romper el catálogo
   maestro.

## 1. Flujo

```
Navegador (SUPERADMIN)          App (Vercel)                     Servicio de ingesta (Render, Python)
─────────────────────           ────────────                     ─────────────────────────────────────
«Procesar capítulo» ──────────▶ POST /api/admin/ingesta/libro/sesion
                    ◀────────── ticket HMAC (15 min) + URL del servicio
PDF (12 MB) ─────────────────────────────────────────────────────▶ POST /libro/recortar?desde=3&hasta=5
            ◀───────────────────────────────────────────────────── PDF sólo con esas páginas (≈ 0,6 MB)
por página ──────────────────────────────────────────────────────▶ POST /libro/pagina?pagina=k&numero=n  → Gemini (1 llamada)
           ◀────────────────────────────────────────────────────── bloques limpios + fichas
páginas ─────────────────────────────────────────────────────────▶ POST /libro/armar  (determinista, sin modelo)
        ◀──────────────────────────────────────────────────────── borrador v2.2 + revisión + descartes + informe SymPy/KaTeX
revisión humana ✓ ──▶ /admin/importar?desde=libro ──▶ vista previa (valida otra vez) ──▶ importar (BORRADOR, catálogo maestro)
```

- **El PDF no pasa por Vercel**, que tiene un límite de 4,5 MB por petición.
  El navegador lo envía al servicio con un ticket firmado con
  `INGESTA_VALIDADOR_TOKEN`; el token nunca sale de los servidores.
- **Una llamada al modelo por página**. Siguen vigentes los controles del
  piloto: tope diario por proceso, registro de fichas en el log, la clave en
  el servidor y las instrucciones del servidor.
- **Nada se guarda** hasta que el administrador importa desde la vista previa
  de siempre, que vuelve a validar todo.

## 2. Ensamblado del capítulo (`extraccion/capitulo.py`)

**El modelo sólo lee.** Todo lo demás es determinista (`aritmetica.py`,
`saneo.py`):

| Requisito | Cómo |
|---|---|
| Métodos con regla y ejemplo | Cada regla o definición del libro, con un ejemplo verificado en `formula_katex` y `ejemplo_katex`. Una definición que termina en «:» reúne la lista de reglas que la sigue. |
| 3–5 procedimientos con «Ahora tú» | Los ejemplos resueltos del libro, calculados con fracciones exactas paso a paso (ver la nota). «Ahora tú» es la misma expresión con otros números: lo que está en una división no cambia, así que sigue siendo exacta. Si no se puede, se usa un ejercicio del banco, marcado. |
| 9–12 ejercicios en 3 niveles | 9 del libro (3 por nivel cuando hay) y 3 plantillas. Nivel por estructura: sólo sumas y restas → Básico; jerarquía o un signo de colección → Intermedio; signos anidados o ≥ 8 operaciones → Avanzado. |
| 3 pistas por ejercicio | Escalonadas: estrategia, un resultado parcial calculado (p. ej. «lo que está dentro del paréntesis, 3 menos 2, vale 1») y una comprobación (signo y cifras del resultado, sin darlo). |
| ≥ 3 plantillas `{a}`, `{b}`, `{c}` | Hasta 3 enteros fuera de divisiones pasan a huecos, con valores alrededor del original. Todas las combinaciones dan entero. `formula_respuesta` va en notación plana (`*`, `/`, paréntesis), que evalúan igual SymPy y el validador de la app. |
| KaTeX saneado | Unicode (−, ×, ÷), sin `$`, sin el «=» final y con el producto implícito tras un paréntesis. Las expresiones aritméticas se reescriben de forma uniforme; los corchetes van como `\left[ … \right]`. Al final, el linter KaTeX (T2). |
| Voz sin LaTeX | `locucion_avatar`, pistas e introducción en español hablado. «÷» se lee «entre», «-15» «menos 15», «( ); [ ]; { }» «paréntesis, corchetes y llaves». Se comprueba con `validar_locucion`, sin avisos. |
| Respuesta exacta | Si el libro traía alternativas a)–e), no se usan: la respuesta la calcula el sistema y la verifica SymPy. Una respuesta impresa que no coincide se marca. |
| Catálogo maestro | `es_catalogo_maestro: true` e `institucion_id: null` siempre (contrato v2.2). |

**Pasos que no cuadran.** Si un paso no cuadra (en el piloto, un signo menos
que `flash-lite` no leyó), el ejemplo se corta ahí y el resultado lo calcula
el sistema, con un marcador de revisión.

**Validación y descartes.** El borrador pasa el validador del contrato
completo (SymPy en proceso aislado, KaTeX, catálogo CNEB). Lo que no pasa se
retira e informa en `descartes`, junto con lo ilegible o ambiguo («9 × 6 18»)
y lo que sobra por los topes.

### Marcadores de revisión humana

`revision_humana: {pendiente, motivos}` puede ir en la unidad y en cada
método, procedimiento o ejercicio. Está documentado en `CONTRATO_V2_2.md`.

Mientras alguno siga pendiente, el validador da el error
`revision_humana_pendiente` y **el paquete no se importa**. La pantalla los
lista con una casilla cada uno; al enviar a la vista previa, los revisados
pasan a `pendiente: false` y los motivos quedan como constancia.

Se marcan:

- la alineación CNEB elegida automáticamente;
- la introducción;
- las fórmulas de método tomadas de un ejemplo;
- los ejemplos recortados;
- los «Ahora tú» tomados del banco;
- las respuestas calculadas porque el libro traía alternativas;
- los enunciados parafraseados o reescritos;
- las plantillas generadas;
- **todo SVG generado**.

## 3. Piloto real: Álgebra 1.º, capítulo 1 (págs. 3–5)

Lectura real con `gemini-2.5-flash-lite` (17-12-2026):

- 3 llamadas y 9 703 fichas;
- coste estimado de 0,0028 USD (libro completo, unos 0,06 USD).

Ensamblado (`python -m extraccion armar --salida <carpeta> --capitulo 1
--catalogo <catálogo CNEB real>`):

| | |
|---|---|
| Métodos | 4 |
| Procedimientos | 5 (todos con «Ahora tú») |
| Ejercicios | 12: 4 básicos, 4 intermedios, 4 avanzados |
| Plantillas | 3 (una con `{a}`, `{b}`, `{c}`) |
| Pistas | 3 en los 12 ejercicios |
| Revisión humana | 15 marcadores |
| Validación | Catálogo CNEB real: 0 errores y 0 advertencias una vez revisado. 49 verificaciones SymPy y 196 combinaciones de plantillas. La vista previa de la app da «Listo para importar». |

El JSON real (páginas leídas y borrador) **no está en el repositorio**: es
texto derivado del libro. Se entregó aparte al cliente.

**Calidad observada con `flash-lite`.**

- Pierde signos menos en algunos ejemplos: «-7(12)» por «−7 + 12».
- Lee mal un paso de un ejemplo anidado.
- Ambos casos quedan detectados y marcados, nunca importados como verdad.

Con `gemini-2.5-flash` (`INGESTA_GEMINI_MODEL`) se espera menos de esto. La
elección del modelo es del cliente.

## 4. Configuración

**Servicio de ingesta (Render), además de lo de T14/T16:**

| Variable | Valor |
|---|---|
| `INGESTA_PILOTO_HABILITADO` | `1` (ya existe; sin ella, `/libro/recortar` y `/libro/pagina` responden 503) |
| `INGESTA_ORIGENES_PERMITIDOS` | **Nueva.** URL de la app de staging, p. ej. `https://<staging>.vercel.app`, separadas por comas si hay varias. Sin ella, el navegador no puede llamar. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` (o `INGESTA_GEMINI_MODEL`) | Como en T16 |
| `INGESTA_PILOTO_MAX_PAGINAS_DIA` | Opcional (30 por defecto, por proceso) |

**App (Vercel).** Nada nuevo. Usa `INGESTA_CURRICULAR_HABILITADA=true` y
`INGESTA_VALIDADOR_URL`/`INGESTA_VALIDADOR_TOKEN` (T14).

**Sólo pruebas:**

- `INGESTA_EXTRACCION_GRABADA=<carpeta>` responde con páginas grabadas, sin
  modelo.
- `INGESTA_EXTRACCION_REMOTA` y `INGESTA_EXTRACCION_REMOTA_TOKEN` leen a
  través del `/extraer` de otro servicio.

## 5. Pruebas

| Prueba | Resultado |
|---|---|
| `ingesta/tests/test_capitulo_t23.py` | 51 (sin red; páginas y PDF sintéticos) |
| `qa/t23-subir-libro-navegador.mjs` | 31 (punta a punta con el servicio en modo grabado) |
| `qa/verificar-staging.mjs` | 17 en ensayo local |

**`test_capitulo_t23.py` cubre:**

- la aritmética exacta y las expresiones ambiguas;
- el saneamiento de pizarra y voz;
- la estructura mínima;
- las respuestas calculadas;
- el paso recortado;
- el SVG marcado;
- que los marcadores bloquean hasta revisar;
- el ticket (caducidad y falsificación) y CORS;
- `/libro/*`, el tope diario y la CLI.

**`t23-subir-libro-navegador.mjs` cubre:**

- el botón;
- el progreso por página;
- la estructura mínima;
- KaTeX en la pizarra y la voz sin LaTeX;
- los descartes;
- la revisión;
- la descarga;
- la vista previa «Listo para importar»;
- la importación al catálogo maestro (`institucionId` null, ámbito MAESTRO,
  el resto del catálogo intacto).

## 6. Verificación posterior a la fusión en staging

```bash
STAGING_URL=https://<staging> ADMIN_EMAIL=… ADMIN_PASSWORD=… \
  [STAGING_DATABASE_URL=<base de STAGING>] node qa/verificar-staging.mjs
```

Sólo lectura: la vista previa no importa. Comprueba:

1. la salud de la app y de la base;
2. el botón y la pantalla;
3. el ticket, el catálogo y CORS del servicio;
4. que un paquete sintético del catálogo maestro valida contra el CNEB real;
5. con la base: las 4 migraciones de T22, y que ningún ejercicio maestro
   tiene colegio y toda versión de colegio sí lo tiene.

El 18-12-2026, la rama T22 ya estaba fusionada en `feat/pmv3-staging`
(PR #153, `782b56f`).
