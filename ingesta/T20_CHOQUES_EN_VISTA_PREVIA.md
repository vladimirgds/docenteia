# T20 · La vista previa detecta ejercicios repetidos en el banco

## Qué pasaba

El índice `ejercicios_maestro_unico (motor, nivel, enunciado) WHERE ambito =
'MAESTRO'` impide dos ejercicios del catálogo maestro con el mismo motor, nivel
y enunciado. La vista previa de «Importar paquete» no lo comprobaba: decía
**«Listo para importar»** y la importación fallaba después con
`colision_ejercicio_maestro` (la transacción se revierte entera; queda sólo el
intento FALLIDO en «Últimos intentos»).

Se vio al probar el ejemplo para Virrey: los ejercicios del ejemplo eran los
del capítulo de demostración ya importado. Con libros reales puede pasar
cuando dos capítulos traen el mismo ejercicio sencillo (`x + 5 = 12`, nivel
básico), o cuando un capítulo repite un ejercicio antiguo del banco que aún no
se limpió.

## Qué cambia

- `previsualizarPaqueteCurricular` (`lib/ingesta/importador.ts`): tras calcular
  el efecto, reconcilia los ejercicios con los de la propia unidad como hace
  la importación y busca en el catálogo maestro los que se **crearían**.
  Si alguno ya ocupa su clave, la vista previa sale **«Rechazado»** con
  `colision_ejercicio_maestro` y un error por ejercicio: ruta
  `$.ejercicios[n]`, nivel y tema que ya lo tiene. El mensaje no copia el
  enunciado del paquete.
- Sólo lectura: nueva operación `ejerciciosMaestroConClave` del almacén
  (`importacion-tipos.ts`; Prisma con una consulta SQL parametrizada en
  `almacen-prisma.ts`; simulación en `qa/ingesta-almacen-memoria.mjs`).
- No se consideran choque los ejercicios de la **misma unidad** (una
  corrección los reutiliza o actualiza) ni los ejercicios sin motor (el índice
  no los cubre).
- La importación no cambia: el índice sigue siendo la garantía.
- Pantalla: con «Rechazado» ya no se muestra el texto del efecto («se creará
  la versión 1…»), que contradecía el estado.

Sin migración ni cambio de esquema.

## Pruebas

- `npm run qa:ingesta-importador`: 298/0 (7 nuevas T20: otra unidad, semilla,
  misma unidad, catálogo vacío, sin escritura, sin copiar el enunciado).
- `INGESTA_PGLITE_DIR=… npm run qa:ingesta-bd-pglite`: 125/0 (6 nuevas T20
  con PostgreSQL real: choque detectado con el tema, corrección de la misma
  unidad sin choque, importación aún protegida por el índice).
- `qa:ingesta-admin` 184/0, `qa:ingesta-puente` 118/0,
  `qa:t18-importar-paquete-navegador` 20/0, `tsc --noEmit` sin errores.
- Comprobado en el navegador con el catálogo CNEB oficial: el ejemplo
  `ejemplo-capitulo-correcto-cneb.json` da 0 errores en «Revisión curricular»;
  con el capítulo de demostración en la base, la vista previa lo rechaza con 4
  choques y «Importar» deshabilitado; sin él, se importa (4 ejercicios).
