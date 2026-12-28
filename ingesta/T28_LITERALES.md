# T28 — Ecuaciones literales («Ecuación de primer grado II»)

Fase «Álgebra en Subir libro» (capítulos 6–21). Antes, «Resuelve en x:
3x + m + 1 = 2x + 2m» se descartaba: «no es una ecuación de una incógnita».

## Regla

* La incógnita es **x**. Las demás letras (a, b, m, n, p…) son **parámetros**.
  **y** y **z** siguen siendo incógnitas: «x + y = 3» se rechaza igual que
  antes (dos incógnitas), para no resolver a medias un sistema mal leído.
* Se admite si, desarrollada, la ecuación es de **primer grado en x** con
  coeficiente no nulo. La respuesta es una expresión en los parámetros:
  `m - 1`, `\frac{2 r - q}{5}`, `- \frac{q r}{q + r}`; también se acepta
  `x = m - 1`.
* Una cuadrática literal («x² + ax + bx + ab = x + a») se descarta con su
  motivo.

## Dónde

* `verificador/normalizar.py`: `resolver_literal`; la respuesta «x = …» con
  parámetros. `verificador/verificar.py`: un enunciado con x y parámetros se
  resuelve como literal. Las plantillas se verifican por fuerza bruta igual
  que las demás (los parámetros quedan como letras).
* `extraccion/algebra.py`: `Item.literal`; la respuesta en una sola fracción
  (como el libro); las variantes conservan el carácter literal; la voz lee
  las fracciones con letras tal como están escritas y, en los métodos, avisa
  «siempre que m − 2 no sea cero» cuando el coeficiente de x lleva letras.
* La app guarda la respuesta simbólica (su evaluador admite letras): «6 − 3m».

## Pruebas

`tests/test_literales_t28.py` (ejemplos genéricos). QA con las páginas reales
del cap. 14 por «Subir libro»: 1 método, 4 procedimientos, 9 ejercicios en
tres niveles, 6 plantillas; vista previa «Listo para importar», importado.
