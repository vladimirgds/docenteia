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

## 5. Lo que falta decidir: dónde se guarda el SVG en la app

El importador **sigue respondiendo `svg_no_soportado`** a un SVG seguro
(T6.1, [`T6_1_INTEGRACION.md`](T6_1_INTEGRACION.md) §2). El almacén de
imágenes sólo admite PNG, JPEG y WebP, y servir SVG tiene implicaciones de
seguridad. Este generador no cambia eso.

**Opciones, a decidir por el cliente:**

| Opción | Esquema | Qué implica |
|---|---|---|
| **a) Rasterizar a PNG al importar** y reutilizar `imagenUrl` | Sin cambios | Se convierte el SVG validado en PNG con `sharp`, que ya llega con Next; habría que declararlo como dependencia. Se pierde la nitidez vectorial al ampliar. |
| **b) Columna de texto `grafico_svg`** en métodos, procedimientos y ejercicios, mostrada con `<img src="data:image/svg+xml,…">` | **Columna nueva** (aprobación) | Vectorial y ligero. Dentro de `<img>` el navegador no ejecuta scripts, y además pasa la lista blanca. |
| **c) Ampliar el almacén a `image/svg+xml`** | Infraestructura (bucket) | Es la que más revisión de seguridad exige (T6.1 §2.1, puntos 1–3). **No se recomienda.** |

**Recomendación:** b). Mientras se decide, el generador ya sirve para el
piloto: los SVG viajan en el JSON del capítulo y el validador los comprueba.
