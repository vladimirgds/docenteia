# T16 · Generador vectorial propio (SVG)

IC, «Generación Vectorial Propia»: «creación programática de gráficos
matemáticos ligeros (< 5 KB, sanitizados contra XSS) a partir de parámetros
geométricos/conjuntos». Hito 1: «Generador vectorial SVG». Hito 2: «SVGs
geométricos, rectas y conjuntos».

## 1. Qué es

`ingesta/graficos` convierte una **especificación JSON pequeña** en un SVG
**determinista**: el mismo JSON siempre da los mismos bytes.

```
{"tipo": "recta_numerica", "min": -4, "max": 6,
 "intervalos": [{"desde": -2, "hasta": 3, "incluye_hasta": false}]}
        │  graficos.generar(spec)
        ▼
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 380 84" …>…</svg>   (≈1,3 KB)
```

**El modelo (Gemini) nunca escribe SVG.** En el piloto, el modelo sólo
describe *qué* dibujar con números y etiquetas cortas. El trazado lo hace este
código, sin dependencias, con la biblioteca estándar de Python. Por eso:

- todo texto de entrada se **escapa**, nunca se interpreta;
- lo que sale cumple **dos** listas blancas:
  - la del contrato (`ingesta/contrato/svg.py`, `svg_no_admitido`);
  - la del importador de la app (`lib/ingesta/svg.ts`), que es más estricta:
    «menos de 5 KB» estricto y sin `role` ni `aria-*`.
- si alguna vez no las cumpliera, `generar` lanza `SvgFueraDeContrato` en
  lugar de devolver un SVG dudoso.

## 2. Tipos

| `tipo` | Dibuja | Campos (opcionales en cursiva) | Límites |
|---|---|---|---|
| `recta_numerica` | Recta con marcas, puntos e intervalos; sirve para soluciones de inecuaciones | `min`, `max`, *`paso`* (1), *`puntos`* `[{valor, etiqueta, relleno}]`, *`intervalos`* `[{desde, hasta, incluye_desde, incluye_hasta}]`; `null` = ±∞ | ≤ 30 marcas, 10 puntos, 4 intervalos |
| `conjuntos` | Venn de 2 o 3 conjuntos | `nombres` `["A","B"(,"C")]`, *`universo`* ("U"), *`regiones`* `{A, B, C, AB, AC, BC, ABC: [elementos]}`, *`fuera`* | ≤ 8 elementos por región; elementos de ≤ 8 caracteres |
| `plano_cartesiano` | Ejes, cuadrícula, puntos, rectas y parábolas | *`xmin`/`xmax`/`ymin`/`ymax`* (±5), *`paso`*, *`puntos`* `[{x, y, etiqueta}]`, *`rectas`* `[{m, b, etiqueta}]` o `[{x}]` (vertical), *`parabolas`* `[{a, b, c, etiqueta}]` | ≤ 20 marcas por eje, 8 puntos, 4 rectas, 2 parábolas |
| `poligono` | Figura con vértices, lados y ángulo recto | `vertices` `[[x, y], …]`, *`etiquetas_vertices`*, *`etiquetas_lados`*, *`angulo_recto_en`* (índice o lista) | 3 a 8 vértices; sin área → error |

**Reglas comunes:**

- *`titulo`* de hasta 120 caracteres: es el nombre accesible, como primer
  `<title>`.
- Etiquetas de hasta 24 caracteres (12 en conjuntos y polígonos), sin
  caracteres de control.
- Números finitos entre −10 000 y 10 000. Los booleanos no cuentan como
  números.
- Una clave desconocida es un **error**, no se ignora.
- Los mensajes de error nunca copian el contenido.
- **Peor caso** con todos los límites al máximo: 4,9 KB. Los casos normales
  ocupan entre 0,8 y 2,5 KB.

## 3. Uso

```bash
# Una especificación → un SVG; una lista → un JSON con un SVG por elemento.
cd ingesta && ../.venv/Scripts/python -m graficos especificacion.json salida.svg
```

```python
from graficos import generar, EspecificacionNoValida
ejercicio["grafico_svg"] = generar({"tipo": "conjuntos", "nombres": ["A", "B"], "regiones": {"AB": [3]}})
```

## 4. Pruebas

| Prueba | Qué comprueba | Resultado |
|---|---|---|
| `ingesta/tests/test_graficos_t16.py` | Cada tipo; determinismo; escapado; ángulo recto en el vértice 0; peores casos < 5 KB, también con números largos; 31 especificaciones no válidas; 1000 aleatorias con semilla fija (ninguna admitida sale del contrato); CLI | 54 ✓ |
| `npm run qa:t16-graficos-svg` | Ejemplos, peores casos y 491 aleatorias pasan **`comprobarSvg` de la app**; control: `role`, `<script>` y `on*` siguen rechazándose | 10 ✓ |

## 5. Dónde se guarda el SVG en la app (decidido: opción b)

El cliente **aprobó el 14-12-2026** la columna de texto `grafico_svg` en
métodos, procedimientos y ejercicios, mostrada saneada y sin ejecutar nada.
Se descartaron rasterizar a PNG (pierde nitidez) y ampliar el almacén de
imágenes a `image/svg+xml` (más superficie de ataque).

| Pieza | Dónde | Qué hace |
|---|---|---|
| Migración | `prisma/migrations/20261214100000_grafico_svg` | `grafico_svg TEXT NULL` en `ejercicios` y `procedimientos` (los métodos son procedimientos `METODO`). Aditiva: ninguna fila cambia. CHECK `octet_length < 5120` como red de seguridad. Reversión en el propio archivo. |
| Importador | `lib/ingesta/mapeo.ts` | Un SVG que pasa `comprobarSvg` se guarda **tal cual** en `graficoSvg`; uno peligroso o de 5 KB o más sigue rechazando el paquete con `svg_inseguro` y su ruta. Ya no se emite `svg_no_soportado`. Un gráfico distinto en una versión nueva actualiza la misma fila del ejercicio; quitarlo lo deja en `null`. |
| Mostrar | `lib/graficos/svg-servidor.ts` | Cada vez que sale hacia un navegador se **vuelve a comprobar** con la misma lista blanca (si no pasa, no se muestra; nunca se «arregla») y se convierte en `data:image/svg+xml;base64,…`. El texto alternativo sale del `<title>`. |
| Componente | `components/estudiante/grafico-enunciado.tsx` | Sólo `<img>`: el navegador no ejecuta scripts ni carga recursos de un SVG dentro de un `<img>`. Nunca `dangerouslySetInnerHTML`, `<object>` ni `<iframe>`. |
| Vistas del alumno | `app/estudiante/leccion/page.tsx`, `components/estudiante/tarea-de-banco.tsx`, `lib/tutoria/servidor.ts`, `lib/pizarra/servidor.ts`, `components/pizarra/pizarra-interactiva.tsx` | Tarea del banco (ejercicio activo, revisión y equivalente del tutor) y pizarra del procedimiento. |

**Limitación conocida (pendiente de decisión del cliente):** la copia
congelada de una tarea al asignarla (`tarea_ejercicios`) y el historial de
versiones del ejercicio (`ejercicio_versiones`) **no** tienen columna para el
gráfico. La tarea muestra el gráfico **actual** del ejercicio, y el historial
guarda el gráfico de cada versión del paquete sólo en la copia inmutable de
la pertenencia (`paquete_curricular_ejercicios.contenido`, bloque A).
Congelarlo también ahí son dos columnas más que no están aprobadas.

**Pruebas:** `qa/ingesta-importador.mjs` §K (importación a la columna, v2 que
cambia el gráfico, v3 que lo quita, re-comprobación al mostrar, texto
alternativo) y `qa/ingesta-bd-pglite.mjs` §T16 (tipo de columna, 5119 B
admitido, 5120 B y 2600 «ñ» rechazados por el CHECK, bloque A encima, reversión).
