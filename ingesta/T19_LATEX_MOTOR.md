# T19 · El motor lee los enunciados en LaTeX

**Problema (T18 §4):** el importador rechazaba un capítulo **entero** si algún
ejercicio venía en LaTeX, como `\frac{x}{3} = 5`, `x^{2}` o `\sqrt{16}`.

- El validador de la app tomaba las llaves `{x}` por huecos de plantilla
  (`ejercicio_no_valido_app`).
- El motor de corrección sólo lee notación plana y no entendía `\frac`
  (`motor_no_reproduce`).

Los libros escriben así casi todas las fracciones, potencias y raíces, de modo
que la mayoría de los capítulos reales no habrían entrado.

## 1. Solución

Una sola traducción, `latexAMotor()` en `lib/matematicas/latex-motor.ts`, que
usan los tres sitios donde el motor lee un enunciado:

| Dónde | Para qué |
|---|---|
| `lib/docente/validador.ts` | verificar al importar y al guardar en el editor |
| `lib/leccion/correccion.ts` (`resolverEjercicio`) | calificar al alumno en `/api/practica/corregir` |
| `lib/docente/ejercicios.ts` (`pasosDeterministas`) | los pasos de resolución |

Así lo que se **verifica** al importar y lo que se **califica** al alumno salen
del mismo texto. El enunciado se **guarda en LaTeX** y se muestra compuesto
con KaTeX (§1.1).

| LaTeX | Lo que lee el motor |
|---|---|
| `\frac{x}{3} = 5` | `x/3 = 5` |
| `\frac{x+1}{2} = 4` | `(x + 1)/2 = 4` |
| `2^{3} + 1` | `2³ + 1` |
| `\sqrt{16} + 1`, `\sqrt[3]{27}` | `sqrt(16) + 1`, `27^(1/3)` |
| `3 \cdot 4`, `\left( … \right)` | `3·4`, `( … )` |
| `\frac{d}{dx} x^{3}` | `Deriva: x³` (notación de Leibniz, no es una fracción) |

**Reglas de seguridad:**

- Un texto **sin LaTeX pasa intacto**. Todos los enunciados del banco
  sembrado se comprueban uno a uno en la prueba: ninguno cambia, así que lo
  que ya se calificaba se califica igual.
- La llave suelta `{a}` es un hueco de plantilla en esta app y **no** se
  traduce: el validador la sigue detectando.
- Un comando desconocido (`\int`, `\sum`…) se deja escrito. El motor no lo
  lee y el ejercicio queda sin verificar; nunca se inventa una lectura.

**Ecuaciones con numerador compuesto.** El solver lineal heredado no resolvía
`(x + 1)/2 = 4` ni `(2x - 1)/3 = x - 3`, ni siquiera en notación plana. Se
añade detrás un solver lineal general (`linealGeneral` en `correccion.ts`):
sólo actúa cuando el heredado no sabe, comprueba que la ecuación es de verdad
lineal y da la solución como fracción exacta, verificada por sustitución.

### 1.1 Presentación: el alumno ve la fórmula, no las barras

Al grabar el flujo completo se vio que el enunciado importado se mostraba
**tal cual**, `\frac{x}{3} = 5` con barras. `TextoMatematico`
(`components/math.tsx`) sólo componía el LaTeX entre `$…$`, y el contrato v2.2
define `enunciado_katex` como fórmula **sin** delimitadores.

- `separarLatexSinDelimitar()` (`lib/matematicas/latex-motor.ts`): si el
  texto tiene marcas inequívocas de LaTeX y ningún `$`, se compone como una
  fórmula. Las palabras del principio ("Resuelve:") quedan como prosa.
- Sin LaTeX, o con `$…$`, devuelve null y manda el camino de siempre:
  ningún enunciado del banco sembrado cambia de presentación (lo comprueba
  la prueba).
- Lo usan todas las pantallas con `TextoMatematico`: la tarea del alumno, su
  resultado, el aula y la tarea del docente.
- La tabla «Banco de ejercicios» (Administración → Ejercicios) muestra ahora el
  enunciado compuesto, como lo verá el alumno. Las plantillas se dejan tal
  cual (`{a}x = {b}`), porque compuestas `{a}` se vería `(a)`.

**Otros dos arreglos de interfaz** vistos en la misma grabación:

- «Importar Paquete JSON»: la tabla «Últimos intentos» se actualiza al
  terminar la importación. Antes seguía diciendo «todavía no se ha importado
  ningún paquete» hasta recargar.
- Ejercicios: «Generar borradores» decía «Generando…» mientras se publicaba
  cualquier ejercicio, porque compartía el indicador de ocupado. Parecía que se
  estaba llamando a la IA; no se llamaba. Ahora sólo lo dice durante una
  generación.

## 2. Límites que quedan

- **Plantillas con LaTeX.** Una plantilla cuyo enunciado mezcla huecos y
  argumentos de LaTeX, como `\frac{x}{{a}}`, aún puede marcar `{x}` como
  hueco no declarado. Las plantillas del contrato de demostración están en
  notación plana; si un capítulo real las trae así, se ajusta.
- **Temas sin motor.** Lo que el motor no cubre (geometría, estadística…)
  se importa sin verificación automática, como antes; la respuesta la verifica
  SymPy en el validador de ingesta.

## 3. Pruebas

| Prueba | Resultado |
|---|---|
| `npm run qa:t19-latex-motor` (nueva: traducción, calificación, banco sin cambios, validador, capítulo de demostración, presentación) | 47/47 |
| `qa:t18-importar-paquete-navegador` (ahora con el capítulo completo, 4 ejercicios, incluido `\frac{x}{3} = 5`) | 20/20 |
| typecheck | sin errores |
| `diagnostico`, `hito1`, `hito2`, `rigor`, `matematicas`, `diagnostico-nivel`, `qa`, `leccion`, `mandos`, `preflight` | sin fallos |
| `ingesta-importador` 291, `ingesta-admin` 184, `ingesta-puente` 118, `ingesta-bd-pglite` 119, `ingesta-t6-preparacion` 44, `ingesta-tipos-prisma` 7, `revision-curricular` 163, `s1-autorizacion` 145, `t16-graficos-svg` | sin fallos |

Fuera de alcance en esta máquina:

- `verificar` necesita Gemini real.
- `hito3-banco-ejercicios` necesita el banco sembrado, que la prueba de
  limpieza T18 borró de la base desechable local.
- `observaciones` marca OBS-05 en el botón «Responder» de la pizarra. Es
  interfaz que T19 no toca; no se volvió a ejecutar sin el cambio para
  confirmarlo.
