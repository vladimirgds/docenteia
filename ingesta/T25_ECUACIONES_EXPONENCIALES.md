# T25 — Capítulos de ecuaciones exponenciales en «Subir libro»

**Fecha:** 2026-12-21 · **Rama:** `feat/ingesta-curriculo-b2b`
**Origen:** prueba del cliente en staging: cap. 4 «Ecuaciones exponenciales»
(págs. 13–15) → 0 métodos, 0 procedimientos, 0 ejercicios (A2 fallaba).

## Causa

El armador sólo entendía expresiones que dan un número. Todo el capítulo son
ecuaciones con la incógnita en el exponente (`4^{x-3} = 2^{x+1}`).

## Cambios

| Dónde | Cambio |
|---|---|
| `extraccion/ecuaciones.py` (nuevo) | Lee ecuaciones con potencias de enteros y exponentes lineales en x (productos, potencia de potencia, `ˣ`). Resuelve EXACTO por factorización en primos; si no hay solución (p. ej. `3^x = 343`), lo informa como posible errata. Escribe los pasos del método del libro: misma base → potencia de potencia → suma de exponentes → igualar exponentes → `x = v`. Nivel, puntaje, pistas, plantillas (hasta `{a}`, `{b}`, `{c}`: base común y números de los exponentes; todas las combinaciones dan x entera) y variantes para «Ahora tú». |
| `extraccion/capitulo.py` | Ejercicios, procedimientos (pasos generados; los del libro mezclan texto y flechas), métodos (cadenas `… \implies x = v` del libro) y plantillas para ecuaciones. Una condición tras una regla («siendo: a ∈ R⁺ − {1}») ya no se toma por regla nueva. Un título no puede ser una condición («Si se tiene…»). Si ninguna plantilla del banco admite `{a}`, `{b}`, `{c}`, se toma de un ejemplo del libro. Los ejercicios resueltos del libro van antes que los ejemplos sueltos. |

El verificador (SymPy) ya resolvía relaciones y cadenas con `\implies`: cada paso
generado se valida como siempre. En plantillas, `^{x}` se escribe `^x` (si no, se
leería como un hueco `{x}` sin declarar).

## QA

- `tests/test_ecuaciones_t25.py`: 40 pruebas con ecuaciones **inventadas**.
- `pytest` completo, T23 en el navegador (43/43).
- **Con el libro real (sólo local, no se sube):** págs. 13–15 transcritas a mano
  con el formato de Gemini y pasadas por la pantalla con el PDF real: 1 método,
  5 procedimientos, 12 ejercicios (4/5/3), 3 plantillas (una con `{a}`, `{b}`,
  `{c}`), validación sin errores ni advertencias, todo en verde, importado.
  Los caps. 1 y 2 reales siguen igual.

## Para el cliente

- El ejercicio 1 de «Seguimos practicando», `3^x = 343`, no tiene solución entera
  (343 = 7³; alternativas 5–9): probable errata (¿`3^x = 243`?). Sale en «Lo que no
  entró» con ese motivo.
- El problema de la bacteria (verbal) se deja para escribirlo a mano, como los demás
  problemas verbales.
