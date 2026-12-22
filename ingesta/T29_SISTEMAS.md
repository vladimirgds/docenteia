# T29 · Sistemas de ecuaciones lineales en «Subir libro»

Capítulo «Sistema de ecuaciones lineales» (álgebra, 1.º sec.). Antes, todo el
capítulo se descartaba: el lector de álgebra rechazaba `\begin{cases}`.
Ahora arma métodos, procedimientos y ejercicios, con las mismas reglas que
los demás capítulos de álgebra (anti-plagio T26, verificación con SymPy).

## Qué se admite

- Sistemas **2×2 lineales en x, y** con **solución única**:
  `\begin{cases} 3x + 2y = 16 \\ 5x - 3y = -5 \end{cases}`.
  Las filas pueden venir desordenadas (`3(x + 2) = 2y`).
- No lineales (`xy = 12`), incompatibles o indeterminados: se descartan con
  su motivo en el informe.
- La respuesta es el par **«(2; 5)»**. El verificador acepta también
  `(2, 5)`, `\{(2; 5)\}`, `x = 2, y = 5`, `y = 5; x = 2`.

## Lectura de Gemini

Gemini escribe el sistema de varias formas; todas pasan a `cases` antes de
analizarlo (`extraccion/sistemas.normalizar`, llamado desde `sanear_katex`
y `algebra.preparar`):
`\left\{\begin{array}{l} … \end{array}\right.`, `aligned`, `&` de
alineación, `$…$` en línea. QA con una copia «estilo Gemini» de las
págs. 49–52: mismo resultado que con la transcripción.

## Verificador

- `verificador/sistemas.py`: `es_sistema`, `filas`, `analizar_sistema`,
  `analizar_par`, `formatear_par`.
- Una cadena de pasos se comprueba **sistema a sistema**: cada paso es un
  sistema completo y la solución del anterior debe cumplir todas sus filas.
  Un paso que suelta el sistema («19x = 38» solo) no se puede comprobar; por
  eso los pasos los escribe el sistema.
- `validar_latex` valida cada fila; `{cases}` es el nombre del entorno, no
  un hueco de plantilla. Un hueco real `{a}` en un ejercicio que no es
  plantilla sigue rechazándose (`hueco_sin_resolver`).

## Pasos: el método que nombra el libro

El ejemplo del libro dice qué método usa («Resuelve por sustitución»). El
sistema escribe los pasos de ese método; si no cuadra, por reducción:

| Método | Pasos (cada uno, un sistema completo) |
|---|---|
| Reducción | multiplicar → sumar (se elimina ye) → despejar x → reemplazar → despejar y |
| Sustitución | despejar la letra con coeficiente 1 → sustituir → reducir → despejar → reemplazar |
| Igualación | despejar ye en las dos → igualar → resolver → reemplazar |

Toda la cadena pasa `verificar_cadena` antes de usarse. El procedimiento
queda con revisión humana («Pasos escritos por el sistema con el método
de …»). Si el capítulo trae más ejemplos que plazas, cada método del libro
conserva su procedimiento.

## Anti-plagio

- Ejercicios y «Ahora tú»: **variantes**. Se conservan los primeros miembros
  y se elige otro par entero; se recalcula el número de la derecha
  («3y − 7» pasa a «3y − 9», no a «3y − 7 − 2»).
- **Sin plantillas**: la app no guarda un par como respuesta de plantilla.
  El borrador muestra la advertencia «0 plantillas», como en los capítulos
  de conjuntos e intervalos. No impide importar.

## Niveles

- Básico: una incógnita se elimina sumando o restando tal cual.
- Intermedio: hay que multiplicar.
- Avanzado: filas desordenadas o solución con fracciones.

## App

`lib/matematicas/latex-motor.ts`: un sistema se traduce a filas
separadas por «;» (`x + y = 6 ; x - y = 2`). El validador ya no lee
`{cases}` como hueco. El motor no lo resuelve: queda la respuesta
verificada por SymPy, como en los demás ejercicios de álgebra importados.
T19 (`qa/t19-latex-motor.mjs`): 47/47.

Ya existía antes de este cambio y no se tocó: en un texto con LaTeX,
`latexAMotor` reescribe `{a}x` como `a·x`. En el importador, el contrato
de Python rechaza antes ese hueco.

## Resultado con las páginas reales (49–52)

5 métodos · 5 procedimientos (reducción, sustitución, igualación) ·
12 ejercicios (6 básico, 3 intermedio, 3 avanzado) · 0 rechazos del
validador de la app · vista previa «Listo para importar» · importado.

Pruebas: `tests/test_sistemas_t29.py` (ejemplos genéricos, no del libro).
