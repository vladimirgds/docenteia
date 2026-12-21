# T24: capítulos de potenciación y ajustes de «Subir libro»

Origen: el informe del cliente del 21-12-2026 sobre las pruebas de ingesta
PDF→JSON en staging.

## 1. «Potenciación I» salía vacío (bloqueador)

**Síntoma.** Cap. 2, págs. 6–9: se leyeron 102 bloques y salieron 0 métodos,
0 procedimientos y 0 ejercicios. La validación mínima A2 falló en
`$.metodos`, `$.procedimientos` y `$.ejercicios`.

**Causa.** El armador (`extraccion/aritmetica.py`) sólo entendía sumas,
restas, productos, cocientes y signos de colección. Todo ejemplo o ejercicio
con un exponente se descartaba como «no aritmético». Un capítulo de
potenciación los lleva todos.

**Arreglo.** La gramática admite ahora:

- **Potencias** con exponente entero, de −20 a 20: `2^3`, `2^{10}`, `(-2)^{4}`,
  `5^{0}`, `2^{-3}` y `\left[(-2)^{2}\right]^{3}`.
  - `-3^2` es `-(3^2)`, como en el libro.
  - `3^2^2` (ambiguo), `0^0` y `2^10` sin llaves se rechazan.
- **Fracciones** `\frac{…}{…}` y `\dfrac{…}{…}`, como división.
- **Expresiones con nombre:** `E = 2^3 + 1` se calcula sin el «E =».
- **Exponentes Unicode:** `2³` → `2^{3}`.
- **Decimales:** el separador del libro se conserva. «5,4» se dibuja `5{,}4`
  y se lee «5 coma 4»; «5.4» se lee «5 punto 4». Así pizarra y voz siempre
  coinciden.

Lo que aún no se arma solo: expresiones con letras (`x^3 \cdot x^5`). Sigue
descartándose, ahora con la fórmula exacta a la vista, para que el docente lo
escriba.

**Contenido generado para potencias:**

- **Títulos de procedimiento:**
  - «Calcular una potencia»;
  - «Producto de potencias de igual base»;
  - «Cociente de potencias de igual base»;
  - «Potencias con exponente cero»;
  - «Potencias con exponente negativo»;
  - «Operaciones combinadas con potencias».
- **Pistas:**
  - la regla de signos de la base negativa;
  - el valor de la primera potencia;
  - exponente cero y exponente negativo explicados.
- **Voz:** «2 al cubo», «menos 3, entre paréntesis, al cuadrado», «2 elevado a
  menos 3», «un octavo».
- **«Ahora tú» y plantillas:** las bases iguales siguen iguales, para que se
  practique la ley del capítulo. Por ejemplo, `2^3 · 2^2` da `3^3 · 3^2` o
  `{a}^{3} \cdot {a}^{2}`. Una base nunca vale 1. La fórmula plana `{a}^(3)` la
  evalúan igual SymPy y la app (`evaluarFormula`).

**Cabecera.**

- «POTENCIACIÓN I» → «Potenciación I»: los números romanos conservan la
  mayúscula.
- El código `CAPnn` sale del campo «N.º de capítulo». Ahora sigue a ese campo
  aunque se corrija después de procesar, y el campo sólo admite enteros de 1 a
  99.

## 2. Exportador e importador JSON

- **«Descargar paquete (JSON)»** entrega sólo el paquete revisado: la raíz
  `metadata_catalogo`, `unidad`, `metodos`, `procedimientos` y `ejercicios`.
  Es lo que acepta «Importar Paquete JSON».
- **«Descargar informe del armado (JSON)»** entrega el envoltorio: versión,
  revisión, descartes e informe. Sirve para revisar.
- **Importar Paquete JSON** reconoce ese informe si se sube por error. Toma el
  paquete que contiene y lo avisa. Se hace en el navegador: el servidor sigue
  validando los bytes exactos que recibe.

## 3. Revisión humana

- **Fórmula de los métodos.** Cada método tiene el campo «Fórmula de la
  pizarra», con vista KaTeX, para escribir la regla general con letras. La
  vista previa de importación la vuelve a validar con SymPy.
- **«Lo que no entró en el borrador».**
  - Las líneas iguales se agrupan («7 × ejercicio: sobra…», con sus páginas).
  - Cada descarte lleva `detalle`: la fórmula o el texto del ítem exacto.
- **Plantillas.** Cada una muestra un ejemplo con los valores puestos.

## 4. Gestión

- **Plantilla CSV de alumnos:** `Nombre;Correo;DNI;Contraseña;Aula`.
- **Renombrar aulas** (gestor y administrador): lápiz en la fila, Intro guarda.
  - `PATCH …/aulas/[id]` acepta `nombre`.
  - Se audita como `AULA_RENOMBRADA`, con el nombre anterior.
  - El gestor sólo renombra aulas de su colegio.

## Pruebas

| Prueba | Resultado |
|---|---|
| `ingesta/tests/test_potenciacion_t24.py` | 30 (capítulo de potenciación inventado, sin texto del libro) |
| `qa/t23-subir-libro-navegador.mjs` | 42 (punta a punta, servicio en modo grabado) |
| `qa/admin-importar-alumnos-navegador.mjs` | 37 (incluye plantilla con DNI y renombrar aulas) |

## Segundo informe del cliente (Potenciación I en staging, 21-12-2026)

| Hallazgo | Causa | Cambio |
|---|---|---|
| 17 errores `revision_humana_pendiente` en el informe aunque el paquete estaba revisado | El informe descargado llevaba la validación hecha **al armar**, antes de la revisión | «Descargar informe del armado» quita los avisos de revisión ya resueltos, recalcula `ok`/totales y añade `nota`. El paquete en sí era importable (D5 es advertencia) |
| 0 ejercicios Básico (advertencia D5) | Una potencia con exponente 0 o negativo, o con base fracción, contaba como Intermedio | `aritmetica.es_potencia_directa`: una sola potencia de un número o de una fracción de números es **Básico** |
| Título «… elevado a la» | Corte a 8 palabras | Si la frase es larga, el título se toma de la forma de la expresión (`_titulo_procedimiento`) |
| Título «1» | Viñeta numerada «1.» | Se quitan viñetas; un título sin dos palabras reales usa el de la expresión |
| «Potencias de siete» con otra fórmula | Se tomaban ejemplos de páginas lejanas | Ejemplos sólo de la misma página o la siguiente; se prefieren los que usan los números que nombra la regla; si ninguno, aviso en la revisión |
| `formula_katex` = `ejemplo_katex` | Una sola igualdad | El ejemplo es una variante calculada (conserva los números que nombra la regla) |
| «Pero también:.» en la introducción | Frase que anuncia una lista | Se omiten oraciones que terminan en «:» o con menos de 3 palabras |
| `^(2)` en `formula_respuesta` | — | Es la sintaxis del evaluador de la app (`evaluarFormula` admite `^`); el validador verificó 178 combinaciones. Sin cambio |
| Resultados fraccionarios en la pizarra | `1/4` | `\frac{1}{4}` |

Pruebas: `tests/test_potenciacion_t24.py` (36), T23 navegador (43).

## Tercer informe: con el capítulo REAL seguía «0 básico» (21-12-2026, noche)

La QA anterior usó un capítulo inventado que sí tenía potencias directas. En el libro real
(págs. 6–9), los 12 ejercicios de «Seguimos practicando» combinan de 3 a 5 potencias, así que
la clasificación fija (pensada para el cap. 1) no dejaba ninguno en Básico.

* `_Ensamblador.nivelar`: si a un nivel le faltan ejercicios, los del capítulo se ordenan por
  `aritmetica.puntaje` (operaciones, potencias, signos de colección, bases negativas,
  exponentes 0/negativos) y se reparten en tercios. Se avisa en la revisión de la unidad y en
  `resumen.niveles_relativos`. El cap. 1 real no cambia (ya tenía 4/4/4).
* Una regla de dos palabras («Exponente cero») tiene ya dos oraciones de explicación.
* Títulos de procedimiento: «Potencia de base negativa con exponente par/impar» y «Escribir
  factores iguales como potencia».

**QA con el libro real (sólo local, no se sube):** las págs. 6–9 se transcribieron a mano con
el formato de Gemini y se pasaron por la pantalla con el PDF real. Resultado: 5 métodos,
5 procedimientos, 12 ejercicios 4/4/4, validación sin errores ni advertencias; después de la
revisión, todo en verde, informe sin errores, «Listo para importar» e «Importado».
