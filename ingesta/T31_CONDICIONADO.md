# T31 · Valores condicionados en «Subir libro» (cap. «Productos notables III»)

## Qué cambia

Antes, «Si a + b = 5 y ab = 6, calcula a² + b²» no se podía verificar: eran dos
condiciones y una expresión, y el verificador sólo admitía una igualdad. El
capítulo salía con 0 métodos, 0 procedimientos y 0 ejercicios (19 descartes).

Ahora el enunciado junta las condiciones y lo pedido, separados por «;»:

| Enunciado | Respuesta |
|---|---|
| `a+b=5;\ a b=6;\ a^{2}+b^{2}` | `13` |
| `a-b=3;\ a b=10;\ M=a^{2}+b^{2}` | `29` (o `M = 29`) |
| `a^{2}+b^{2}=29;\ a b=10;\ D=a-b;\ a>b>0` | `3` |
| `a-b=n;\ a b=n^{2};\ Q=a^{2}+b^{2}` | `3n^{2}` |

## Verificador (`verificador/condicionado.py`)

- 3 o 4 piezas: dos condiciones con «=», lo pedido (con nombre opcional, «M =») y,
  si hace falta, la condición del signo («a > b > 0»). Se aceptan «;», «,», `\quad`
  y el signo entre paréntesis al final.
- Las incógnitas son las dos letras de lo pedido; como mucho un parámetro.
  SymPy resuelve las condiciones; la condición del signo filtra soluciones reales.
- Lo pedido debe tener **un único valor** en todas las soluciones. Si sale ±
  («a² + b² = 29, ab = 10 → a − b = ±3»), se rechaza con un motivo claro.
- **Cadenas**: cada paso debe ser cierto en todas las soluciones admitidas; el
  nombre (M) se sustituye por lo pedido. En el contrato, los pasos se enlazan con
  el enunciado, como en T30.

## Ingesta (`extraccion/condicionado.py` + `algebra.py`)

- `armar` normaliza la notación del modelo: `\left( \right)`, llaves `\{ \}`,
  corchetes, `\leq`, comas y `\quad`.
- Si el libro omite el signo y el valor sale ±, se añade «a > b > 0».
- Los datos se clasifican en suma, diferencia, producto y suma de cuadrados. El
  título y los pasos dependen del producto notable que los relaciona: binomio al
  cuadrado, cuadrado de una diferencia o identidades de Legendre.
- **Pasos**: los del libro, si TODOS se comprueban. Si no, los escribe el sistema:
  identidad → «Reemplazamos los datos» → «Despejamos», y la raíz al final si se
  pide una suma o una diferencia.
- La voz lee «a por be», «4 por 6»; las pistas van en palabras.
- **Variantes**:
  - con los mismos datos y lo mismo pedido;
  - soluciones reales y respuesta racional;
  - entera si la del libro lo es.
- Con parámetro se practica un caso numérico (n = 2, 3…). Se multiplica bien:
  «12n» con n = 2 da 24.
- **Plantillas**:
  - Si las incógnitas son a, b pasan a x, y, para que los huecos se llamen {a}, {b}, {c}.
  - En «x + y = {a}; xy = {b}» la suma sube hasta que todas las combinaciones tengan
    solución real (a² ≥ 4b).
  - Una plantilla en la que una letra quedaría como «{b}» (`\frac{{n}}{b}`) se
    descarta: la app la leería como un hueco sin declarar.

## Resultado con las páginas reales (págs. 28–29 del PDF)

| | Antes | Ahora |
|---|---|---|
| Métodos | 0 | 2 |
| Procedimientos («Ahora tú») | 0 | 4 (4) |
| Ejercicios (B/I/A) | 0 | 12 (4/4/4) |
| Plantillas | 0 | 7 (una con {a}, {b}, {c}) |
| Hallazgos | — | 0 |

Ningún ejercicio copia un enunciado del libro: sólo se usan como molde.

- La copia «estilo Gemini» da el mismo resultado.
- El cap. 8 también mejora, porque tiene ítems de este tipo: 9 → 11 ejercicios,
  6 plantillas, 9 → 2 descartes.
- Los demás capítulos (2–7, 9, 11–18, 20) quedan igual.

## QA

- `pytest`: 1106 passed, 4 skipped. `tests/test_condicionado_t31.py` tiene 28 pruebas.
- Validador de la app: 0 rechazos en todos los capítulos.
- KaTeX: 0 errores (48 fórmulas en el cap. 10).
- Navegador, caps. 10 y 8, con el servicio de ingesta y el libro real:
  - «Listo para importar»;
  - importado;
  - sin errores de JavaScript.
