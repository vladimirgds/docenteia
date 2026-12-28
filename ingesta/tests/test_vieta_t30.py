"""T30 · Suma y producto de raíces (cap. «Ecuación cuadrática III»).

El enunciado junta la ecuación y lo que se pregunta: `2x^2 - 5x + 1 = 0;\\ x_1 + x_2`.
El verificador lo reduce a la suma S = −b/a y al producto P = c/a (sin calcular
las raíces); una condición («x₁ + x₂ = 3») determina el parámetro de la ecuación.
Los pasos del libro se usan si TODOS se comprueban; si no, los escribe el sistema.
Ejemplos genéricos, no del libro.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica
from extraccion import algebra as AL
from extraccion import vieta as VI
from extraccion.capitulo import DatosCapitulo, armar_capitulo
from verificador.latex import validar_latex, validar_locucion
from verificador.verificar import verificar_cadena, verificar_ejercicio
from verificador.vieta import analizar_vieta, es_vieta

CATALOGO = Path(__file__).resolve().parents[1] / "demo-catalogo-sintetico.json"
POLITICA = Politica(aislamiento=False)


def ok(enunciado: str, respuesta: str) -> bool:
    return verificar_ejercicio({"enunciado": enunciado, "respuesta": respuesta}).ok


# ── Verificador ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("enunciado,respuesta", [
    ("4x^2 - 5x + 9 = 0;\\ x_1 + x_2", "\\frac{5}{4}"),            # raíces complejas: da igual
    ("4x^2 - 5x + 9 = 0;\\ x_1 \\cdot x_2", "\\frac{9}{4}"),
    ("4x^2 - 5x + 9 = 0;\\ x_1 x_2", "\\frac{9}{4}"),
    ("x^2 - 7x + 3 = 0;\\ M = x_1 + x_2 - x_1 x_2", "M = 4"),
    ("x^2 - 7x + 3 = 0;\\ x_1^2 + x_2^2", "43"),
    ("x^2 - 7x + 3 = 0;\\ \\frac{1}{x_1} + \\frac{1}{x_2}", "\\frac{7}{3}"),
    ("x^2 - 7x + 3 = 0;\\ \\frac{1}{x_{1}} + \\frac{1}{x_{2}}", "\\frac{7}{3}"),
    ("3x^2 = 2x + 8;\\ x_1 + x_2", "\\frac{2}{3}"),                # sin ordenar
    ("x^2 + 6x + 9 = 0;\\ x_1 + x_2", "-6"),                       # raíz doble: cuenta dos veces
])
def test_valor_correcto(enunciado, respuesta):
    assert es_vieta(enunciado)
    assert ok(enunciado, respuesta)


@pytest.mark.parametrize("enunciado,respuesta", [
    ("4x^2 - 5x + 9 = 0;\\ x_1 + x_2", "-\\frac{5}{4}"),           # signo de −b/a
    ("4x^2 - 5x + 9 = 0;\\ x_1 \\cdot x_2", "\\frac{4}{9}"),       # c/a al revés
    ("3x^2 = 2x + 8;\\ x_1 \\cdot x_2", "\\frac{8}{3}"),           # sin pasar 8 al primer miembro
])
def test_valor_incorrecto_se_rechaza(enunciado, respuesta):
    assert not ok(enunciado, respuesta)


@pytest.mark.parametrize("enunciado,respuesta", [
    ("k x^2 - 6x + 1 = 0;\\ x_1 + x_2 = 3", "2"),
    ("k x^2 - 6x + 1 = 0;\\ x_1 + x_2 = 3", "k = 2"),
    ("x^2 + (2n - 4)x + 5 = 0;\\ x_1 + x_2 = 2", "1"),
    ("2x^2 - (n + 1)x + 3n - 5 = 0;\\ x_1 + x_2 = x_1 \\cdot x_2", "3"),
    ("x^2 - (n + 2)x + 4 = 0;\\ x_1^2 + x_2^2 = 17", "\\{-7, 3\\}"),   # dos valores del parámetro
    ("x^2 - (n + 2)x + 4 = 0;\\ x_1^2 + x_2^2 = 17", "n = 3, n = -7"),
])
def test_condicion_halla_el_parametro(enunciado, respuesta):
    assert ok(enunciado, respuesta), verificar_ejercicio({"enunciado": enunciado, "respuesta": respuesta}).motivo


def test_condicion_incompleta_o_valor_que_anula_a():
    assert not ok("x^2 - (n + 2)x + 4 = 0;\\ x_1^2 + x_2^2 = 17", "3")  # falta −7
    # (k − 2)x² …: el valor k = 2 anula a y no vale (la ecuación deja de ser cuadrática).
    v = analizar_vieta("(k - 2) x^2 + k x + 1 = 0;\\ x_1 \\cdot x_2 = 1")
    assert 2 not in v.soluciones and v.soluciones == (3,)


@pytest.mark.parametrize("enunciado,motivo", [
    ("x^2 - 9x + p = 0;\\ x_1 - x_2 = 3", "simétrico"),            # depende de cuál raíz es x₁
    ("x^3 - 2x + 1 = 0;\\ x_1 + x_2", "cuadrática"),
    ("x^2 + y = 0;\\ x_1 + x_2", "incógnita"),
    ("x^2 - 3x + 1 = 0;\\ x_1 + x_2 = 3", "parámetro"),            # condición sin nada que hallar
])
def test_no_admitidos(enunciado, motivo):
    r = verificar_ejercicio({"enunciado": enunciado, "respuesta": "1"})
    assert not r.ok and motivo in r.motivo, r.motivo


def test_regla_general_con_letras():
    assert verificar_cadena("a x^2 + b x + c = 0;\\ x_1 + x_2 \\implies x_1 + x_2 = -\\frac{b}{a}").ok
    assert verificar_cadena("a x^2 + b x + c = 0;\\ x_1 \\cdot x_2 \\implies x_1 \\cdot x_2 = \\frac{c}{a}").ok
    assert not verificar_cadena("a x^2 + b x + c = 0;\\ x_1 + x_2 \\implies x_1 + x_2 = \\frac{b}{a}").ok
    # Con letras y sin condición no es un ejercicio: la respuesta debe ser un número.
    assert not ok("x^2 - 5k x + k = 0;\\ x_1 \\cdot x_2", "3")


def test_cadena_de_pasos():
    base = "k x^2 - 6x + 1 = 0;\\ x_1 + x_2 = 3"
    assert verificar_cadena(f"{base} \\implies x_1 + x_2 = \\frac{{6}}{{k}} \\implies 3k = 6 \\implies k = 2").ok
    r = verificar_cadena(f"{base} \\implies 3k = 9")
    assert not r.ok and r.codigo == "enunciado_falso"
    # Un paso puede repetir la ecuación ordenada (con x sin subíndice).
    assert verificar_cadena("3x^2 = 2x + 8;\\ x_1 + x_2 \\implies 3x^2 - 2x - 8 = 0 \\implies x_1 + x_2 = \\frac{2}{3}").ok
    assert not verificar_cadena("3x^2 = 2x + 8;\\ x_1 + x_2 \\implies 3x^2 - 2x + 8 = 0").ok


def test_plantilla():
    r = verificar_ejercicio({"es_plantilla": True, "enunciado": "{a}x^2 + {b}x + {c} = 0;\\ x_1 \\cdot x_2",
                             "variables": {"a": [2, 3], "b": [1, -4], "c": [5, 7]}, "formula_respuesta": "{c}/{a}"})
    assert r.ok and r.combinaciones_totales == 8


def test_latex():
    assert validar_latex("x^2 - 7x + 3 = 0;\\ \\frac{1}{x_1} + \\frac{1}{x_2}").ok
    assert not validar_latex("x^2 - 7x + 3 = 0;\\ \\frac{1}{x_1 + x_2").ok


# ── Lectura del texto del libro ──────────────────────────────────────────────

@pytest.mark.parametrize("texto,esperada", [
    ("Calcula la suma de sus raíces.", "x_1 + x_2"),
    ("Halla el producto de las raíces de la ecuación.", "x_1 \\cdot x_2"),
    ("Encuentra k si la suma de las raíces de la ecuación es cuatro.", "x_1 + x_2 = 4"),
    ("Halla n si el producto de raíces es menos tres.", "x_1 \\cdot x_2 = -3"),
    ("Halla k para que la suma de raíces sea igual al producto de las mismas.", "x_1 + x_2 = x_1 \\cdot x_2"),
    ("Halla n si la suma de los cuadrados de las raíces es diecisiete.", "x_1^2 + x_2^2 = 17"),
    ("Resuelve la ecuación.", None),
    ("Halla las raíces de la ecuación.", None),
])
def test_pregunta_del_texto(texto, esperada):
    assert VI.pregunta(texto) == esperada


def test_item_desde_el_texto_y_notacion_del_modelo():
    item = AL.analizar("4x^2 - 5x + 9 = 0", "Calcula la suma de sus raíces.")
    assert item.tipo == "vieta" and item.respuesta == "\\frac{5}{4}"
    assert AL.titulo(item) == "Calcular la suma de raíces"
    otro = AL.analizar("x^2 - 7x + 3 = 0 ;\\quad M = x_{1} + x_{2} - x_{1} x_{2}")
    assert otro.respuesta == "4" and "x_1" in otro.katex
    # Sin pregunta sobre las raíces, una cuadrática se sigue resolviendo.
    assert AL.analizar("x^2 - 7x + 12 = 0", "Resuelve.").tipo == "ecuacion"


def test_voz_y_pistas_sin_notacion():
    item = AL.analizar("k x^2 - 6x + 1 = 0", "Encuentra k si la suma de raíces es tres.")
    voz = AL.locucion(item)
    assert "halla ka si la suma de raíces es 3" in voz
    assert validar_locucion(voz).ok and not validar_locucion(voz).avisos
    for p in AL.pistas(item) + AL.pistas(AL.analizar("4x^2 - 5x + 9 = 0", "Calcula la suma de sus raíces.")):
        assert not validar_locucion(p).avisos, p
    assert "equis uno por equis dos" in AL.voz_katex("x_1 x_2 = 3")


def test_niveles():
    basico = AL.analizar("4x^2 - 5x + 9 = 0", "Calcula la suma de sus raíces.")
    ordenar = AL.analizar("4x^2 = 5x - 9 + x^2", "Calcula el producto de sus raíces.")
    condicion = AL.analizar("k x^2 - 6x + 1 = 0", "Encuentra k si la suma de raíces es tres.")
    dos = AL.analizar("x^2 - (n + 2)x + 4 = 0", "Halla n si la suma de los cuadrados de las raíces es diecisiete.")
    assert AL.dificultad(basico) == "Básico"
    assert AL.dificultad(ordenar) == "Básico" and AL.puntaje(ordenar) > AL.puntaje(basico)
    assert AL.dificultad(condicion) == "Intermedio"
    assert AL.dificultad(dos) == "Avanzado"


def test_variante_y_plantilla():
    item = AL.analizar("4x^2 - 5x + 9 = 0", "Calcula la suma de sus raíces.")
    v = AL.variante(item, 1)
    assert v.tipo == "vieta" and v.katex != item.katex and v.katex.endswith("x_1 + x_2")
    p = AL.plantilla(item)
    assert p is not None and set(p.variables) == {"a", "b", "c"} and "{" in p.formula
    assert verificar_ejercicio({"es_plantilla": True, "enunciado": p.enunciado, "formula_respuesta": p.formula,
                                "variables": p.variables}).ok
    # El producto no depende de b: una plantilla con el hueco sólo en b no enseña nada.
    q = AL.plantilla(AL.analizar("2x^2 + 7x + 4 = 0", "Calcula el producto de sus raíces."))
    assert q is None or "{" in q.formula
    # Condición: la respuesta (el parámetro) no se guarda como plantilla.
    assert AL.plantilla(AL.analizar("k x^2 - 6x + 1 = 0", "Encuentra k si la suma de raíces es tres.")) is None


@pytest.mark.parametrize("katex,texto,final", [
    ("4x^2 - 5x + 9 = 0", "Calcula la suma de sus raíces.", "x_1 + x_2 = \\frac{5}{4}"),
    ("3x^2 = 2x + 8", "Calcula el producto de sus raíces.", "x_1 \\cdot x_2 = - \\frac{8}{3}"),
    ("x^2 - 7x + 3 = 0;\\ M = x_1 + x_2 - x_1 x_2", None, "M = 4"),
    ("k x^2 - 6x + 1 = 0", "Encuentra k si la suma de raíces es tres.", "k = 2"),
    ("x^2 - (n + 2)x + 4 = 0", "Halla n si la suma de los cuadrados de las raíces es diecisiete.",
     "\\left(n - 3\\right) \\left(n + 7\\right) = 0"),
])
def test_pasos_escritos_por_el_sistema(katex, texto, final):
    item = AL.analizar(katex, texto)
    pasos = AL.pasos_generados(item)
    assert pasos and pasos[-1][0] == final, pasos
    assert verificar_cadena(" \\implies ".join([item.katex] + [f for f, _ in pasos])).ok
    assert all(len(e) <= 90 for _, e in pasos)


def test_pasos_del_libro_si_cuadran():
    piezas = [("k x^2 - 6x + 1 = 0", None), ("x_1 + x_2 = \\frac{6}{k} = 3", "Se aplica la suma."),
              ("6 = 3k", "Se despeja."), ("k = 2", "Se divide.")]
    cad = AL.cadena(piezas, "Encuentra k si la suma de raíces es tres.")
    assert [f for f, _ in cad.pasos] == ["x_1 + x_2 = \\frac{6}{k} = 3", "6 = 3k", "k = 2"] and not cad.motivos
    # Un paso mal leído («6 = 4k»): se descartan los del libro y los escribe el sistema.
    malos = piezas[:2] + [("6 = 4k", "Se despeja."), ("k = 2", "Se divide.")]
    cad = AL.cadena(malos, "Encuentra k si la suma de raíces es tres.")
    assert cad.motivos and "escritos por el sistema" in cad.motivos[0] and cad.pasos[-1][0] == "k = 2"


# ── Capítulo completo ────────────────────────────────────────────────────────

def bloque(tipo, texto=None, katex=None, pasos=()):
    return {"tipo": tipo, "texto": texto, "katex": katex,
            "pasos": [{"katex": k, "explicacion": e} for k, e in pasos], "respuesta": None,
            "nivel": None, "parafraseado": False, "alternativas_omitidas": False, "grafico": None}


def paginas_vieta(modelo: bool = False) -> list[dict]:
    """`modelo`: como lo lee la IA (x_{1}, \\dfrac, la fórmula del ejercicio en el texto)."""
    def k(t: str) -> str:
        return t.replace("x_1", "x_{1}").replace("x_2", "x_{2}").replace("\\frac", "\\dfrac") if modelo else t
    ejercicios = [("Calcula la suma de sus raíces.", "x^2 + 5x + 2 = 0"),
                  ("Calcula el producto de sus raíces.", "3x^2 - 2x + 9 = 0"),
                  ("Calcula la suma de sus raíces.", "2x^2 + 7x - 3 = 0"),
                  ("Calcula el producto de sus raíces.", "5x^2 + x = 2x^2 - x + 4"),
                  ("Calcula la suma de sus raíces.", "4x^2 = 3x + 6"),
                  ("Encuentra el valor de k si el producto de las raíces es dos.", "x^2 - 4k x + k = 0"),
                  ("Encuentra el valor de n si la suma de las raíces es cuatro.", "(n + 1)x^2 - 8x + 3 = 0"),
                  ("Halla n si la suma de los cuadrados de las raíces es diecisiete.", "x^2 - (n + 2)x + 4 = 0"),
                  ("Halla p si la diferencia de raíces es dos.", "x^2 - 8x + p = 0;\\ x_1 - x_2 = 2")]
    return [{"pagina": 30, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "Ecuación cuadrática"),
        bloque("regla", "Suma de raíces: es igual a menos b entre a.", k("x_1 + x_2 = -\\frac{b}{a}")),
        bloque("regla", "Producto de raíces: es igual a c entre a.", k("x_1 \\cdot x_2 = \\frac{c}{a}")),
    ]}, {"pagina": 31, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("ejemplo_resuelto", "Halla la suma de raíces.", "4x^2 - 5x + 9 = 0",
               pasos=[(k("x_1 + x_2 = -\\frac{-5}{4}"), "Se aplica la fórmula."),
                      (k("x_1 + x_2 = \\frac{5}{4}"), "Se simplifica.")]),
        bloque("ejemplo_resuelto", "Halla M.", k("x^2 - 7x + 3 = 0;\\ M = x_1 + x_2 - x_1 x_2"),
               pasos=[(k("x_1 + x_2 = 7"), "Suma."), (k("x_1 x_2 = 3"), "Producto."), ("M = 7 - 3 = 4", "Se resta.")]),
        bloque("ejemplo_resuelto", "Calcula k si la suma de raíces es tres.", "k x^2 - 6x + 1 = 0",
               pasos=[(k("x_1 + x_2 = \\frac{6}{k} = 3"), "Se aplica la suma."), ("6 = 3k", "Se despeja."),
                      ("k = 2", "Se divide.")]),
    ]}, {"pagina": 32, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", f"{t.rstrip('.')}: ${k(f)}$" if modelo else t, None if modelo else f) for t, f in ejercicios
    ]}]


@pytest.mark.parametrize("modelo", [False, True])
def test_capitulo_de_raices_es_importable(modelo):
    paginas = paginas_vieta(modelo)
    b = armar_capitulo(paginas, DatosCapitulo(numero=17), cargar_catalogo(CATALOGO), POLITICA)
    r = b.resumen
    assert r["metodos"] == 2 and r["procedimientos"] >= 3 and r["ejercicios"] >= 9, r
    assert set(r["ejercicios_por_nivel"]) == {"Básico", "Intermedio", "Avanzado"}, r
    assert r["plantillas"] >= 3, r
    errores = [h for h in b.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    assert not errores, errores
    avisos_voz = [h for h in b.informe["hallazgos"] if h["codigo"] == "notacion_en_locucion"]
    assert not avisos_voz, avisos_voz
    P = b.paquete
    assert [m["formula_katex"].split("\\implies")[1].strip() for m in P["metodos"]] == [
        "x_1 + x_2 = -\\frac{b}{a}", "x_1 \\cdot x_2 = \\frac{c}{a}"]
    assert any(set(e.get("variables") or {}) == {"a", "b", "c"} for e in P["ejercicios"] if e["es_plantilla"])
    libro = {AL._compacto(VI.normalizar(f)) for _t, f in [(None, b_["katex"] or "") for p in paginas for b_ in p["bloques"]]}
    for e in P["ejercicios"]:
        assert es_vieta(e["enunciado_katex"])
        assert AL._compacto(e["enunciado_katex"]) not in libro  # anti-plagio: sólo moldes
        if not e["es_plantilla"]:
            assert verificar_ejercicio({"enunciado": e["enunciado_katex"], "respuesta": e["respuesta_correcta"]}).ok
    titulos = [p["titulo"] for p in P["procedimientos"]]
    assert any("parámetro" in t for t in titulos) and any("suma de raíces" in t for t in titulos), titulos
    for p in P["procedimientos"]:
        assert AL._compacto(p["ahora_tu"]["enunciado_katex"]) not in libro
        assert all(not paso["titulo"].startswith("Paso ") for paso in p["pasos"])
    # «x₁ − x₂» (no simétrico) queda fuera y lo explica.
    assert any("simétrico" in d["motivo"] for d in b.descartes)
