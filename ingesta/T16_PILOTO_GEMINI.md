# T16 · Piloto de extracción con Gemini

**Aprobado por el cliente el 13-12-2026:**

- piloto con 1 capítulo de Álgebra 1.º;
- `GEMINI_API_KEY` y `GEMINI_MODEL` desde el entorno;
- controles de cuota;
- informe del consumo real **antes** de procesar los 21 capítulos.

**Estado:**

- La extracción **por página** está implementada y probada sin red.
- La ejecución real necesita la clave, que vive sólo en el entorno del cliente.
- El ensamblado del capítulo al contrato v2.2 es el paso siguiente (§6).

## 1. Flujo

```
PDF ──(pypdfium2)──▶ PNG de UNA página ──(Gemini)──▶ JSON de bloques ──(validación estricta)──▶ paginas/p0004.json
                                                                                       └──▶ consumo.jsonl (fichas)
```

**El modelo sólo lee y redacta:**

- extrae teoría, reglas, ejemplos resueltos y ejercicios;
- descarta el material con derechos ajenos (anécdotas, personajes,
  logotipos, fotos, marcas de agua);
- parafrasea los problemas verbales conservando números y estructura;
- describe los gráficos como especificación para el generador propio
  ([`T16_GENERADOR_SVG.md`](T16_GENERADOR_SVG.md)). Nunca escribe SVG.

**Respuesta exacta.** Las alternativas a)–e) del libro **no se transcriben**.
El bloque queda marcado `alternativas_omitidas` y la respuesta la calcula
SymPy en el validador.

**Lo determinista no lo hace el modelo:** la verificación con SymPy, el linter
KaTeX, los SVG, las transacciones y los permisos.

## 2. Controles de cuota

| Control | Cómo |
|---|---|
| Tope de páginas | `--max-paginas`: 5 por defecto, nunca más de 60 por ejecución. Las fallidas también cuentan. |
| Tope de fichas | `--max-fichas`: 250 000 por defecto. Al alcanzarlo no se empieza otra página. |
| Una página a la vez | Proceso secuencial. Un archivo `.bloqueo` impide dos ejecuciones sobre la misma carpeta. |
| Sin reprocesar | Una página con resultado guardado no se vuelve a enviar. Para rehacerla hay que borrar su archivo a mano. |
| Otro PDF, otra carpeta | La carpeta guarda la huella sha256 del PDF y se niega a mezclar dos libros. |
| Registro de fichas | `consumo.jsonl`: una línea por llamada, también las fallidas, con fichas de entrada, salida y razonamiento, segundos y modelo. |
| Reintentos | Sólo 429/5xx o red: 3 intentos con espera (5 s y 10 s). Un 401/403/404 detiene la ejecución. |
| Secretos | La clave va en la cabecera `x-goog-api-key`, nunca en la URL ni en los mensajes. El cuerpo de los errores no se copia. |

**Modelo:**

- Por defecto, `GEMINI_MODEL`, el mismo que el tutor.
- `INGESTA_GEMINI_MODEL` cambia el modelo **sólo para la extracción**. El
  cliente pidió que se le avise antes de usarlo.
- `INGESTA_GEMINI_RAZONAMIENTO` (opcional) fija el presupuesto de razonamiento
  en los modelos que lo admiten. Las fichas de razonamiento se cobran como
  salida.

## 3. Ejecución

```bash
cd ingesta
# 0) Sin coste: cuántas páginas tiene el PDF.
python -m extraccion contar --pdf /ruta/1SECALGGARCILAZO.pdf
# 1) Piloto: capítulo 1 (págs. 3–5 del PDF de Álgebra 1.º).
python -m extraccion procesar --pdf /ruta/1SECALGGARCILAZO.pdf --paginas 3-5 \
    --salida /ruta/fuera/del/repo/piloto_cap01 --max-paginas 5 --max-fichas 100000
# 2) Informe: consumo real y estimación para el libro completo (62 págs.).
python -m extraccion consumo --salida /ruta/fuera/del/repo/piloto_cap01 --paginas-totales 62
```

**Códigos de salida:**

- 0: todo bien.
- 1: alguna página falló. Se reintenta en la próxima ejecución.
- 2: configuración o parámetros no válidos.
- 3: parada por un error del modelo (clave, modelo inexistente).

**La carpeta de salida contiene texto derivado del libro.** Va **fuera del
repositorio** y no se publica.

**Dónde se ejecuta:** decisión del cliente (14-12-2026), una **ruta protegida
del servicio actual de Render**, con el mismo token y **una página por
llamada**. Así no hace falta Shell ni Jobs, y ninguna petición se acerca al
límite de tiempo.

### 3.1 Ruta `POST /extraer?pagina=N` (servicio de Render)

- **Cuerpo:** el PNG de la página o el PDF entero, del que se renderiza la
  página `N`. Cabecera `Authorization: Bearer <INGESTA_VALIDADOR_TOKEN>`.
- **Respuesta 200:** `{pagina, modelo, uso: {entrada, salida, razonamiento,
  total}, contenido, avisos}`. Si la respuesta del modelo no se puede usar,
  `error: "respuesta_no_valida"`, **con** su `uso`, porque las fichas se
  gastaron igual.
- **Errores:**
  - 503 `piloto_deshabilitado`, `sin_token`, `sin_clave`, `sin_modelo`;
  - 401 `no_autorizado`;
  - 400 `pagina_no_valida` o `cuerpo_no_valido`;
  - 411 y 413 por la longitud del cuerpo;
  - 429 `tope_diario`;
  - 502 `modelo`, con `codigo` y `reintentable`.
- **Seguridad:**
  - **apagada** salvo `INGESTA_PILOTO_HABILITADO=1`;
  - la clave de Gemini no sale del servidor;
  - las **instrucciones las pone el servidor**, así que con el token no se
    puede usar el modelo para otra cosa;
  - 1 intento por llamada, con 120 s como máximo (gunicorn corta a los 180 s);
  - **tope diario** de páginas (`INGESTA_PILOTO_MAX_PAGINAS_DIA`, 30 por
    defecto, por proceso);
  - cada llamada deja en el **log de Render** una línea con página,
    resultado, fichas, segundos y modelo, sin contenido.

**Variables nuevas en el servicio de Render:**

| Variable | Valor |
|---|---|
| `INGESTA_PILOTO_HABILITADO` | `1` (para apagarla: borrarla) |
| `GEMINI_API_KEY` | la clave (Secret) |
| `GEMINI_MODEL` | el mismo modelo que el tutor |
| `INGESTA_PILOTO_MAX_PAGINAS_DIA` | opcional, 30 por defecto |

`requirements.txt` añade `pypdfium2` y `pillow`. Render los instala en su
próximo despliegue.

### 3.2 Quién llama

**a) La CLI del piloto en modo remoto (recomendado).** Mantiene en local
todos los controles de §2: topes, sin reprocesar, `consumo.jsonl` e informe.
Sólo necesita `INGESTA_VALIDADOR_TOKEN` en el entorno; la clave de Gemini
queda en Render.

```bash
cd ingesta
INGESTA_VALIDADOR_TOKEN=… python -m extraccion procesar --pdf /ruta/1SECALGGARCILAZO.pdf     --paginas 3-5 --salida /fuera/del/repo/piloto_cap01 --remoto https://serv-valida-docenteia.onrender.com
python -m extraccion consumo --salida /fuera/del/repo/piloto_cap01 --paginas-totales 62
```

**b) `curl`, una página por vez.** No necesita Python. El consumo de cada
página viene en la respuesta (`uso`).

```bash
curl -sS -X POST -H "Authorization: Bearer $INGESTA_VALIDADOR_TOKEN"      --data-binary @1SECALGGARCILAZO.pdf      "https://serv-valida-docenteia.onrender.com/extraer?pagina=3" -o pagina3.json
```

## 4. Primeros datos, sin modelo

- **El PDF:** `1SECALGGARCILAZO.pdf` tiene 62 páginas. El capítulo 1,
  «Operaciones básicas», ocupa las págs. 3–5; el capítulo 2, «Potenciación
  I», empieza en la 6.
- **Cada página:** se envía como PNG de 1132×1600, de 175 a 390 KB, y se
  renderiza en unos 0,5 s.
- **Ejercicios:** son de opción múltiple (a–e) y llevan marca de agua de la
  editorial. Las instrucciones `pagina-v2` cubren ambos casos.

## 5. Pruebas

`ingesta/tests/test_extraccion_t16.py` (32) y `test_extraccion_servicio_t16.py` (25: la ruta, el cliente remoto y una ejecución de punta a punta contra la ruta): sin red. Usan un PDF
**sintético** generado por la propia prueba y un modelo falso o con la petición
HTTP inyectada.

**Qué cubren:**

- el renderizado y los PDF no válidos;
- los rangos de páginas;
- la limpieza de la respuesta del modelo: tipos, longitudes, gráficos,
  alternativas;
- que no se reprocesa;
- los topes de páginas y de fichas;
- un fallo reintentable que no marca la página como hecha;
- una clave rechazada que detiene todo;
- una respuesta no válida que se registra con sus fichas;
- que no se mezclan PDF y el bloqueo;
- el informe de consumo y el coste;
- la petición a Gemini: clave en cabecera, imagen en línea, JSON, uso con
  razonamiento;
- los reintentos y los errores sin secretos;
- la CLI.

## 6. Ensamblado del capítulo

**Hecho en T23** (18-12-2026): ver [`T23_SUBIR_LIBRO.md`](T23_SUBIR_LIBRO.md). Lo que sigue es el plan original.

### Plan original

Las páginas del capítulo se convierten en un paquete del contrato v2.2:

- unidad e **introducción** de 3 a 5 oraciones (T16);
- métodos;
- procedimientos con «Ahora tú»;
- ejercicios en 3 niveles con 3 pistas y plantillas;
- locuciones.

Después se valida con el validador (SymPy y KaTeX) y se mide también su
consumo. Si el cliente lo autoriza, se sube a staging con el importador.
