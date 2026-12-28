"""T32 · Intervalos (cap. «Intervalos»).

Notación peruana (`\\langle a; b]`) y la habitual (`]a; b]`, `(a, b]`). El enunciado
junta datos y lo pedido con «;\\ »: una desigualdad, conjuntos con nombre y una
operación, una pertenencia y una expresión (sus valores), o un máximo/mínimo
(`\\max_{\\mathbb{Z}}`). Los pasos del libro se usan si TODOS se comprueban; si
no, los escribe el sistema. Ejemplos genéricos, no del libro.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica
from extraccion import algebra as AL
from extraccion import intervalo as IN
from extraccion.capitulo import DatosCapitulo, armar_capitulo
from verificador.intervalo import analizar_intervalo, es_intervalo, formatear, piezas
from verificador.latex import validar_latex
from verificador.verificar import verificar_cadena, verificar_ejercicio

CATALOGO = Path(__file__).resolve().parents[1] / "demo-catalogo-sintetico.json"
POLITICA = Politica(aislamiento=False)


def ok(enunciado: str, respuesta: str) -> bool:
    return verificar_ejercicio({"enunciado": enunciado, "respuesta": respuesta}).ok


# ── Verificador ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("enunciado,respuesta", [
    ("-4 < x \\le 1", "\\langle -4; 1]"),
    ("-4 < x \\le 1", "]-4; 1]"),
    ("-4 < x \\le 1", "(-4, 1]"),
    ("-4 < x \\le 1", "x \\in \\left]-4; 1\\right]"),
    ("1 < 2x - 1 \\le 7", "\\langle 1; 4]"),
    ("P = [-3; 4\\rangle;\\ Q = \\langle 1; 9];\\ P \\cup Q", "[-3; 9]"),
    ("P = [-3; 4\\rangle;\\ Q = \\langle 1; 9];\\ P \\cap Q", "\\langle 1; 4\\rangle"),
    ("P = [-3; 4\\rangle;\\ Q = \\langle 1; 9];\\ P - Q", "[-3; 1]"),
    ("P = \\langle 0; 12\\rangle;\\ Q = [3; 6];\\ P - Q", "\\langle 0; 3\\rangle \\cup \\langle 6; 12\\rangle"),
    ("P = [0; 10],\\ Q = [4; 14],\\ R = \\langle 7; 20\\rangle;\\ (P \\cap Q) - R", "[4; 7]"),
    ("x \\in [-2; 3\\rangle;\\ 2x + 1", "[-3; 7\\rangle"),
    ("x \\in [-2; 3\\rangle;\\ -2x + 1", "\\langle -5; 5]"),             # el sentido cambia
    ("x \\in [2; 5];\\ \\frac{x - 20}{x - 6}", "[\\frac{9}{2}; 15]"),
    ("x \\in \\langle 2; 7\\rangle;\\ \\max_{\\mathbb{Z}}(x)", "6"),
    ("x \\in \\langle 2; 7];\\ \\min_{\\mathbb{Z}}(x)", "3"),
    ("x + 4 \\ge 0;\\ \\min_{\\mathbb{Z}}(x + 6)", "2"),
    ("(x + 2) \\in [1; 9];\\ \\max(x)", "7"),
    ("x \\in [-9; -2\\rangle \\cup \\langle 3; 10];\\ \\max_{\\mathbb{Z}^{-}}(x) + \\min_{\\mathbb{Z}^{+}}(x)", "1"),
    ("2 < x < 27;\\ x \\in \\langle m; n\\rangle;\\ n^{1/3} + m", "5"),     # extremos con letras
])
def test_valor_correcto(enunciado, respuesta):
    assert es_intervalo(enunciado)
    assert ok(enunciado, respuesta), enunciado


@pytest.mark.parametrize("enunciado,respuesta", [
    ("-4 < x \\le 1", "[-4; 1]"),                                       # extremo abierto
    ("-4 < x \\le 1", "\\langle -4; 1\\rangle"),
    ("P = [-3; 4\\rangle;\\ Q = \\langle 1; 9];\\ P - Q", "[-3; 1\\rangle"),
    ("x \\in [-2; 3\\rangle;\\ -2x + 1", "[-3; 7\\rangle"),              # sin cambiar el sentido
    ("x \\in \\langle 2; 7\\rangle;\\ \\max_{\\mathbb{Z}}(x)", "7"),      # 7 no está incluido
    ("(x + 2) \\in [1; 9];\\ \\max(x)", "9"),
])
def test_valor_incorrecto_se_rechaza(enunciado, respuesta):
    assert not ok(enunciado, respuesta)


@pytest.mark.parametrize("enunciado", [
    "x \\in \\langle 2; 7\\rangle;\\ \\max(x)",          # extremo abierto: no hay máximo
    "x \\ge 2;\\ \\max_{\\mathbb{Z}}(x)",                 # no acotado
    "x \\in [1; 9];\\ \\frac{1}{x - 4}",                 # no definida en el intervalo
])
def test_sin_respuesta_se_explica(enunciado):
    with pytest.raises(Exception):
        analizar_intervalo(enunciado)


def test_deteccion_y_piezas():
    for t in ("x > 3", "2x + 1 = 5", "(2; 3)", "a+b=3;\\ a b=2;\\ a^{2}+b^{2}", "x_1 + x_2"):
        assert not es_intervalo(t), t
    assert es_intervalo("2 < 2x + 1 < 5") and es_intervalo("[3; +\\infty\\rangle")
    assert piezas("P = [-3; 4\\rangle,\\ Q = \\langle 1; 9];\\ P \\cup Q")[-1] == "P ∪ Q"
    assert len(piezas("P = [-3; 4\\rangle ;\\quad Q = \\langle 1; 9] ;\\quad P \\cup Q")) == 3  # como lo escribe el modelo


def test_formato_del_libro():
    assert formatear(analizar_intervalo("x \\ge 3")) == "[3; +\\infty\\rangle"
    assert formatear(analizar_intervalo("P = \\langle 0; 12\\rangle;\\ Q = [3; 6];\\ P - Q")) == \
        "\\langle 0; 3\\rangle \\cup \\langle 6; 12\\rangle"


def test_cadena_de_pasos():
    base = "x \\in [-2; 3\\rangle;\\ 2x + 1"
    assert verificar_cadena(f"{base} \\implies -2 \\le x < 3 \\implies -4 \\le 2x < 6 \\implies -3 \\le 2x + 1 < 7").ok
    assert not verificar_cadena(f"{base} \\implies -4 \\le 2x < 6 \\implies -3 \\le 2x + 1 < 8").ok
    ops = "P = [-3; 4\\rangle;\\ Q = \\langle 1; 9];\\ (P \\cup Q) - (P \\cap Q)"
    assert verificar_cadena(f"{ops} \\implies P \\cap Q = \\langle 1; 4\\rangle "
                            "\\implies (P \\cup Q) - (P \\cap Q) = [-3; 1] \\cup [4; 9]").ok


def test_regla_con_letras():
    assert verificar_cadena("a < x \\le b \\implies x \\in \\langle a; b]").ok
    assert verificar_cadena("x < a \\implies x \\in \\langle -\\infty; a\\rangle").ok
    assert not verificar_cadena("a < x \\le b \\implies x \\in [a; b]").ok
    assert not verificar_cadena("x > a \\implies x \\in [a; +\\infty\\rangle").ok


def test_latex():
    for t in ("x \\in [-9; -2\\rangle \\cup \\langle 3; 10];\\ \\max_{\\mathbb{Z}^{-}}(x) + \\min_{\\mathbb{Z}^{+}}(x)",
              "P = \\left]-5; 0\\right],\\ Q = [-2; 6];\\ (P \\cup Q) - (P \\cap Q)", "\\langle -2; 7]"):
        assert validar_latex(t).ok, t
    assert not validar_latex("\\text{máx. entero} = -5").ok   # las palabras van a la voz


# ── Ingesta ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("katex,texto,esperado", [
    ("x \\in \\langle 2; 7\\rangle", "Calcula el máximo valor entero de x.", "x \\in \\langle 2; 7\\rangle;\\ \\max_{\\mathbb{Z}}(x)"),
    ("x + 4 \\ge 0;\\ x + 6", "Si x más cuatro es mayor o igual que cero, calcula el mínimo valor entero de x más seis.",
     "x + 4 \\ge 0;\\ \\min_{\\mathbb{Z}}(x + 6)"),
    ("x \\in [-9; -2\\rangle \\cup \\langle 3; 10]",
     "Calcula la suma del máximo valor entero negativo con el mínimo valor entero positivo.",
     "x \\in [-9; -2\\rangle \\cup \\langle 3; 10];\\ \\max_{\\mathbb{Z}^{-}}(x) + \\min_{\\mathbb{Z}^{+}}(x)"),
    ("P = \\left]-3; 4\\right[,\\ Q = [1; 9];\\ P \\cap Q", "Halla P intersección Q.",
     "P = \\langle -3; 4\\rangle;\\ Q = [1; 9];\\ P \\cap Q"),
])
def test_armar_lee_la_pregunta_del_texto(katex, texto, esperado):
    assert IN.armar(katex, texto) == esperado


def test_verdadero_o_falso_no_entra():
    assert IN.armar("\\langle a; b\\rangle = \\{x \\in \\mathbb{R} / a < x < b\\}", "Marca verdadero o falso.") is None
    with pytest.raises(AL.NoAlgebraico, match="verdadero o falso"):
        AL.analizar("\\langle a; b\\rangle = \\{x \\in \\mathbb{R} / a < x < b\\}", "Marca verdadero o falso.")


def test_item_titulo_voz_y_pistas():
    it = AL.analizar("x \\in [-2; 3\\rangle;\\ 2x + 1")
    assert it.tipo == "intervalo" and it.respuesta == "[-3; 7\\rangle"
    assert AL.titulo(it) == "Hallar el intervalo de una expresión"
    voz = AL.locucion(it)
    assert "cerrado en menos 2 y abierto en 3" in voz and "\\" not in voz
    assert len(AL.pistas(it)) == 3 and not any("\\" in p or "<" in p for p in AL.pistas(it))
    assert "unión" in AL.titulo(AL.analizar("P = [-3; 4\\rangle;\\ Q = \\langle 1; 9];\\ P \\cup Q"))


def test_niveles():
    basico = AL.analizar("-4 < x \\le 1")
    medio = AL.analizar("x \\in [-2; 3\\rangle;\\ 2x + 1")
    alto = AL.analizar("x \\in [2; 5];\\ \\frac{x - 20}{x - 6}")
    assert AL.puntaje(basico) < AL.puntaje(medio) < AL.puntaje(alto)


@pytest.mark.parametrize("katex,ultimo", [
    ("-4 < x \\le 1", "x \\in \\langle -4; 1]"),
    ("1 < 2x - 1 \\le 7", "x \\in \\langle 1; 4]"),
    ("x \\in [-2; 3\\rangle;\\ -2x + 1", "-2 x + 1 \\in \\langle -5; 5]"),
    ("P = [-3; 4\\rangle;\\ Q = \\langle 1; 9];\\ (P \\cup Q) - (P \\cap Q)", "(P \\cup Q) - (P \\cap Q) = [-3; 1] \\cup [4; 9]"),
    ("(x + 2) \\in [1; 9];\\ \\max(x)", "\\max(x) = 7"),
    ("2 < x < 27;\\ x \\in \\langle m; n\\rangle;\\ n^{1/3} + m", "27^{1/3} + 2 = 5"),
])
def test_pasos_escritos_por_el_sistema(katex, ultimo):
    it = AL.analizar(katex)
    pasos = AL.pasos_generados(it)
    assert pasos, katex
    assert pasos[-1][0].replace(" ", "") == ultimo.replace(" ", "")
    assert verificar_cadena(" \\implies ".join([it.katex] + [f for f, _ in pasos])).ok


def test_pasos_del_libro_si_cuadran():
    piezas_ = [("P = [-3; 4\\rangle,\\ Q = \\langle 1; 9];\\ P \\cup Q", None), ("P \\cup Q = [-3; 9]", "En la recta.")]
    cad = AL.cadena(piezas_, "Halla P unión Q.")
    assert [f for f, _ in cad.pasos] == ["P \\cup Q = [-3; 9]"] and not cad.motivos
    # Con texto en la fórmula («\text{…}») o un paso falso, los escribe el sistema.
    cad = AL.cadena([piezas_[0], ("P \\cup Q = [-3; 8]", "Mal.")], "Halla P unión Q.")
    assert cad.motivos and cad.pasos[-1][0].endswith("[-3; 9]")


def test_variante_y_plantillas():
    it = AL.analizar("P = [-3; 4\\rangle;\\ Q = \\langle 1; 9];\\ P - Q")
    v = AL.variante(it, 1)
    assert v is not None and AL._compacto(v.katex) != AL._compacto(it.katex) and ok(v.katex, v.respuesta)
    # Sólo las preguntas con número como respuesta son plantillas (la app guarda una fórmula).
    assert AL.plantilla(it) is None
    p = AL.plantilla(AL.analizar("(x + 2) \\in [1; 9];\\ \\max(x)"))
    assert p is not None and set(p.variables) == {"a", "b", "c"} and p.formula == "{c} - {a}"
    p = AL.plantilla(AL.analizar("x + 4 \\ge 0;\\ \\min_{\\mathbb{Z}}(x + 6)"))
    assert p is not None and p.formula == "{b} - {a}"
    r = verificar_ejercicio({"es_plantilla": True, "enunciado": p.enunciado, "formula_respuesta": p.formula,
                             "variables": p.variables})
    assert r.ok, r.motivo


# ── Capítulo completo ────────────────────────────────────────────────────────

def bloque(tipo, texto=None, katex=None, pasos=()):
    return {"tipo": tipo, "texto": texto, "katex": katex,
            "pasos": [{"katex": k, "explicacion": e} for k, e in pasos], "respuesta": None,
            "nivel": None, "parafraseado": False, "alternativas_omitidas": False, "grafico": None}


def paginas_intervalos(modelo: bool = False) -> list[dict]:
    """`modelo`: como lo lee la IA (\\left] \\right[, \\lbrace, «;\\quad», la fórmula en el texto)."""
    def k(t: str) -> str:
        if not modelo:
            return t
        return (t.replace("\\langle", "\\left]").replace("\\rangle", "\\right[").replace("\\{", "\\lbrace ")
                .replace("\\}", " \\rbrace").replace(";\\ ", " ;\\quad "))
    ejercicios = [("Grafica en la recta numérica.", "-3 < x < 4"), ("Grafica en la recta numérica.", "1 \\le x < 6"),
                  ("Grafica en la recta numérica.", "-5 \\le x \\le 0"), ("Grafica en la recta numérica.", "2 < x \\le 9"),
                  ("Halla P intersección Q.", "P = \\langle -6; 5\\rangle,\\ Q = [-2; 8];\\ P \\cap Q"),
                  ("Halla P menos Q.", "P = [-5; 6\\rangle,\\ Q = \\langle 1; 10\\rangle;\\ P - Q"),
                  ("Halla.", "P = [0; 10],\\ Q = [4; 14],\\ R = \\langle 7; 20\\rangle;\\ (P \\cap Q) - R"),
                  ("¿A qué intervalo pertenece dos x más uno?", "x \\in [-2; 3\\rangle;\\ 2x + 1"),
                  ("Calcula el valor que puede tomar la expresión.", "x \\in [2; 5];\\ \\frac{x - 20}{x - 6}"),
                  ("Calcula el máximo valor entero de x.", "x \\in \\langle 2; 7\\rangle"),
                  ("Si x más dos pertenece al intervalo, calcula el máximo valor de x.", "(x + 2) \\in [1; 9]"),
                  ("Si x más cuatro es mayor o igual que cero, calcula el mínimo valor entero de x más seis.",
                   "x + 4 \\ge 0;\\ x + 6"),
                  ("Marca verdadero o falso.", "\\langle a; b\\rangle = \\{x \\in \\mathbb{R} / a < x < b\\}")]
    definiciones = [("Intervalo abierto: no incluye los extremos.", "\\langle a; b \\rangle = \\{x \\in \\mathbb{R} / a < x < b\\}"),
                    ("Intervalo cerrado: incluye los extremos.", "[a; b] = \\{x \\in \\mathbb{R} / a \\le x \\le b\\}"),
                    ("Intervalo infinito hasta a, sin incluir a.", "\\langle -\\infty; a\\rangle = \\{x \\in \\mathbb{R} / x < a\\}")]
    return [{"pagina": 53, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "Intervalos"),
        bloque("definicion", "Los intervalos son conjuntos de números de la recta real."),
        *[bloque("definicion", t, k(f)) for t, f in definiciones],
    ]}, {"pagina": 54, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("ejemplo_resuelto", "Expresa mediante intervalos.", "-1 \\le x < 8", pasos=[(k("x \\in [-1; 8\\rangle"), "En la recta.")]),
        bloque("ejemplo_resuelto", "Halla P unión Q.", k("P = \\langle -4; 1],\\ Q = [-1; 7];\\ P \\cup Q"),
               pasos=[(k("P \\cup Q = \\langle -4; 7]"), "Lo cubierto por alguno.")]),
        bloque("ejemplo_resuelto", "Calcula la suma del máximo valor entero negativo con el mínimo valor entero positivo.",
               k("x \\in [-9; -2\\rangle \\cup \\langle 3; 10]"),
               pasos=[("\\text{máx. entero negativo} = -3", "Menos dos no está."), ("-3 + 4 = 1", "Se suman.")]),
    ]}, {"pagina": 55, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", f"{t.rstrip('.?')}: ${k(f)}$" if modelo else t, None if modelo else f) for t, f in ejercicios
    ]}]


@pytest.mark.parametrize("modelo", [False, True])
def test_capitulo_de_intervalos_es_importable(modelo):
    paginas = paginas_intervalos(modelo)
    b = armar_capitulo(paginas, DatosCapitulo(numero=19), cargar_catalogo(CATALOGO), POLITICA)
    r = b.resumen
    assert r["metodos"] == 3 and r["procedimientos"] >= 3 and r["ejercicios"] >= 9, r
    assert r["procedimientos"] == r["procedimientos_con_ahora_tu"], r
    assert set(r["ejercicios_por_nivel"]) == {"Básico", "Intermedio", "Avanzado"}, r
    assert r["plantillas"] >= 3, r
    errores = [h for h in b.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    assert not errores, errores
    assert not [h for h in b.informe["hallazgos"] if h["codigo"] == "notacion_en_locucion"]
    P = b.paquete
    assert [m["formula_katex"] for m in P["metodos"]] == [
        "a < x < b \\implies x \\in \\langle a; b\\rangle", "a \\le x \\le b \\implies x \\in [a; b]",
        "x < a \\implies x \\in \\langle -\\infty; a\\rangle"]
    assert any(set(e.get("variables") or {}) == {"a", "b", "c"} for e in P["ejercicios"] if e["es_plantilla"])
    libro = {AL._compacto(IN.canonico(b_["katex"])) for p in paginas_intervalos(False) for b_ in p["bloques"]
             if b_["katex"] and IN.es_tema(b_["katex"], None)}
    for e in P["ejercicios"]:
        assert AL._compacto(e["enunciado_katex"]) not in libro  # anti-plagio: sólo moldes
        if not e["es_plantilla"]:
            assert ok(e["enunciado_katex"], e["respuesta_correcta"]), e
    for p in P["procedimientos"]:
        assert AL._compacto(p["ahora_tu"]["enunciado_katex"]) not in libro
        assert all(not paso["titulo"].startswith("Paso ") for paso in p["pasos"])
        assert all("\\" not in paso["locucion_avatar"] for paso in p["pasos"])
    assert any("verdadero o falso" in d["motivo"] for d in b.descartes)
