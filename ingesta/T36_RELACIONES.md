# T36 · Producto cartesiano y relaciones en «Subir libro» (cap. «Funciones I: Relaciones»)

## Qué cambia

Antes, el capítulo de relaciones salía con 0 métodos, 0 procedimientos y 0
ejercicios. Sus resultados son listas de pares, diagramas sagitales y
cartesianos, y alternativas, y el armador general no sabía calcularlos.

Ahora el verificador entiende este tema y el capítulo se arma a partir de sus
definiciones, como los capítulos de teoría (decisión de la clienta del 21-12-2026).

## Verificador (`verificador/relaciones.py`)

Un enunciado junta los datos y lo pedido, separados por «;». Los «;» que van
dentro de llaves o paréntesis separan elementos.

| Enunciado | Respuesta |
|---|---|
| `A=\{4;7\};\ B=\{1;2;9\};\ n(A \times B)` | `6` |
| `A=\{x \in \mathbb{N} / 3<x \le 6\};\ B=\{0;1\};\ n(A \times B)` | `6` |
| `n(A)=5;\ n(B)=2;\ n(A \times B)` | `10` |
| `A=\{2;4;6\};\ B=\{1;5\};\ R=\{(x;y) \in A \times B / x+y>6\};\ n(R)` | `4` |
| `(x-2;\ 11)=(6;\ y+1);\ x y` | `80` |
| `A \times B=\{(3;1), (6;1), (3;a), (6;8), (10;b), (10;8)\};\ a+b` | `9` |

**Conjuntos.** Son finitos y pequeños:
- por extensión, con números o letras sueltas;
- por comprensión, con naturales o enteros acotados por los dos lados.

**La regla de una relación** admite `<`, `>`, `\le`, `\ge`, `=` y `\ne`, unidas
con `\wedge`.

**Igualdad de pares.** Se resuelven las dos ecuaciones con SymPy, y la solución
debe ser única.

**Producto escrito con letras.** Las letras sólo pueden tomar valores con los que
la lista sea exactamente A × B, sin pares repetidos. Ese valor debe ser único.

**Pasos de un procedimiento.** Cada paso puede ser:
- un conjunto (`A=\{5;6;7\}`);
- los pares (`R=\{…\}`, `A \times B=\{…\}`);
- un cardinal encadenado (`n(A \times B) = 3 \cdot 2 = 6`);
- una igualdad con las letras (`a+b=9`, `a=8`).

Cada paso se compara con lo calculado.

**Ajustes en otros módulos.**
- `verificar.py`, `latex.py` y `contrato/validar.py` reconocen este tipo antes que
  el de intervalos.
- La lista blanca de LaTeX de este tipo admite sólo `\in`, `\times`, `\mathbb`,
  `\wedge`, `\le`, `\ge`, `\ne`, `\cdot`, `\frac` y `\sqrt`. Cada expresión pasa
  por el validador general.

## Ingesta (`extraccion/relaciones.py`)

El módulo se activa cuando el título o el tema habla de relaciones, producto
cartesiano o pares ordenados, o cuando una definición menciona el producto
cartesiano. No se activa en ningún otro capítulo del libro, de 1.º a 20.º.

**Métodos (3):**
- producto cartesiano;
- relación de A en B;
- igualdad de pares ordenados.

Cada uno lleva su ejemplo comprobado paso a paso.

**Procedimientos (5, cada uno con «Ahora tú»):**
- formar el producto cartesiano (con los conjuntos que trae la lectura del libro,
  si los encuentra);
- hallar una relación con su regla;
- hallar una relación con conjuntos por comprensión;
- usar la igualdad de pares;
- hallar las letras de un producto cartesiano.

**Ejercicios (12: 4 básicos, 4 intermedios y 4 avanzados), propios del sistema,
cada uno con 3 pistas.** Entre ellos hay 3 plantillas:
- `n(A)={a}; n(B)={b}`;
- una igualdad de pares con {a} y {b};
- una igualdad de pares con {a}, {b} y {c}.

**Revisión.** Todo queda con revisión humana pendiente. Ningún enunciado del
libro se copia. El código no contiene texto del libro: los conjuntos del libro
sólo se toman de la lectura, al armar el capítulo.

## Resultado (págs. 59–62 del PDF)

| | Antes | Ahora |
|---|---|---|
| Métodos | 0 | 3 |
| Procedimientos («Ahora tú») | 0 | 5 (5) |
| Ejercicios (B/I/A) | 0 | 12 (4/4/4) |
| Plantillas | 0 | 3 (una con {a}, {b}, {c}) |
| Hallazgos | — | 0 |

Las copias de la lectura dan el mismo resultado:
- al estilo gemini-2.5-flash-lite;
- sin títulos;
- sin ninguna fórmula.

## QA

- `tests/test_relaciones_t36.py`: verificador, pasos, LaTeX, voz y capítulo
  completo, con enunciados propios.
- Regresión: los caps. 2–20 y las lecturas reales de la clienta (caps. 5, 7, 10 y
  11) quedan idénticos a T35.
- Validador de la app: 0 rechazos. KaTeX: 0 errores en 59 fórmulas.
- Navegador, «Subir libro» con el libro real, cap. 21:
  - «Listo para importar»;
  - importado;
  - sin ⚠ ámbar y sin errores de JavaScript.
