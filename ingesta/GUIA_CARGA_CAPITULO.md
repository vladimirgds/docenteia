# Guía de operación · Cargar un capítulo al banco de ejercicios

Para el **Administrador** de la plataforma. Acompaña al video
`MentorIA-flujo-carga-capitulo.mp4` (3 min 41 s, entorno de prueba local, capítulo de
demostración con datos sintéticos validado contra un catálogo de demostración).

**El archivo debe usar la redacción literal del catálogo CNEB del servidor.** En
staging es el catálogo oficial del MINEDU: competencia, capacidades y desempeño
se copian tal cual. Una competencia que no está en el catálogo da el error
`competencia_desconocida` y el capítulo queda «sin identidad». El ejemplo
`ejemplo-capitulo-correcto-cneb.json` usa la redacción oficial de 1.º de
Secundaria y pasa sin errores.

Las tres pantallas se usan **siempre en este orden**:

| Orden | Pantalla (menú del Administrador) | Para qué | ¿Guarda algo? |
|---|---|---|---|
| 1 | **Revisión curricular** | Leer y validar el archivo del capítulo | **No** |
| 2 | **Importar paquete** | Cargar el capítulo al banco | Sí, en **borrador** |
| 3 | **Temas** y **Ejercicios** | Revisar y publicar | Publica |

## Paso 1 · Revisión curricular (no guarda nada)

1. «Elegir paquete JSON» → el archivo del capítulo.
2. «Validar paquete».
3. Revisar:
   - **Resumen**: tema, grado, competencia, capacidades, conteos y «Pistas:
     exactamente 3».
   - **Metadatos CNEB**: lo que falte aparece marcado «falta».
   - **Métodos / Procedimientos**: explicación, fórmulas, pasos y «Ahora tú».
   - **Ejercicios**: el enunciado como lo verá el alumno, la respuesta, las 3
     pistas y las insignias de verificación.
   - **Correcciones**: la lista de errores y avisos, con su ubicación.
4. **Si hay errores, no se importa.** Se corrige el archivo y se vuelve a
   revisar. Hasta aquí no se ha guardado nada.

## Paso 2 · Importar paquete (entra en borrador)

1. Elegir **el mismo archivo** revisado en el paso 1.
2. «1. Previsualizar»: el servidor valida todo de nuevo y dice qué va a crear
   (unidad nueva o versión nueva). Todavía no guarda nada.
3. Si dice **«Listo para importar»**: «2. Importar Paquete JSON» y confirmar.
   Las **advertencias** no impiden importar; los **errores** sí, y el botón no
   se habilita.
   - La vista previa también revisa el **banco**: si un ejercicio ya existe con
     el mismo enunciado y nivel en otro capítulo (o en los ejercicios antiguos),
     sale **«Rechazado»** con `colision_ejercicio_maestro`, la ruta del ejercicio
     (`$.ejercicios[n]`) y el tema que ya lo tiene. Se cambia o se quita ese
     ejercicio del archivo y se vuelve a previsualizar.
4. Resultado **«Importado»**. Todo quedó en **borrador** y ningún alumno lo ve.
5. «Últimos intentos» registra cada carga. El mismo archivo otra vez sale
   **«Ya importado»** y no duplica nada.

*(Opcional)* En «Revisión curricular» el capítulo importado aparece en la lista
«Capítulo», sin la etiqueta [DEMOSTRACIÓN], para revisarlo tal como quedó
guardado. Es sólo lectura.

## Paso 3 · Temas y Ejercicios (publicar)

1. **Temas**: el tema del capítulo aparece en «Borrador» → «Publicar».
2. **Ejercicios** → «Banco de ejercicios»:
   - filtrar por el **tema** del capítulo y por **Borrador**;
   - revisar cada ejercicio: enunciado, respuesta e insignia «Verificado»;
     «Editar» permite corregirlo antes;
   - «Publicar».
3. Los ejercicios publicados ya pueden usarse en las tareas de los alumnos.

## Qué evita errores de carga

- No importar un capítulo que en el paso 1 muestra errores.
- Copiar competencia, capacidades y desempeño **literalmente** del catálogo CNEB.
- No repetir un ejercicio (mismo enunciado y nivel) que ya esté en otro
  capítulo: la vista previa lo rechaza.
- Revisar e importar **el mismo** archivo.
- Volver a importar un archivo ya cargado no hace daño: sale «Ya importado».
- Si un capítulo corregido se importa de nuevo, la previsualización avisa de
  que se creará una versión nueva, y el resultado dice cuántos ejercicios se
  crearon, actualizaron o archivaron.
- Para quitar los **ejercicios antiguos**, que no vienen de un paquete, se
  usa el script con respaldo `npm run db:limpiar-ejercicios`
  ([`T18_BLOQUE_A_Y_LIMPIEZA.md`](T18_BLOQUE_A_Y_LIMPIEZA.md) §3). No toca lo
  importado.
