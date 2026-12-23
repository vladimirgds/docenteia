# T26 — Banco de ejercicios anti-plagio

Decisión del cliente (2026-12-21, opción A):

> No copiar ejercicios literales: los ejercicios del PDF sólo deben servir como
> referencia para extraer plantillas parametrizadas […]. Marcar las variantes
> generadas como plantillas (`es_plantilla`), validarlas con SymPy/KaTeX y
> dejarlas con `revision_humana` pendiente.

> El procedimiento sí se puede copiar, pues son estándares de la matemática.

## Qué cambia

| Parte del paquete | Antes | Ahora |
|---|---|---|
| Banco de ejercicios | 9 ejercicios del libro + 3 plantillas | Hasta **12 ítems generados**; el ejercicio del libro es sólo el **molde** |
| Plantillas | valores alrededor del original (incluido) | valores alrededor del original **sin el original**: ninguna combinación reproduce el enunciado del libro |
| Ítem que no admite huecos | se copiaba | **variante concreta** con otros números (respuesta exacta, fracción si hace falta) |
| Molde sin variante posible | — | se descarta con el motivo «el enunciado del libro no se copia (sólo sirve de molde)» |
| «Ahora tú» de reserva | un ejercicio del banco (literal) | una **variante** de un ejercicio del libro |
| Métodos y procedimientos | del libro | **sin cambios** (el cliente autoriza copiarlos) |
| Gráfico del ejercicio del libro | se copiaba | no se copia (los números cambian); se avisa al revisor |

Cada ítem generado lleva `revision_humana.pendiente = true` con el origen
(«Generado a partir de un ejercicio del libro (pág. N), que sólo sirvió de
molde…») para auditar rangos y claves antes de publicar.

## Reglas de generación

* Plantilla: hasta 3 huecos; los valores de cada hueco excluyen el del libro
  (`A.plantilla(..., sin_original=True)`, `EC.plantilla(..., sin_original=True)`).
  Se comprueban todas las combinaciones (divisiones exactas, solución entera).
* Variante concreta (`A.variar(..., enteros=False)`): desplaza los enteros; las
  fracciones unitarias siguen siéndolo («(1/6)^{-2}» → «(1/7)^{-2}») y se
  rechazan fracciones sin simplificar («2/14»). Nunca coincide con otro
  ejercicio del libro.
* Niveles: los del molde (relativos al capítulo si falta un nivel, T24).
* Al menos una plantilla con `{a}`, `{b}`, `{c}`; si ninguna la tiene, se
  busca entre los ejemplos resueltos del libro.

## Pruebas

`tests/test_antiplagio_t26.py`: en los capítulos de T23, T24 y T25 ningún ítem
ni «Ahora tú» es del libro, ninguna instancia de plantilla lo reproduce, todos
quedan pendientes de revisión con su origen y el paquete sigue válido con los
tres niveles.
