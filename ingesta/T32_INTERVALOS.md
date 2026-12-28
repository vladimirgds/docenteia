# T32 · Intervalos en «Subir libro» (cap. «Intervalos»)

## Qué cambia

Antes, ningún ejercicio de intervalos se podía verificar: el verificador no leía
`⟨a; b]`, `x ∈ …`, uniones ni desigualdades dobles. El capítulo salía con
0 métodos, 0 procedimientos y 0 ejercicios (21 descartes).

Ahora (páginas reales del libro, PDF 53–55):

| | Antes | Ahora |
|---|---|---|
| Métodos | 0 | 5 (abierto, cerrado, mixto ×2, infinito) |
| Procedimientos con «Ahora tú» | 0 | 4 (3 con los pasos del libro) |
| Ejercicios B/I/A | 0 | 12 (4/4/4) |
| Plantillas | 0 | 3 (una con a, b, c) |
| Descartes | 21 | 5 |

Los 5 descartes tienen motivo:
- 2 gráficos que sólo vienen como texto;
- 1 verdadero/falso;
- 1 ejemplo que sobra;
- 1 ejemplo sin «Ahora tú».

La copia «estilo Gemini» da lo mismo (5/4/12/3, 0 hallazgos).

## Notación

Se usa la notación peruana: `\langle a; b\rangle`, `[a; b]`, `+\infty`, `;` entre
extremos. También se leen `]a; b[`, `(a, b)`, `\left]`, `\lbrace`, `\cup`, `\cap`,
`\setminus`, `\emptyset` y `\mathbb{R}`.

| Enunciado | Respuesta |
|---|---|
| `-3 < 2x+1 \le 7` | `\langle -2; 3]` |
| `A = [-2; 5\rangle;\ B = \langle 1; 8];\ A \cap B` | `\langle 1; 5\rangle` |
| `x \in [-2; 3\rangle;\ -2x + 1` | `\langle -5; 5]` (el sentido cambia) |
| `x \in \langle 2; 7\rangle;\ \max_{\mathbb{Z}}(x)` | `6` |
| `x \in \langle 2; 7\rangle;\ \max(x)` | sin máximo → se descarta |
| `2 < x < 27;\ x \in \langle m; n\rangle;\ n^{1/3} + m` | `5` |

## Verificador (`verificador/intervalo.py`)

- Lee conjuntos con SymPy. La intersección pesa más que la unión y la diferencia.
  Admite paréntesis, nombres (A, B), ∅ y ℝ.
- Las condiciones se resuelven desigualdad por desigualdad y se intersecan.
- **Desigualdad doble**: cuenta como intervalo sólo si hay una única letra.
  «a > b > 0» (T31) es un orden entre dos incógnitas y sigue en el verificador de
  valores condicionados.
- **Lo pedido**:
  - el conjunto;
  - los valores de una expresión (imagen continua);
  - máximo o mínimo en ℝ, ℤ, ℤ⁺ o ℤ⁻;
  - sumas y restas de lo anterior (máx + mín, n^{1/3} + m);
  - extremos con letras.
- **Cadenas**: cada paso se comprueba como «enunciado ⇒ paso»:
  - pertenencia;
  - desigualdad;
  - igualdad;
  - identificación de letras.

## Ingesta (`extraccion/intervalo.py` + `algebra.py` + `capitulo.py`)

- `armar` normaliza lo que escribe el modelo. Distingue `\infty` de `\in`.
- Lo pedido se toma de las palabras:
  - «máximo valor», «menor entero», «enteros positivos», «suma»;
  - «mayor o igual» no cuenta como «máximo».
- **Pasos**: los del libro, si todos pasan KaTeX y el verificador. Si no, los
  escribe el sistema sobre la recta numérica. Ejemplos:
  - «Restamos 1 a los tres miembros»;
  - «Despejamos x en la condición»;
  - evaluar en los extremos.
- **Métodos** desde la definición del libro: «I = {x ∈ ℝ / a < x < b}» pasa a ser
  «a < x < b ⇒ x ∈ ⟨a; b⟩».
  - El ejemplo es una variante propia, no un ejercicio del banco.
  - La explicación tiene 2–3 oraciones; incluye el extremo abierto/cerrado o el
    infinito.
  - «desde a, incluyendo a» pasa a «desde a (incluido)», porque la «a» final se
    lee como preposición.
- **Plantillas**:
  - sólo intervalos numéricos;
  - la incógnita a pasa a x;
  - la fórmula se ajusta y se comprueba en todas las combinaciones.

## App (TypeScript)

- `lib/matematicas/intervalos.ts`, usado por `compararRespuesta`. Antes la
  respuesta se comparaba como texto. Ahora se acepta:
  - `[-2; 3⟩` = `[-2,3)` = `-2 ≤ x < 3` = `x ∈ [-2; 3>`;
  - las uniones en otro orden.
  - Una respuesta con un extremo equivocado sigue mal.
- Validador: los corchetes de intervalo (`[a; b⟩`, `\left]`) ya no cuentan como
  delimitador sin cerrar. `\mathbb{Z}` ya no se lee como hueco de plantilla.
- `qa/intervalos.mjs`: 41 comprobaciones, añadido a `npm test`.

## Corrección de T31

El «qué se hace» de los procedimientos condicionados decía «con las raíces». Ahora
dice «calcular el valor que se pide».

## Pruebas

- `tests/test_intervalo_t32.py`: 50 pruebas, incluido el capítulo completo con
  páginas limpias y estilo modelo.
- `tests/test_algebra_t27.py`: `A = [-2; 5\rangle` sola (sin pedido) sigue
  rechazada; el motivo ahora es «no se pudo leer el intervalo y lo que se pide».
- Regresión de los capítulos 2–20 contra d780716; QA en el navegador de los
  capítulos 19 y 8 con el libro real.
