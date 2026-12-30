"""Qué se le pide al modelo por página y cómo se comprueba lo que devuelve.

La extracción es por PÁGINA y produce un JSON intermedio («bloques»), no el
contrato v2.2: el ensamblado del capítulo (métodos, procedimientos, 3 niveles,
3 pistas, plantillas, locuciones) es un paso posterior, y la verificación
final siempre la hacen SymPy y el linter KaTeX del validador, no el modelo.

Respuesta exacta (cliente, 13-12-2026): las alternativas a)–e) del libro NO se
transcriben; el bloque queda marcado `alternativas_omitidas` y su respuesta se
calcula después con SymPy.

Limpieza editorial (IC): se descarta el material con copyright ajeno
(anécdotas, personajes, logotipos, fotos decorativas) y los problemas verbales
se parafrasean conservando su estructura matemática.

Lo que devuelve el modelo NO es de fiar: se valida campo a campo con límites
estrictos; lo que no encaja se descarta con un aviso (sin copiar contenido).
Los gráficos llegan como ESPECIFICACIÓN para `graficos.generar`, nunca como SVG.
"""

from __future__ import annotations

import json
from typing import Any

from graficos import EspecificacionNoValida, TIPOS as TIPOS_GRAFICO, generar

VERSION_INSTRUCCIONES = "pagina-v2"  # v2: sin opción múltiple (decisión del cliente)

TIPOS_PAGINA = ("contenido", "portada", "indice", "evaluacion", "solucionario", "otro")
TIPOS_BLOQUE = ("titulo", "introduccion", "definicion", "regla", "ejemplo_resuelto", "ejercicio", "problema_verbal")
DESCARTES = ("anecdota", "personaje", "logotipo", "foto_decorativa", "publicidad", "otro")
NIVELES = ("Básico", "Intermedio", "Avanzado")

# T34: 40 bloques se quedaban cortos en una página densa leída por Gemini (que
# parte cada ejemplo en varios bloques): lo que sobraba —el final de la página,
# a menudo los ejemplos más completos— se perdía sin más. 120 sigue acotado.
MAX_BLOQUES = 120
MAX_TEXTO = 1500
MAX_KATEX = 500
MAX_PASOS = 12  # = MAX_PASOS de la app (lib/docente/procedimientos.ts)

#: T34: nombres de tipo que Gemini usa a veces en lugar de los del contrato.
#: Antes el bloque se descartaba entero; ahora se reconoce.
SINONIMOS_TIPO = {
    "ejercicio_resuelto": "ejemplo_resuelto", "ejemplo": "ejemplo_resuelto",
    "problema_resuelto": "ejemplo_resuelto", "ejemplos_resueltos": "ejemplo_resuelto",
    "ejercicios": "ejercicio", "ejercicio_propuesto": "ejercicio", "actividad": "ejercicio",
    "problema": "problema_verbal", "problema_propuesto": "problema_verbal",
    "propiedad": "regla", "formula": "regla", "teorema": "regla", "ley": "regla", "propiedades": "regla",
    "concepto": "definicion",
    "subtitulo": "titulo", "encabezado": "titulo",
    "texto": "introduccion", "parrafo": "introduccion", "nota": "introduccion", "explicacion": "introduccion",
}
_TILDES = str.maketrans("áéíóúü", "aeiouu")

INSTRUCCIONES = f"""Eres un editor de matemáticas para Secundaria (Perú, CNEB). Recibes UNA página de un libro escolar como imagen.
Devuelve SOLO un objeto JSON con esta forma exacta:

{{
  "pagina": <número de página que te indico>,
  "tipo_pagina": uno de {list(TIPOS_PAGINA)},
  "descartado": lista con lo que viste y NO transcribiste, de {list(DESCARTES)},
  "bloques": [
    {{
      "tipo": uno de {list(TIPOS_BLOQUE)},
      "texto": "explicación o enunciado en español natural, sin LaTeX",
      "katex": "expresión matemática en KaTeX, o null",
      "pasos": [{{"katex": "paso en KaTeX", "explicacion": "qué se hizo, en español sin LaTeX"}}],
      "respuesta": "respuesta exacta impresa en la página, o null",
      "nivel": uno de {list(NIVELES)} o null,
      "parafraseado": true si reescribiste el enunciado,
      "alternativas_omitidas": true si el ejercicio traía alternativas (a, b, c…) que NO transcribiste,
      "grafico": null o una especificación de gráfico (ver abajo)
    }}
  ]
}}

Reglas:
1. NO copies material con derechos ajenos: anécdotas, historias, nombres de personajes, marcas, logotipos ni fotos decorativas. Anótalos en "descartado".
2. Problemas verbales: PARAFRASÉALOS con otras palabras y otros nombres/contextos neutros, conservando EXACTAMENTE los números, las relaciones y la pregunta matemática. Marca "parafraseado": true.
3. Transcribe la matemática con exactitud en KaTeX (\\frac, ^, \\sqrt, \\cdot, \\times, \\le, \\ge). Sin \\mbox ni macros propias.
4. "texto" y "explicacion" van en español natural SIN símbolos LaTeX: se leerán en voz alta.
5. "pasos" sólo en "ejemplo_resuelto": cada paso es una igualdad que sigue a la anterior.
6. "respuesta": sólo si la página la imprime como solución; si no, null. No resuelvas tú los ejercicios.
   La plataforma usa RESPUESTA EXACTA, nunca opción múltiple: si un ejercicio trae alternativas (a), b), c)…),
   NO las transcribas ni las uses como respuesta; marca "alternativas_omitidas": true (la respuesta se calculará con SymPy).
7. "grafico": si un ejercicio necesita una figura, descríbela con números usando un "tipo" de {list(TIPOS_GRAFICO)}:
   - recta_numerica: {{"tipo":"recta_numerica","min":-5,"max":5,"puntos":[{{"valor":2,"etiqueta":"A"}}],"intervalos":[{{"desde":-1,"hasta":null,"incluye_desde":true}}]}}
   - conjuntos: {{"tipo":"conjuntos","nombres":["A","B"],"regiones":{{"A":[1,2],"AB":[3],"B":[4]}},"fuera":[5]}}
   - plano_cartesiano: {{"tipo":"plano_cartesiano","rectas":[{{"m":2,"b":-1}}],"parabolas":[{{"a":1,"b":0,"c":-4}}],"puntos":[{{"x":1,"y":1,"etiqueta":"P"}}]}}
   - poligono: {{"tipo":"poligono","vertices":[[0,0],[4,0],[0,3]],"etiquetas_lados":["4 cm","5 cm","3 cm"],"angulo_recto_en":0}}
   Si la figura no encaja en esos tipos, pon null. NUNCA escribas SVG.
8. Portadas, índices y páginas sin matemática: "bloques": []. Marcas de agua y logotipos de la editorial van a "descartado".
"""


def instrucciones_para(pagina: int) -> str:
    return INSTRUCCIONES + f"\nNúmero de página: {pagina}\n"


class PaginaNoValida(ValueError):
    """La respuesta del modelo no es un JSON de página utilizable."""


def _tipo(valor: Any) -> str | None:
    if not isinstance(valor, str):
        return None
    clave = valor.strip().lower().translate(_TILDES).replace(" ", "_").replace("-", "_")
    return clave if clave in TIPOS_BLOQUE else SINONIMOS_TIPO.get(clave)


def _paso(p: Any) -> dict:
    """Un paso de ejemplo resuelto. T34: acepta un paso escrito como texto suelto
    y los nombres de campo que Gemini usa a veces (`formula`, `latex`…)."""
    if isinstance(p, str):
        return {"katex": _texto(p, MAX_KATEX), "explicacion": None}
    if not isinstance(p, dict):
        raise TypeError
    katex = next((p[k] for k in ("katex", "formula", "latex", "expresion") if p.get(k) is not None), None)
    expl = next((p[k] for k in ("explicacion", "explicación", "texto", "descripcion") if p.get(k) is not None), None)
    return {"katex": _texto(katex, MAX_KATEX), "explicacion": _texto(expl, MAX_TEXTO)}


def _texto(valor: Any, maximo: int, numero: bool = False) -> str | None:
    if valor is None:
        return None
    if numero and isinstance(valor, (int, float)) and not isinstance(valor, bool):
        valor = str(valor)  # T34: «respuesta»: 12 (número) en lugar de "12"; sólo en matemática
    if not isinstance(valor, str):
        raise TypeError
    valor = valor.strip()
    if len(valor) > maximo:
        raise ValueError
    return valor or None


def validar_pagina(texto: str, pagina: int) -> tuple[dict, list[str]]:
    """(página limpia, avisos). Lanza `PaginaNoValida` si no se puede usar nada."""
    try:
        datos = json.loads(texto)
    except ValueError as e:
        raise PaginaNoValida("la respuesta no es JSON") from e
    if not isinstance(datos, dict):
        raise PaginaNoValida("la respuesta no es un objeto JSON")
    avisos: list[str] = []
    if datos.get("pagina") != pagina:
        avisos.append(f"el modelo indicó otra página ({datos.get('pagina')!r}); se usa {pagina}")
    tipo_pagina = datos.get("tipo_pagina")
    if tipo_pagina not in TIPOS_PAGINA:
        avisos.append("tipo_pagina desconocido: se usa «otro»")
        tipo_pagina = "otro"
    descartado = datos.get("descartado") or []
    if not isinstance(descartado, list):
        descartado = []
    descartado = sorted({d for d in descartado if d in DESCARTES})

    bloques_crudos = datos.get("bloques")
    if not isinstance(bloques_crudos, list):
        raise PaginaNoValida("falta la lista «bloques»")
    if len(bloques_crudos) > MAX_BLOQUES:
        avisos.append(f"más de {MAX_BLOQUES} bloques: se ignoran los sobrantes")
        bloques_crudos = bloques_crudos[:MAX_BLOQUES]

    bloques = []
    for i, b in enumerate(bloques_crudos):
        donde = f"bloques[{i}]"
        tipo = _tipo(b.get("tipo")) if isinstance(b, dict) else None
        if tipo is None:
            avisos.append(f"{donde}: tipo de bloque no válido, se descarta")
            continue
        try:
            limpio = {
                "tipo": tipo,
                "texto": _texto(b.get("texto"), MAX_TEXTO),
                "katex": _texto(b.get("katex"), MAX_KATEX, numero=True),
                "respuesta": _texto(b.get("respuesta"), MAX_KATEX, numero=True),
                "nivel": b.get("nivel") if b.get("nivel") in NIVELES else None,
                "parafraseado": b.get("parafraseado") is True,
                "alternativas_omitidas": b.get("alternativas_omitidas") is True,
                "pasos": [],
                "grafico": None,
            }
            pasos = b.get("pasos") or []
            if not isinstance(pasos, list):
                raise TypeError
            if len(pasos) > MAX_PASOS:
                # T34: se conserva el bloque (enunciado y respuesta); los pasos los
                # escribe el sistema, como en un capítulo sin ejemplos resueltos.
                avisos.append(f"{donde}: más de {MAX_PASOS} pasos; se conserva el ejemplo sin sus pasos")
                pasos = []
            limpio["pasos"] = [x for x in (_paso(p) for p in pasos) if x["katex"] or x["explicacion"]]
        except (TypeError, ValueError):
            avisos.append(f"{donde}: campos con tipo o longitud no válidos, se descarta")
            continue
        if not (limpio["texto"] or limpio["katex"]):
            avisos.append(f"{donde}: bloque vacío, se descarta")
            continue
        if limpio["pasos"] and limpio["tipo"] in ("ejercicio", "problema_verbal"):
            # T35: un ejercicio que trae su resolución es un ejemplo resuelto
            # (gemini-2.5-flash-lite los marca «ejercicio»; antes se perdían los pasos).
            limpio["tipo"] = "ejemplo_resuelto"
        elif limpio["pasos"] and limpio["tipo"] != "ejemplo_resuelto":
            avisos.append(f"{donde}: «pasos» sólo en ejemplo_resuelto; se ignoran")
            limpio["pasos"] = []
        grafico = b.get("grafico")
        if grafico is not None:
            try:
                generar(grafico)  # sólo se guarda la especificación si se puede dibujar
                limpio["grafico"] = grafico
            except EspecificacionNoValida as e:
                avisos.append(f"{donde}: gráfico no válido ({e}); se omite")
        bloques.append(limpio)

    return {"pagina": pagina, "tipo_pagina": tipo_pagina, "descartado": descartado, "bloques": bloques}, avisos
