# T33 · Mínimos del IC aunque el validador retire ítems + estado claro en «Subir libro»

Origen: Kim, 29-12-2026, cap. 5 en la vista previa de Vercel.

## 1. «2 procedimientos paso a paso» con ✗, y el capítulo «válido»

**Causa.** El armado valida el paquete con SymPy y KaTeX. Lo que no pasa se
retira e informa en «Lo que no entró» con el motivo «retirado por el validador».
Un procedimiento o un ejercicio retirado no se reponía, así que el capítulo podía
quedar bajo los mínimos del IC y seguir siendo válido:
- 3 a 5 procedimientos;
- 9 a 12 ejercicios en los tres niveles.

Esos mínimos son advertencias (D5), no errores. Una verificación también puede
pasarse del tiempo en un servidor cargado, lo que explica que la misma página dé
3 en una lectura y 2 en otra.

**Cambio (`extraccion/capitulo.py`).**
- `reponer_procedimientos`: si el validador retira procedimientos y quedan menos
  de 3, se escriben otros sobre variantes de los moldes. Usa los mismos pasos
  estándar que «Procedimiento escrito por el sistema», con revisión humana
  pendiente.
- `reponer_ejercicios`: si el banco baja de 9 o se queda sin un nivel, se añaden
  variantes concretas nuevas, primero del nivel retirado. No repiten enunciados y
  nunca copian el del libro.
- Lo repuesto se valida en una pasada más (ahora 3 pasadas en vez de 2).
- El relleno de procedimientos se hace también DESPUÉS de armarlos: un elegido que
  cae (p. ej. sin «Ahora tú») ya no deja el capítulo con 2.

## 2. En pantalla (`components/admin/subir-libro.tsx`)

- **Marcas:**
  - ✓ verde: cumplido.
  - ⚠ ámbar: meta recomendada por el IC que no se alcanza (procedimientos,
    número de ejercicios y niveles, pistas, plantillas). Dice «recomendado por el
    IC; no impide importar».
  - ✗ rojo: sólo lo que de verdad bloquea:
    - 0 métodos, 0 procedimientos, 0 ejercicios;
    - errores de validación;
    - catálogo maestro;
    - revisión humana pendiente.
- **Progreso:** «N por revisar» se cuenta en vivo. Antes era el número del momento
  del armado («15 por revisar» junto a «Revisión humana: todo revisado»); ahora
  pasa a «todo revisado» igual que el borrador.

## Pruebas

- `tests/test_minimos_t33.py` (8): fallos inyectados en la primera validación.
  - Uno o dos procedimientos retirados → siguen 3 o más, todos con «Ahora tú»,
    numerados y sin errores.
  - Todo el nivel básico retirado → vuelven los tres niveles y 9 o más ejercicios.
  - Sin retiros no cambia nada.
  - Con el código anterior fallan 6 de las 8, como en la pantalla de Kim.
- 80 lecturas alteradas al azar del cap. 5 (bloques quitados o retipados): todas
  con 3 procedimientos.
- Regresión de los capítulos 2–20 contra ad46138: idénticos. Validador de la app
  y KaTeX sin errores.
- `qa/t23-subir-libro-navegador.mjs`: 43/0. Pytest completo: 1164 pasan, 4 omitidas.
- QA en el navegador de los capítulos 2–20 con el libro real, con dos
  comprobaciones nuevas: el progreso dice «todo revisado» tras revisar, y se
  informan las ⚠.
