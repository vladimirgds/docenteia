# T16 · Propuesta de cambios de esquema para aprobación

> **Actualización 17-12-2026 (T22):** el cliente pidió cerrar los pendientes.
> B, C, D y E están ya en `prisma/migrations` (`20261218100000` a
> `20261218130000`), con el SQL de esta propuesta sin cambios, y se aplicarán
> cuando se fusione la rama. Se tomaron las decisiones propuestas (B-1, B-2,
> E-1, E-2). Detalle y pruebas: [`T22_PENDIENTES_CERRADOS.md`](T22_PENDIENTES_CERRADOS.md).

**Estado original:** propuesta. **Nada de esto estaba aplicado** en staging ni en
producción, y **ningún archivo estaba en `prisma/migrations`**: `vercel-build`
ejecuta `prisma migrate deploy`, así que cualquier carpeta de ahí se aplicaría
sola en el siguiente despliegue. Cada bloque entra en el repositorio sólo
cuando se apruebe, como una migración propia.

Referencia: `docs/IngestaCurricularJSON.pdf`, secciones C («Arquitectura
Multi-Institucional») y D («Matrícula, Auto-Branding y Control de Acceso»).

## 0. Resumen

| Bloque | Qué habilita (IC) | Cambio en la base de datos | SQL | Riesgo |
|---|---|---|---|---|
| **A** | Importador de capítulos al Catálogo Maestro | 2 tablas nuevas + 2–3 columnas NULL en `nodos_conocimiento`, `ejercicios`, `procedimientos` | [`bd_t5/A_paquetes_curriculares.sql`](bd_t5/A_paquetes_curriculares.sql) | Bajo: aditivo |
| **B** | Login con **DNI** o correo | 1 columna NULL en `usuarios` | [`bd_t16/B_dni.sql`](bd_t16/B_dni.sql) | Bajo: aditivo |
| **C** | Colores de marca del colegio | 3 columnas NULL en `instituciones` | [`bd_t16/C_marca_colegio.sql`](bd_t16/C_marca_colegio.sql) | Bajo: aditivo |
| **D** | El Director activa/desactiva unidades | 1 tabla nueva | [`bd_t16/D_activacion_unidades.sql`](bd_t16/D_activacion_unidades.sql) | Bajo: aditivo |
| **E** | Copy-on-Write + «Restaurar versión original» | 1 columna NULL en 3 tablas, y se cambia 1 índice único por otro más estrecho | [`bd_t16/E_copy_on_write.sql`](bd_t16/E_copy_on_write.sql) | Medio: toca la unicidad del catálogo |

**Garantías comunes:**

- No se borra, renombra ni reescribe ninguna fila ni columna existente.
- Toda columna nueva es `NULL` y sin `DEFAULT`. Un colegio, usuario o
  ejercicio que ya existe queda exactamente igual.
- Cada archivo SQL trae al final sus pasos de reversión.

**Probado en una base de datos local desechable** (PostgreSQL con todas las
migraciones actuales, nunca staging ni producción):

- A–E se aplican sin errores, en ese orden.
- 22 comprobaciones de comportamiento pasan; la §6 las detalla.
- Aplicar B–E y luego su reversión deja el esquema **idéntico** al original
  (`prisma migrate diff` devuelve una migración vacía).

**Qué se pide:** aprobar cada bloque por separado (sí / no / con cambios) y
responder las decisiones marcadas con **¿?**. Se pueden aprobar unos bloques y
dejar otros para más adelante.

---

## A. Importador de capítulos (Catálogo Maestro)

Ya presentado en T5/T6. El diseño completo y su justificación están en
[`ESQUEMA_BD_T5.md`](ESQUEMA_BD_T5.md) §4.1 y [`T6_IMPORTADOR.md`](T6_IMPORTADOR.md)
§5. Aquí sólo se resume.

**Tabla nueva `paquetes_curriculares`:** un registro por cada archivo JSON
que se intenta importar.

| Columna | Tipo | Para qué |
|---|---|---|
| `id` | TEXT PK | cuid, como el resto del repositorio |
| `sha256` | TEXT NOT NULL | Huella del archivo: el mismo archivo no se importa dos veces |
| `estado` | enum `IMPORTADO` / `RECHAZADO` / `FALLIDO` | Resultado de la importación |
| `codigoPaquete`, `capituloId`, `competenciaId`, `version`, `vigente`, `reemplazadoEn` | | Identidad del capítulo y sus versiones. **Sólo una versión vigente** por capítulo y competencia |
| `tema`, `motorId`, `motor`, `versionContrato`, `marcoCurricular`, `etapa`, `grado`, `ciclo`, `rama`, `competencia`, `capacidades[]`, `desempeno` | | Metadatos CNEB del capítulo |
| `resumen`, `informe` | JSONB | Lo que mostró el validador |
| `importadoPorId` | FK `usuarios`, SET NULL | Quién lo importó |
| `creadoEn` | timestamp | |

**Tabla nueva `paquete_curricular_ejercicios`:** qué ejercicios forman cada
versión. Así un ejercicio que no cambió entre versiones se **reutiliza** en
lugar de duplicarse.

**Columnas nuevas en tablas existentes** (todas NULL):

- `paqueteId` en `nodos_conocimiento`, `ejercicios` y `procedimientos`. Es una
  FK RESTRICT: no se puede borrar un paquete del que cuelga contenido.
- `capacidadCneb` en `ejercicios` y `procedimientos`.

**Restricciones (CHECK):**

- formato del sha256;
- un paquete IMPORTADO tiene todos sus metadatos;
- grado entre 1 y 10;
- versión ≥ 1.

**Seguridad:** RLS activado y `REVOKE` a los roles `anon` y `authenticated` de
Supabase. Las tablas no son accesibles desde la API pública de Supabase; la
aplicación entra como propietaria.

**«`es_catalogo_maestro = true` e `institucion_id = null`»** (IC §C) ya existe
con otros nombres: `ambito = 'MAESTRO'` y `institucionId IS NULL`. **No se crea
una columna nueva**, porque duplicaría ese dato y podría contradecirlo.

---

## B. DNI como identificador de acceso

IC §D: «permitir únicamente ingreso con **DNI / Correo** y Contraseña».

```sql
ALTER TABLE "usuarios" ADD COLUMN "dni" TEXT;
ALTER TABLE "usuarios" ADD CONSTRAINT "usuarios_dni_formato"
  CHECK ("dni" IS NULL OR "dni" ~ '^[0-9]{8}$');
CREATE UNIQUE INDEX "usuarios_dni_key" ON "usuarios"("dni");
```

**Cómo se usaría (código, no esquema):**

- **Inicio de sesión:** el campo pasa a llamarse «DNI o correo». Si lo escrito
  son 8 dígitos, se busca por `dni`; si no, por `email`.
  - El bloqueo por intentos fallidos y la respuesta de tiempo constante
    («correo o contraseña incorrectos», exista o no la cuenta) se mantienen.
- **Importar alumnos (Excel/CSV):** columna opcional «DNI». Un DNI repetido se
  rechaza en esa fila, con el mismo mensaje que hoy tiene un correo repetido.
- **Ficha del alumno** (gestor y docente): el DNI se puede ver y editar.
- Ya no hay registro abierto: sigue cerrado, como ahora.

**Decisiones:**

- **¿B-1?** ¿Sólo DNI peruano de 8 dígitos, o también **carné de extranjería**
  (hasta 12 caracteres alfanuméricos)? Propuesta: sólo DNI ahora. Ampliarlo
  después es cambiar un único CHECK.
- **¿B-2?** ¿El correo sigue siendo **obligatorio** para cada cuenta?
  - Propuesta: **sí, por ahora**. Volverlo opcional cambiaría una columna
    `NOT NULL` existente y la recuperación de contraseña, así que iría en un
    cambio aparte.
  - Si muchos alumnos no tienen correo, avísame y preparo esa propuesta por
    separado.
- **Único en toda la plataforma**, no por colegio: un alumno que estudia en
  dos colegios es **una** cuenta, como ya ocurre con el correo.

---

## C. Colores de marca del colegio

IC §D: «Tabla instituciones con … `logo_url`, `color_primario`,
`color_secundario` y `color_superficie_suave`».

```sql
ALTER TABLE "instituciones"
  ADD COLUMN "color_primario"         TEXT,
  ADD COLUMN "color_secundario"       TEXT,
  ADD COLUMN "color_superficie_suave" TEXT;
ALTER TABLE "instituciones" ADD CONSTRAINT "instituciones_colores_formato"
  CHECK ( (color_primario IS NULL OR color_primario ~ '^#[0-9A-F]{6}$') AND … );
```

**Detalles:**

- **Nombres:** los del documento, igual que `max_alumnos` y `fecha_expiracion`
  (T11).
- **NULL** = colores actuales de la plataforma. Ningún colegio cambia de
  aspecto hasta que se le asigne una paleta.
- **Formato `#RRGGBB`** en mayúsculas, exigido por la base de datos. Así nunca
  puede llegar texto arbitrario a las variables CSS (`--brand-primary`,
  `--brand-secondary`, `--brand-tint`).
- **`logo_url` ya existe** como `logoUrl`, junto con `logoPdfUrl` para los PDF.
  **No se renombra**, porque rompería el código que ya lo usa.

**Qué hace el código después** (sin más cambios de esquema):

- Al subir el logo, se extrae la paleta (node-vibrant).
- Se ajusta el contraste a WCAG AA en OKLCH y se proponen 2 variantes, con
  vista previa.
- Lo que el Director o el gestor confirma se guarda en estas tres columnas.

---

## D. Activación de unidades por colegio

IC §C: «Director/Coordinador (activa/desactiva unidades según su sílabo …)».

```sql
CREATE TABLE "institucion_temas" (
  "institucionId"    TEXT NOT NULL,   -- FK instituciones, CASCADE
  "nodoId"           TEXT NOT NULL,   -- FK nodos_conocimiento, CASCADE
  "activo"           BOOLEAN NOT NULL,
  "actualizadoPorId" TEXT,            -- FK usuarios, SET NULL (auditoría)
  "actualizadoEn"    TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY ("institucionId", "nodoId")
);
```

**Reglas:**

- **Sin fila = activo.** Un tema nuevo nace activo, como pidió el cliente, y
  no hace falta crear filas para el catálogo que ya existe.
- Desactivar **no borra nada**: ni progreso, ni tareas, ni historial. Sólo deja
  de ofrecerse a los alumnos de ese colegio a partir de ese momento.
- Si se borra el colegio o el tema, su fila desaparece con él (CASCADE).
- Mismo blindaje que A: RLS y `REVOKE` a `anon` y `authenticated`.
- Sólo el DIRECTOR de ese colegio, y el SUPERADMIN, pueden cambiarla. Esa
  regla va en el código, con `puedeEscribirEnInstitucion`.

---

## E. Copy-on-Write por colegio y «Restaurar versión original»

IC §C: «Si un docente edita un guion, ejemplo o ejercicio, se clona
automáticamente vinculándolo a su `institucion_id` y `origen_maestro_id`,
ocultando el original solo para ese colegio e incluyendo el botón "Restaurar
versión original"».

**Modelo:** un **clon** es una fila normal de la misma tabla con
`institucionId` igual al colegio y `origen_maestro_id` igual a la fila del
catálogo que sustituye. Aplica a:

| Lo que edita el docente | Tabla |
|---|---|
| Guion / introducción del tema | `nodos_conocimiento` |
| Ejemplo paso a paso | `procedimientos` |
| Ejercicio | `ejercicios` |

```sql
-- en cada una de las tres tablas:
ADD COLUMN "origen_maestro_id" TEXT;                          -- FK a la misma tabla, SET NULL
CHECK ("origen_maestro_id" IS NULL OR
       ("institucionId" IS NOT NULL AND "origen_maestro_id" <> "id"));
CREATE UNIQUE INDEX … ("origen_maestro_id", "institucionId")
  WHERE "origen_maestro_id" IS NOT NULL AND "estado" <> 'ARCHIVADO';

-- y en ejercicios:
CREATE UNIQUE INDEX "ejercicios_maestro_unico_sin_clones"
  ON "ejercicios"("motor","nivel","enunciado")
  WHERE "ambito" = 'MAESTRO' AND "origen_maestro_id" IS NULL;
DROP INDEX "ejercicios_maestro_unico";
```

**Qué garantiza la base de datos:**

1. Un clon siempre pertenece a un colegio.
2. Una fila no puede ser clon de sí misma.
3. **Como mucho un clon vivo** por maestra y colegio.
4. El currículo propio de un colegio (HITO 4: con colegio y sin origen) sigue
   funcionando igual.

**Lectura para un colegio:** sus clones vivos, más las maestras que **no**
tienen clon vivo de ese colegio. Los demás colegios siguen viendo la maestra.

**«Restaurar versión original» = archivar el clon** (`estado = 'ARCHIVADO'`),
no borrarlo:

- El historial del alumno (progreso, diagnósticos, tutorías) apunta al
  ejercicio que resolvió. Borrar el clon dejaría esos registros sin referencia.
- Al archivarlo, el colegio vuelve a ver la maestra al instante.
- El docente puede volver a editar, y eso crea un clon nuevo.
- Las tareas ya asignadas no cambian: guardan su propia copia del enunciado.

**El único cambio no puramente aditivo es el índice único del catálogo.**

- El índice actual `ejercicios_maestro_unico` (motor, nivel, enunciado)
  impediría que un clon conserve el mismo enunciado que su maestra, por ejemplo
  si el docente sólo cambia las pistas.
- Se sustituye por el **mismo índice, excluyendo los clones**.
- Como cubre un subconjunto de las filas del antiguo, los datos actuales ya lo
  cumplen: se crea sin conflictos, y sólo después se retira el antiguo. Es el
  mismo procedimiento que usó el HITO 1.
- Entre filas que no son clones, el catálogo **sigue protegido contra
  duplicados** (comprobado en la §6).

**Lo que comprueba el código, no la base de datos:**

- Que la maestra sea realmente del catálogo (`institucionId IS NULL`) y del
  mismo tema. Un CHECK no puede consultar otras filas.
- La clonación se hace en la aplicación, dentro de una transacción.
- **No se propone ningún trigger.** La base de datos no sabe qué colegio ni qué
  rol tiene la sesión, y la lógica quedaría oculta y difícil de probar.
- La clave única de un tema (`clave`) del clon se genera nueva, derivada de la
  maestra.

**Permisos:** sólo los DOCENTES y el DIRECTOR del colegio clonan, editan y
restauran **sus** clones (`puedeEscribirEnInstitucion`). Nadie de un colegio
puede ver ni tocar los clones de otro.

**Decisiones:**

- **¿E-1?** Cuando el catálogo publica una **versión corregida** de un
  ejercicio que un colegio ya clonó, ¿qué ocurre?
  - Propuesta: el clon del colegio se mantiene, y el panel del docente muestra
    el aviso «Hay una versión nueva del original», con opción de restaurar.
  - Nunca se sobrescribe automáticamente el trabajo del colegio.
- **¿E-2?** ¿Copy-on-Write también para las **reglas y propiedades** y las
  **fichas de método**, o sólo para guion, ejemplos y ejercicios, como dice el
  documento? Propuesta: sólo esos tres por ahora.

---

## 5. Orden de adopción propuesto

1. **B, C y D:** riesgo bajo e independientes entre sí. Se pueden aprobar y
   aplicar ya.
2. **A**, cuando se pase del piloto a la importación real de capítulos.
3. **E**, después de A, para que los clones apunten a un catálogo importado
   estable.

**Para cada bloque aprobado:**

1. Escribo la migración en `prisma/migrations/<fecha>_<bloque>/` y el cambio
   correspondiente en `prisma/schema.prisma`.
2. La pruebo en una base local desechable.
3. Abro el PR para revisión.
4. Ustedes la fusionan a staging; el despliegue la aplica.
5. Se verifica en staging antes de llevarla a producción.

**Antes de aplicar E en producción** conviene ejecutar esta consulta de sólo
lectura, para confirmar que el índice nuevo se crea sin sorpresas. Por
construcción no debería devolver filas:

```sql
SELECT "motor","nivel","enunciado", count(*)
FROM "ejercicios"
WHERE "ambito" = 'MAESTRO'
GROUP BY 1,2,3
HAVING count(*) > 1;
```

## 6. Comprobaciones realizadas (base local desechable)

| # | Comprobación | Resultado |
|---|---|---|
| 1 | Aplicar A, B, C, D y E sobre todas las migraciones actuales | OK |
| 2 | DNI de 8 dígitos se acepta | OK |
| 3 | DNI repetido se rechaza | OK |
| 4 | DNI con letras se rechaza | OK |
| 5 | DNI de 7 dígitos se rechaza | OK |
| 6 | Varios usuarios sin DNI conviven | OK |
| 7 | Color `#1A2B3C` se acepta | OK |
| 8 | Color en minúsculas se rechaza (se normaliza antes) | OK |
| 9 | Texto CSS inyectado como color se rechaza | OK |
| 10 | Desactivar un tema para un colegio | OK |
| 11 | Segunda fila del mismo colegio y tema se rechaza | OK |
| 12 | Duplicado en el catálogo que **no** es clon sigue rechazado | OK |
| 13 | Clon del colegio A con el **mismo** enunciado que la maestra | OK |
| 14 | Segundo clon vivo del mismo colegio se rechaza | OK |
| 15 | Clon del colegio B de la misma maestra | OK |
| 16 | «Restaurar» = archivar el clon | OK |
| 17 | Nuevo clon tras restaurar | OK |
| 18 | Clon sin colegio se rechaza | OK |
| 19 | Fila clon de sí misma se rechaza | OK |
| 20 | Currículo propio del colegio (sin origen) sigue permitido | OK |
| 21 | La maestra queda oculta para el colegio que la clonó | OK |
| 22 | Otro colegio sigue viendo la maestra | OK |
| 23 | Borrar el colegio borra su activación de temas | OK |
| 24 | Aplicar B–E y revertirlas deja el esquema idéntico (`migrate diff` vacío) | OK |
