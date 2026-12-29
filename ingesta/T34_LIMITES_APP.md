# T34 · El paquete de «Subir libro» cabe en la app; la lectura no pierde bloques

Informe de Kim, 29-12-2026, capítulo 7 «Multiplicación algebraica».

## 1. «Rechazado» en la vista previa por `excede_limite_app`

Error de Kim: `$.procedimientos[3].pasos[0].locucion_avatar · excede_limite_app (too_big)`.

**Causa.** El contrato v2.2 deja hasta 2000 caracteres en una locución. La app
guarda cada paso con 400 como máximo (`pasoSchema.explica` en
`lib/docente/procedimientos.ts`). El servicio de ingesta no conocía ese tope, así
que daba el capítulo por válido y la app lo rechazaba entero.

La locución de un paso junta dos cosas:

- la explicación del libro, que es más larga en la lectura de Gemini;
- la lectura de la pizarra paréntesis a paréntesis («abre paréntesis 3 cierra paréntesis…»).

En un producto de polinomios esto pasaba de 400 caracteres. En las lecturas
grabadas el capítulo 7 llegaba a 312 y el capítulo 9 a 379; la lectura de Kim lo superó.

**Cambio.**

- `contrato/limites_app.py` (nuevo): el validador comprueba los mismos topes que
  aplican los esquemas zod de la app.
  - Métodos, procedimientos, pasos, «Ahora tú» y ejercicios.
  - Un campo que no cabe es un ERROR `excede_limite_app` en su ruta exacta.
  - Un test compara las cifras con los archivos TypeScript; si alguien cambia un
    `.max()` en la app, el test falla.
- `extraccion/capitulo.py`: el paso no lee la pizarra cuando no cabe.
  - Si la locución de un paso pasa de 400 caracteres, se conserva la explicación
    y se cierra con «Nos queda lo que ves en la pizarra.» (o «El resultado es el que ves
    en la pizarra.»), en lugar de leer la expresión entera.
  - Si la explicación sola ya no cabe, se recorta por oraciones completas.
- `ajustar_a_la_app`: antes de cada pasada de validación, todos los textos leídos
  (locuciones, explicaciones, pistas) y los títulos se acortan por oraciones
  hasta el tope de la app. Lo mismo se aplica a lo repuesto por T33.
- Las fórmulas nunca se recortan. Si una no cabe, el validador la marca, el ítem
  se retira y T33 lo repone.

## 2. Avisos de lectura en las págs. 21–22

| Aviso de Kim | Causa | Ahora |
|---|---|---|
| «más de 40 bloques: se ignoran los sobrantes» (pág. 21) | Gemini parte cada regla en varios bloques (subtítulo, regla, notas). En una página densa se perdía el final, justo los ejemplos de monomios y polinomios de los que salen los procedimientos. | Tope de 120 bloques. |
| «tipo de bloque no válido, se descarta» (pág. 22) | Gemini a veces escribe `ejercicio_resuelto`, `propiedad`, `subtítulo` o `nota` en lugar de los nombres del contrato. | Se reconocen esos sinónimos. Un tipo realmente desconocido se sigue descartando. |
| «campos con tipo o longitud no válidos» | Un paso escrito como texto suelto; los campos `formula`/`texto` en lugar de `katex`/`explicacion`; una respuesta numérica (`12` en vez de `"12"`); más de 10 pasos. | Se aceptan. Si un ejemplo trae más de 12 pasos (el tope de la app), se conserva sin pasos y los pasos los escribe el sistema. |

Los avisos se calculan al leer la página. Un JSON de «páginas leídas» que ya
perdió bloques no los recupera: hay que volver a leer esas páginas en «Subir
libro» (sólo cuentan las páginas nuevas, ver el límite diario).

## Comprobación

- `tests/test_limites_app_t34.py`: 15 pruebas.
- Lectura «estilo Gemini» del cap. 7: págs. 21–23 con 46 bloques, sinónimos,
  pasos como texto, explicaciones largas y respuestas numéricas.
  - Código anterior: 18 bloques descartados en la pág. 21 y todos los de la
    pág. 22; pasos de 621, 574 y 441 caracteres. Es el mismo rechazo de Kim.
  - Código nuevo: 0 descartes; ningún paso pasa de 400; validación sin errores
    salvo la revisión humana pendiente.
- Capítulos 2–20 con las lecturas grabadas: el resultado es idéntico al de T33.
