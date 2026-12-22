# T18 — Bloque A, «Importar Paquete JSON» y limpieza de ejercicios antiguos

Pedido del cliente (14-12-2026):

1. Script de borrado, con respaldo previo, de los ejercicios antiguos del banco.
2. Migración del bloque A y activación del importador / botón «Importar
   Paquete JSON», para probar en staging la carga de los paquetes de los libros.

## 1. Bloque A: de borrador a migración

| Qué | Dónde |
|---|---|
| Migración | `prisma/migrations/20261215100000_paquetes_curriculares/migration.sql` |
| Esquema | `prisma/schema.prisma` (`PaqueteCurricular`, `PaqueteEjercicio`, `paqueteId`, `capacidadCneb`) |
| Borrador revisado (se conserva) | `ingesta/bd_t5/A_paquetes_curriculares.sql`, `A_schema_prisma.diff` |

- El SQL de la migración es **idéntico byte a byte** al borrador revisado; sólo
  cambia la cabecera de comentarios, que ahora documenta la reversión. Lo
  comprueban `qa/ingesta-tipos-prisma.mjs` y
  `ingesta/tests/test_borrador_bd_t5.py`.
- Es aditiva: dos tablas nuevas, tres enums y columnas NULL sin DEFAULT en
  `nodos_conocimiento`, `ejercicios` y `procedimientos`. No borra ni reescribe
  nada, y no toca `ejercicios_maestro_unico`.
- Las tablas nuevas llevan RLS sin políticas y REVOKE a `anon`/`authenticated`.
- **Se aplica sola al fusionar el PR** (`vercel-build` ejecuta
  `prisma migrate deploy`).

## 2. Importador activado

- `lib/ingesta/admin-servidor.ts`: el almacén es `crearAlmacenPrisma(prisma)`.
  El cliente generado encaja en `ClientePrismaImportacion` sin `as any`.
- `prisma/seed.ts`: la búsqueda del ejercicio selecciona también `paqueteId`.
  Así la semilla reconoce lo importado aunque le falte la marca `ingesta`.
- Pantalla nueva **`/admin/importar`**, «Importar Paquete JSON» en el menú del
  administrador. Sólo la ve el SUPERADMIN.
  1. **Previsualizar**: valida el archivo completo (T1–T3 y el importador) y
     muestra la unidad, la identidad, los conteos, el efecto (unidad nueva,
     versión nueva…), los errores y las advertencias. No escribe nada.
  2. **Importar Paquete JSON**: sólo se habilita si la vista previa dijo
     «importable». Envía los mismos bytes con el sha256 como confirmación; si
     el archivo cambió, el servidor responde 409.
  3. Todo entra en **BORRADOR**, en el catálogo maestro y sin colegio. Se revisa
     y se publica desde Ejercicios y Temas.
  - La pantalla lista los últimos 15 intentos (sólo metadatos).
  - La pantalla no lee la bandera. Si la función está apagada, la vista previa
    responde 503 `ingesta_desactivada` y se muestra ese mensaje.

### Cómo activarlo en staging (lo hace el cliente)

En **Vercel → Preview** (nunca `NEXT_PUBLIC_*`, nunca en un archivo):

| Variable | Valor |
|---|---|
| `INGESTA_CURRICULAR_HABILITADA` | `true` |
| `INGESTA_VALIDADOR_URL` | URL del servicio de Render (T14), sin `/validar` |
| `INGESTA_VALIDADOR_TOKEN` | la misma clave que en Render |

Las dos últimas ya existen si «Validar» de Revisión curricular funciona en
Preview. Después hay que volver a desplegar. El catálogo CNEB vive en el
servicio de Render (Secret File), no en Vercel. Para apagarlo, se quita la
variable y se vuelve a desplegar.

## 3. Limpieza de los ejercicios antiguos

`scripts/limpiar-ejercicios-antiguos.ts` (`npm run db:limpiar-ejercicios -- …`).

- **Antiguo** = todo ejercicio que no vino de un paquete: sin `paqueteId`, sin
  la marca `ingesta` y fuera de `paquete_curricular_ejercicios`. Lo importado
  nunca se toca.
- Tiene tres modos:
  - **Simular** (por defecto): cuenta qué se borraría y qué filas relacionadas
    hay. No escribe nada.
  - **`--ejecutar --base <nombre>`**: respaldo y borrado.
  - **`--restaurar <archivo> --base <nombre>`**: deshace el borrado.
- `--alcance todos|maestro|docentes`.
- `--base` debe coincidir con el nombre de la base de la URL (`DIRECT_URL`, o
  `DATABASE_URL` si falta).
- Todo ocurre en una sola transacción REPEATABLE READ:
  1. elige los ids;
  2. escribe el respaldo en disco, lo relee y lo comprueba;
  3. sólo entonces borra.
  - Sin respaldo no hay borrado.
  - Si alguna tabla lo impide (RESTRICT o NO ACTION con filas), no borra nada.
- Las claves foráneas hacia `ejercicios` se leen de la base:
  - las tablas en cascada (`ejercicio_versiones`) van completas al respaldo;
  - los vínculos que quedan en NULL (progreso, tutorías, diagnóstico) también,
    para restaurarlos.
- Las tareas ya asignadas siguen funcionando: se resuelven y se corrigen con la
  copia congelada al asignar (`tarea_ejercicios`).
- Queda un registro en la auditoría (`EJERCICIOS_ANTIGUOS_ELIMINADOS`) con
  conteos, nombre y sha256 del respaldo. Nunca guarda el contenido.
- La semilla de cada despliegue **no** recrea el banco en una base en uso.
- El respaldo (`respaldos/`, ignorado por git) contiene enunciados y respuestas:
  es un dato privado.
- Efectos visibles tras borrar:
  - el diagnóstico inicial usa sólo su catálogo de preguntas hasta que se
    publique contenido importado;
  - el docente sólo puede armar tareas con lo publicado.

Orden recomendado en staging:

1. fusionar el PR;
2. simular;
3. ejecutar con `--base`;
4. importar los capítulos;
5. revisar y publicar.

## 4. Limitación encontrada: LaTeX en los ejercicios

> **Resuelta en T19** ([`T19_LATEX_MOTOR.md`](T19_LATEX_MOTOR.md)): el motor
> lee ahora `\frac`, potencias y raíces, y el capítulo de demostración se
> importa completo. Lo que sigue describe el problema original.

El importador comprueba cada ejercicio con el validador de la app
(`lib/docente/validador.ts`). Ese validador lee **notación plana**:

- `{x}` cuenta como hueco de plantilla, así que `\frac{x}{3} = 5`, `x^{2}` o
  `\sqrt{x}` en un ejercicio que no es plantilla → `ejercicio_no_valido_app`;
- con motor, si el motor no reproduce la respuesta → `motor_no_reproduce`. El
  motor no entiende `\frac`.

Los capítulos con ejercicios en notación simple (`2x - 3 = 11`, `x/3 = 5`) se
importan bien. Uno con fracciones, potencias o raíces en LaTeX se **rechaza
entero**: la política es `revertir` y nada queda a medias.

Siguiente paso propuesto:

- traducir el LaTeX a la notación del motor antes de verificar. Ya existe
  `latexAPlano()` en `lib/diagnostico/banco.ts`, que el diagnóstico usa para
  lo mismo;
- guardar el enunciado en LaTeX para mostrarlo;
- añadir pruebas con fracciones, potencias y raíces.

Toca la corrección: necesita su propia tarea y sus pruebas.

## 5. Pruebas

| Prueba | Resultado |
|---|---|
| `qa:t18-limpiar-ejercicios` (PGlite, semilla real, script real) | 31/31 |
| `qa:t18-importar-paquete-navegador` (Chrome, servidor local, base desechable) | 19/19 |
| `qa:ingesta-tipos-prisma` (reescrita para el esquema adoptado) | 7/7 |
| `qa:ingesta-bd-pglite` (anteriores + bloque A encima, deriva, semilla) | 119/119 |
| `qa:ingesta-admin` (+3 de la pantalla) | 184/184 |
| `qa:ingesta-importador` | 291/291 |
| `pytest ingesta/tests` (test del borrador → «adoptado una vez y sin cambios») | 732 + 4 omitidas |

Con PostgreSQL real local (base desechable):

- `prisma migrate deploy` aplica la migración;
- el script borra 419 ejercicios con respaldo;
- `--restaurar` los devuelve con el mismo md5 de la tabla completa.
