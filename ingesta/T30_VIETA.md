# T30 · Suma y producto de raíces en «Subir libro» (cap. «Ecuación cuadrática III»)

## Qué cambia

Antes, «Calcula la suma de sus raíces: 2x² − 3x + 7 = 0» se leía como «resuelve la
ecuación»: se perdía la pregunta, y la regla «x₁ + x₂ = −b/a» se descartaba (el
verificador no admitía x₁, x₂). El capítulo salía con 0 métodos y 0 procedimientos.

Ahora el enunciado junta la ecuación y la pregunta, separadas por «;»:

| Enunciado | Respuesta |
|---|---|
| `2x^2 - 3x + 7 = 0;\ x_1 + x_2` | `\frac{3}{2}` |
| `5x^2 - 3x + 2 = 0;\ M = x_1 + x_2 + x_1 \cdot x_2` | `1` (o `M = 1`) |
| `a x^2 - 8x + 4 = 0;\ x_1 + x_2 = 2` | `4` (o `a = 4`) |
| `x^2 - (m + 1)x + 6 = 0;\ x_1^2 + x_2^2 = 13` | `\{-6, 4\}` |

## Verificador (`verificador/vieta.py`)

- La pregunta debe ser **simétrica** en x₁ y x₂. Se reduce a S = x₁ + x₂ y P = x₁x₂ con
  `symmetrize` y se sustituye S = −b/a, P = c/a. Las raíces no se calculan, así que
  también vale con raíces complejas o dobles.
- **Condición**: la ecuación lleva UN parámetro. Se resuelve la condición y se
  descartan los valores que anulan a (la ecuación dejaría de ser cuadrática).
- **Sin condición y con letras** (la regla del libro `a x^2 + b x + c = 0;\ x_1 + x_2`)
  el valor es simbólico (−b/a). Sirve para comprobar la regla del método; un
  ejercicio necesita un número como respuesta.
- **Cadenas** (procedimientos): cada paso es una igualdad con x₁, x₂, el nombre (M) o
  el parámetro. Es válido si sus miembros valen lo mismo con la ecuación (y con el
  parámetro hallado). Un paso con x es válido si es la misma ecuación reordenada.
  En el contrato, los pasos de un procedimiento de raíces se enlazan siempre con
  el enunciado, no con el paso anterior.
- Se rechaza, con un motivo claro:
  - «x₁ − x₂» (no simétrico);
  - grado distinto de 2;
  - otra incógnita (y, z);
  - una condición sin parámetro que hallar.
- `latex.py` valida x₁, x₂ como letras sueltas y cada pieza separada por «;».

## Ingesta (`extraccion/vieta.py` + `algebra.py`)

- `pregunta(texto)` lee la pregunta del texto del libro:
  - «suma / producto de sus raíces», con «es / sea / igual a» y un número en cifras
    o en palabras (también «menos tres»);
  - «la suma … sea igual al producto»;
  - «suma de los cuadrados», «suma de las inversas».
- `normalizar` acepta la notación del modelo: `x_{1}`, `\dfrac`, la fórmula en el texto.
- Ítem `tipo="vieta"`, `accion="calcular"`. Niveles:

  | Nivel | Qué pide |
  |---|---|
  | Básico | Suma o producto con la ecuación ordenada |
  | +6 puntos | Hay que ordenar la ecuación |
  | Intermedio | Hallar el parámetro con una condición simple |
  | Avanzado | Expresiones como x₁² + x₂², o dos valores del parámetro |

- **Variantes**:
  - Pregunta de valor: cambian sólo los números de la ecuación; la pregunta se conserva.
  - Condición: cambia también el número de la condición.
  - La variante debe tener la misma forma y una respuesta igual de «limpia».
- **Plantillas**:
  - Sólo para preguntas de valor, con la fórmula de respuesta (p. ej. `({b})/({a})`).
  - No se crea una plantilla cuya respuesta no depende de los huecos (producto con el
    hueco sólo en b).
  - Con una condición no hay plantilla: la respuesta es el parámetro.
- **Procedimientos**: se usan los pasos del libro si TODOS se comprueban y llegan a la
  respuesta. Si no, el sistema escribe pasos estándar (con revisión pendiente):

  | # | Paso |
  |---|---|
  | 1 | Ordenar la ecuación, si hace falta |
  | 2 | Suma = −b/a y producto = c/a |
  | 3 | Simplificar |
  | 4 | Identidad (x₁² + x₂² = (x₁ + x₂)² − 2x₁x₂) |
  | 5 | Reemplazar |
  | 6 | Quitar denominadores |
  | 7 | Despejar o factorizar |

- **Métodos**:
  - La regla del libro se comprueba con letras y va en la pizarra:
    `a x^2 + b x + c = 0;\ x_1 + x_2 ⇒ x_1 + x_2 = −b/a`.
  - El ejemplo es una variante de un ejemplo o ejercicio del capítulo que pregunta lo
    mismo.
- **Voz**:
  - «equis uno», «equis dos», y «equis uno por equis dos» cuando van juntas.
  - Las pistas van en palabras, sin «x²» ni «=».

## QA con el libro real (cap. 17, págs. 46–48)

**Resultado del capítulo**

| Qué | Antes | Ahora |
|---|---|---|
| Métodos | 0 | 2 (suma y producto, con la regla general) |
| Procedimientos | 0 | 5 |
| Ejercicios | 9 (que sólo resolvían la cuadrática) | 9 (3/3/3) |
| Plantillas | 0 | 4 (una con {a}, {b}, {c}) |

- Los 5 procedimientos usan los pasos del libro, todos comprobados, con «Ahora tú».
- Fuera, con su motivo: «x₁ − x₂ = 4» (no simétrico) y «ecuaciones equivalentes, T = √(ab)».

**Comprobaciones**

- Copia desordenada «estilo Gemini» (`x_{1}`, `\dfrac`, fórmulas en el texto, «Ejemplo:»
  suelto): da el mismo resultado. Los 5 descartes de más son los «Ejemplo:» vacíos.
- Validador de la app: 0 rechazos en el cap. 17 y en todos los capítulos 2–21. Los
  demás capítulos quedan igual que antes.
- KaTeX: las 53 fórmulas del paquete se dibujan sin error.
- Pantalla «Subir libro»: 44 verificaciones SymPy y 112 combinaciones de plantillas.
  Resultado «Listo para importar», importado, sin errores de JavaScript.
- Pruebas: `tests/test_vieta_t30.py` (47 pruebas, ejemplos genéricos que no son del libro).
