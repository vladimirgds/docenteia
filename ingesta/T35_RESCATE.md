# T35 · Lecturas de gemini-2.5-flash-lite: la matemática que llega en el texto

Informe de Kim, 30-12-2026. Adjuntó las páginas leídas de los capítulos 10 y 11.

| Capítulo | Lo que veía Kim |
|---|---|
| Cap. 10 «Productos notables III» | 0 métodos, 0 ejercicios, 2 procedimientos |
| Cap. 11 «Factorización I» | 0 métodos |

## Causa

Kim lee con `gemini-2.5-flash-lite`. Sus lecturas difieren de las grabadas en
cuatro puntos:

1. Deja el campo `katex` vacío y escribe la fórmula dentro del texto, con
   símbolos Unicode: «Si x + y = 4 y xy = 3, calcula x² + y².»
2. En un ejemplo resuelto deja `katex` vacío y pone la expresión de partida como
   primer paso.
3. A veces pone una frase en el campo de la fórmula de un paso
   («"2" es divisor común de los coeficientes»).
4. Marca como «ejercicio» un ejemplo que trae su resolución; sus pasos se
   ignoraban.

Sin `katex` el armado no reconocía reglas, ejemplos ni ejercicios.

## Cambio

- **`extraccion/rescate.py` (nuevo).** Al cargar los bloques se reordena lo que
  el modelo ya leyó; no se inventa matemática y todo pasa después por SymPy y KaTeX.
  - Unicode → KaTeX: `x²` → `x^{2}`, `·` → `\cdot`, `−` → `-`.
  - Fórmulas del texto, separadas por las palabras del enunciado. La «y» que une
    dos ecuaciones se distingue de la variable «y». También se separan dos
    ecuaciones a las que el modelo les quitó la coma.
  - Las comas dentro de paréntesis (`P(x, y)`) y las de KaTeX (`\,`) no separan.
  - Condiciones como «(x > y > 0)».
  - Dos ecuaciones de primer grado en x e y → `\begin{cases}`, como en las
    lecturas grabadas.
  - El trozo de una resolución («Reemplazando: …») no se toma como enunciado.
  - Ejemplo sin fórmula: la expresión de partida se toma del primer paso.
  - Una frase en el campo de la fórmula de un paso pasa a su explicación.
  - En reglas y definiciones, la fórmula se quita del texto leído en voz alta.
- **`extraccion/pagina.py`.** Un «ejercicio» con pasos se lee como ejemplo resuelto.
- **`extraccion/capitulo.py`.**
  - Un título que empieza como definición («Se denomina así») no se acepta; se
    usa el nombre de la operación.
  - Una regla de intervalo que sólo trae fórmula ya no rompe el armado.

## Comprobación

Las páginas leídas de Kim (caps. 5, 7, 10 y 11), sin tocarlas:

| Capítulo | Antes | Ahora | Importable tras revisar |
|---|---|---|---|
| Cap. 5 | 2 métodos, 3 procedimientos, 11 ejercicios | igual | sí |
| Cap. 7 | 3 métodos, 4 procedimientos, 9 ejercicios | 3 métodos, 4 procedimientos, 12 ejercicios | sí |
| Cap. 10 | 0 métodos, 2 procedimientos, 0 ejercicios | 2 métodos, 3 procedimientos, 12 ejercicios | sí |
| Cap. 11 | 0 métodos, 5 procedimientos, 12 ejercicios | 1 método, 5 procedimientos, 12 ejercicios | sí |

Las lecturas grabadas de los capítulos 2–20 se pasaron al estilo flash-lite
(fórmulas en el texto con Unicode, expresión de partida como primer paso,
ejemplos marcados como ejercicio):

- Código anterior: 4 de 19 capítulos importables.
- Código nuevo: 19 de 19, sin errores.
  - Validador de la app sin rechazos; KaTeX sin errores.
  - Sólo quedan avisos ámbar: menos de 3 plantillas, y una explicación de método
    más corta que las 2–3 oraciones recomendadas.

`tests/test_rescate_t35.py`: 18 pruebas, con enunciados propios.
