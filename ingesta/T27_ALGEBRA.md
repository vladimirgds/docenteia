# T27 — Álgebra en «Subir libro» (capítulos con letras)

Fase «Álgebra en Subir libro» (opción A del cliente, 2026-12-21). Hasta T25 el
ensamblador sólo entendía aritmética y ecuaciones exponenciales; los capítulos
de expresiones, productos notables, factorización, ecuaciones e inecuaciones
salían vacíos. Ahora los lee `extraccion/algebra.py`.

## Principio

`algebra.py` lee cada fórmula con el **mismo analizador del verificador del
contrato** (`verificador.normalizar`) y calcula con SymPy. Antes de aceptar un
ítem, una plantilla, un paso o una fórmula de método, lo pasa por
`verificar_ejercicio` / `verificar_cadena`: lo que llega al paquete ya lo
aceptó el verificador que usa el validador.

## Qué se admite

| Tipo | Respuesta | Ejemplo genérico |
|---|---|---|
| Reducir / efectuar | forma desarrollada | `(x+7)^2` → `x^2 + 14x + 49` |
| Factorizar (por instrucción o en un capítulo de factorización) | forma factorizada legible | `x^2+9x+20` → `(x+4)(x+5)` |
| Ecuación de una incógnita (1.º y 2.º grado) | valor o conjunto | `x^2-x-20=0` → `{-4, 5}` |
| Inecuación de primer grado | desigualdad | `2(x+3)-(x+1)>9` → `x > 4` |
| Términos semejantes («mismo exponente», «≡») | igualdad de exponentes | `5y^{n+4}`, `2y^9` → `n + 4 = 9` |

Si la incógnita no es `x`, se escribe con `x` (el contrato verifica en `x`).
Las letras pegadas (`ab`) se separan (`a b`): el verificador las rechaza por
ambiguas.

**Aún no** (se informa en «Lo que no entró» con su motivo): sistemas de
ecuaciones, intervalos y operaciones con conjuntos, ejercicios con condiciones
(«a + b = 5, ab = 8; halla a² + b²»), ecuaciones con parámetros literales,
notación x₁/x₂ y Δ, relaciones y funciones. Requieren ampliar el verificador
del contrato (T1).

## Métodos, procedimientos y banco

* **Métodos**: la regla general con letras si el libro la trae
  (`(p+q)^2 = p^2 + 2pq + q^2`, verificada como identidad) y un ejemplo con
  números. En capítulos de teoría, el método se **deriva de la definición**
  (coeficiente por parte variable: `6a^3b^2 = 6 · a^3b^2`), con un ejemplo
  propio.
* **Procedimientos**: los pasos del libro (el cliente autoriza copiarlos),
  comprobados uno a uno con SymPy; se recorta donde un paso no cuadra y el
  resultado final lo escribe el sistema. Cuadráticas: termina en los factores
  o, si las raíces no son racionales, en el cuadrado completo. Si el capítulo
  trae menos de 3 ejemplos resueltos, el sistema escribe el procedimiento sobre
  una variante de un ejercicio (marcado para revisión). «Ahora tú»: siempre una
  variante; una regla sólo con letras se practica con números (`(x+3)^2`).
* **Banco** (anti-plagio, T26): plantillas sin los valores del libro o
  variantes concretas; las de factorización cambian los números **dentro de los
  factores** para conservar la forma (diferencia de cuadrados, trinomio cuadrado
  perfecto, aspa simple, agrupación). Las constantes de una ecuación lineal se
  mueven de `a` en `a` (coeficiente de x) para que la solución siga entera. Si
  el capítulo trae pocos ejercicios, se completa el mínimo con más variantes de
  los mismos moldes y se reparten los tres niveles.
* **Plantillas que la app puede guardar**: al importar, la app evalúa la
  fórmula de cada plantilla (`lib/docente/validador.ts`) y guarda la respuesta
  de la primera combinación. Por eso la fórmula se escribe en su notación
  plana (`({b})/(3)`, `x^{2}({c} + {b})`) y no en LaTeX (`\frac`, `\left`).
  Las que la app no puede evaluar —conjuntos de soluciones `\{…\}`,
  desigualdades o intervalos, y raíces (`sqrt(9)` quedaría sin simplificar
  dentro de un producto)— pasan a **variantes concretas**: es el caso de las
  inecuaciones, las cuadráticas con dos raíces y la diferencia de cuadrados.
  Ampliar la app para esas respuestas sería otro bloque.
* **Mínimo de 3 plantillas** (IC): si el banco trae menos, se buscan en los
  moldes no usados y en los ejemplos resueltos, y reemplazan un ítem concreto
  del mismo nivel. Si no hay de dónde, queda la advertencia del contrato.
* **Capítulos de teoría con la lectura real del modelo** (cap. 5 en staging,
  2026-12-22): el modelo deja las fórmulas en el texto (`$8x^{a+2}$`) con el
  campo `katex` vacío, separa «Ejemplo:» de su fórmula y escribe `7x^1`.
  Ahora: las fórmulas en línea pasan al campo `katex`; `x^1` se lee como `x`;
  el método «Partes de un término algebraico» toma un término de cualquier
  bloque (sólo si el capítulo define el término algebraico) y, si no queda
  ninguno legible, usa uno propio (`6a^3b^2`), marcado para revisión. Si el
  libro no da el mínimo de 9 ejercicios, el sistema escribe los suyos desde la
  definición de términos semejantes (igualdades de exponentes, tres por nivel,
  una con `{a}`, `{b}`, `{c}`), marcados «Ejercicio propio del sistema» y con
  revisión humana pendiente; también sirven para los procedimientos que
  escribe el sistema.
* **Voz**: se lee el enunciado tal como está escrito (no la versión
  simplificada por SymPy, que revelaría la respuesta).

## Verificador

`verificar_cadena` ahora acepta identidades con `x` y otras letras (la de
Stevin `(x+a)(x+b) = x^2 + (a+b)x + ab`), igual que ya aceptaba las que no
tienen `x`. Una identidad falsa sigue rechazándose.

## Pruebas

`tests/test_algebra_t27.py` (ejercicios genéricos, no del libro): lectura y
respuesta, motivos de lo no admitido, voz, títulos, plantillas verificadas sin
valores del molde, variantes que conservan la forma, cadenas recortadas,
cuadrado completo, identidades, términos semejantes y dos capítulos
ensamblados (productos notables y uno de teoría).

QA con las páginas reales del libro (transcripción grabada, fuera del repositorio)
por la pantalla «Subir libro», capítulo por capítulo.
