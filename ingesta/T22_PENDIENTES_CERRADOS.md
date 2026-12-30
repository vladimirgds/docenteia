# T22 · Pendientes cerrados: bloques B–E y licencia del colegio

Pedido del cliente (17-12-2026): «culmina los pendientes de este proyecto».
Se aplican los cuatro bloques de esquema que quedaban de
[`PROPUESTA_ESQUEMA_T16.md`](PROPUESTA_ESQUEMA_T16.md) (B, C, D y E; el A ya
estaba en staging) y se aplica la `fecha_expiracion` de la licencia, que T11
guardaba sin usar.

Cada bloque es una migración propia y un commit propio. Las cuatro migraciones
son las de la propuesta, sin cambios en su SQL. Sólo entran en staging cuando
el cliente fusiona la rama: `vercel-build` las aplica en ese momento.

En las preguntas abiertas de la propuesta se tomó la opción que proponía
(B-1, B-2, E-1 y E-2). Cambiar cualquiera de ellas más adelante es un cambio
pequeño.

| Bloque | Migración | Qué hace | Prueba |
|---|---|---|---|
| B | `20261218100000_usuarios_dni` | Inicio de sesión con DNI o correo | `qa:t22-dni` 33/33 |
| C | `20261218110000_instituciones_marca` | Colores de marca del colegio | `qa:t22-marca` 28/28 |
| D | `20261218120000_institucion_temas` | El director activa o desactiva unidades | `qa:t22-unidades` 23/23 |
| E | `20261218130000_copy_on_write` | Copy-on-Write por colegio y «Restaurar versión original» | `qa:t22-copia-escritura` 40/40 |
| Licencia | ninguna (la columna es de T11) | `fecha_expiracion` aplicada | `qa:t22-licencia` 32/32 |

## B · DNI

- **Columna `usuarios.dni`.** Opcional y única en toda la plataforma. Exactamente
  8 dígitos, exigido con un CHECK en la base.
- **Inicio de sesión.** El campo se llama «DNI o correo electrónico». Si lo
  escrito son 8 dígitos, se busca por DNI; si no, por correo. El bloqueo por
  intentos y el tiempo de respuesta constante no cambian.
- **Altas.**
  - El administrador y el gestor pueden poner el DNI al crear docentes,
    directores, gestores y alumnos.
  - En la importación por Excel o CSV, la columna se llama «DNI». Un DNI
    repetido en el archivo, usado por otra cuenta o mal escrito da error en esa
    fila; el resto del archivo se importa.
  - En `/admin/usuarios`, el DNI se puede cambiar o quitar («cambiar» /
    «añadir»). Queda en la auditoría como `DNI_MODIFICADO`.
- **Decisión B-1:** sólo DNI peruano. Admitir el carné de extranjería es
  cambiar el CHECK y `FORMATO_DNI` (`lib/usuarios/dni.ts`).
- **Decisión B-2:** el correo sigue siendo obligatorio.

## C · Colores de marca

- **Columnas** `color_primario`, `color_secundario` y `color_superficie_suave`.
  NULL significa los colores de la plataforma. La base exige `#RRGGBB` en
  mayúsculas.
- **Editor** (`components/colegio/editor-marca.tsx`):
  - «Sacar colores del logo» lee el logo en un lienzo del navegador, toma sus
    colores dominantes (sin el blanco del fondo ni lo transparente) y propone
    **2 paletas** con vista previa.
  - Si hace falta, oscurece cada color en OKLCH hasta cumplir **WCAG AA**
    (contraste de 4,5:1 o más con texto blanco).
  - Cada color se puede retocar a mano; el contraste se muestra al momento.
- **No se instaló ninguna biblioteca.** El extractor y el contraste son código
  propio sin dependencias (`lib/marca/paleta.ts`), en lugar de
  node-vibrant.
- **Quién puede guardar:** el director o el gestor de ese colegio y el
  administrador. El servidor vuelve a comprobar el contraste. Queda en la
  auditoría como `MARCA_MODIFICADA`.
- **Dónde se aplica.** La cabecera escribe `--brand-primary`,
  `--brand-secondary`, `--brand-tint` y el color primario de la interfaz, sólo
  para los usuarios de ese colegio y sólo en modo claro.
- **Dónde se edita:**
  - en el administrador, con el botón «Colores» de cada colegio;
  - en el gestor, en la pestaña «Colores»;
  - en el director, en «Configurar colegio» (`/director/colegio`).

## D · Unidades por colegio

- **Tabla `institucion_temas`.** Sin fila, el tema está activo. CASCADE con el
  colegio y con el tema; RLS y REVOKE, como en el bloque A.
- **Pantalla.** En `/director/colegio` hay un interruptor por tema y por
  subtema. La usan el director o el administrador con ese colegio elegido.
  Queda en la auditoría como `UNIDAD_ACTIVADA` o `UNIDAD_DESACTIVADA`.
- **Efecto en los alumnos.** Un tema desactivado, con sus subtemas, deja de
  ofrecerse a los alumnos de ese colegio, en la lección y en las
  explicaciones de la pizarra. No se borra nada: el progreso, las tareas ya
  asignadas y el historial se conservan.
- **Alumno en dos colegios.** No ve el tema si cualquiera de sus colegios lo
  desactivó.

## E · Copy-on-Write

- **Columna `origen_maestro_id`** en `nodos_conocimiento`, `ejercicios` y
  `procedimientos`.
- **Garantías de la base:**
  - un clon siempre tiene colegio;
  - una fila no puede ser clon de sí misma;
  - hay como mucho un clon vivo por original y colegio.
- **Índice único del catálogo de ejercicios.** Se cambió por el mismo índice
  sin los clones; entre filas que no son clones sigue protegiendo contra
  duplicados.
- **Ejercicios y ejemplos paso a paso.**
  - Cuando un docente edita uno del catálogo de la plataforma, su cambio se
    guarda como la versión de su colegio. Ese colegio ve esa versión; los
    demás colegios siguen viendo el original.
  - En «Ejercicios» aparece el botón «Adaptar para mi colegio» y la marca
    «Versión de tu colegio».
- **Guion de un tema** (título, descripción, objetivos y etiquetas).
  - El clon guarda sólo ese texto y se superpone al leer, así que los ids no
    cambian y los subtemas, ejercicios y progreso siguen colgando del original.
  - Cambiar algo que no es guion (motor, alcance…) da 409.
  - Guardar sin ningún cambio no crea versión.
- **«Restaurar versión original»** (`POST /api/docente/restaurar-original`).
  Archiva la versión del colegio, sin borrarla, y el colegio vuelve a ver el
  original al instante. Queda en la auditoría como
  `VERSION_ORIGINAL_RESTAURADA`.
- **Decisión E-1.** Si el catálogo corrige un original ya adaptado, la
  versión del colegio no se pisa. Se muestra «Hay una versión nueva del
  original».
- **Decisión E-2.** Sólo guion, ejemplos y ejercicios. Las reglas del tema y
  las fichas de método no se adaptan por colegio.
- **Cambio de comportamiento a propósito.** Antes, un docente que editaba un
  ejercicio o un tema del catálogo recibía 404. Ahora se crea la versión de su
  colegio. Tres comprobaciones de `pmv3-hito1` y `hito4-aislamiento-institucional`
  se reescribieron para comprobar la regla nueva: el original no cambia y el
  colegio ve su versión.
- **Importador.** La consulta de choques de la vista previa (T20) excluye los
  clones, igual que el índice.

## Licencia del colegio (`fecha_expiracion`)

La política la eligió el equipo, porque el cliente pidió cerrar el
pendiente. Se puede deshacer al momento: el administrador amplía la fecha.
El código está en `lib/instituciones/licencia.ts`.

| Situación | Qué pasa |
|---|---|
| Sin fecha | Sin vencimiento (como hasta ahora) |
| Faltan 30 días o menos (incluido el día del vencimiento) | Aviso amarillo en la cabecera para el director, el gestor y los docentes |
| Del día siguiente hasta 15 días después | Aviso rojo. **No se admiten alumnos ni matrículas nuevas** por ninguna de las 5 vías: alta, importación, matrícula, código de aula y administrador. Todos siguen entrando |
| Más de 15 días después | Los usuarios del colegio **no pueden iniciar sesión**. El formulario explica que la licencia venció. Un alumno que está en otro colegio vigente sí entra; el administrador siempre entra |

- El día se cuenta en hora de Perú.
- **Dónde se fija.** En el administrador, en el botón «Licencia» de cada
  colegio (`PUT /api/admin/instituciones/[id]/licencia`). Queda en la
  auditoría como `LICENCIA_MODIFICADA`.
- **Qué no se hace.** No se borra ni se suspende ninguna cuenta. Las
  sesiones ya abiertas no se cortan; caducan solas.

## Fuera de este cambio

- **Copy-on-Write de reglas y fichas de método.** Ver la decisión E-2.
- **Correo opcional.** Ver la decisión B-2.
- **Pantalla de procedimientos del docente.** Sigue oculta desde T17. Su
  Copy-on-Write funciona en la API y en la pizarra del alumno.
- **Dos comprobaciones de `qa/pmv3-ronda6.mjs` fallan ya antes de este
  cambio**, porque esperan la pantalla `/docente/procedimientos`, que T17
  oculta a pedido del cliente.
