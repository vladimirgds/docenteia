"""T27 — Álgebra en «Subir libro» (capítulos 5–21 del libro de 1.º).

Expresiones con letras (reducir, productos notables, factorizar), ecuaciones e
inecuaciones de primer grado, ecuaciones cuadráticas, términos semejantes y
capítulos de teoría. Todo lo que sale de `extraccion.algebra` lo acepta antes
el verificador del contrato; aquí se comprueba, además, la forma (títulos, voz,
variantes que conservan el tipo de ejercicio) y el ensamblado de un capítulo.

Los enunciados de estas pruebas son ejercicios genéricos escritos para la
prueba (no se copian del libro).
"""

from __future__ import annotations

import itertools
import re
from pathlib import Path

import pytest
import sympy as sp

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica
from extraccion import algebra as AL
from extraccion.capitulo import DatosCapitulo, armar_capitulo
from verificador.verificar import verificar_cadena, verificar_ejercicio

CATALOGO = Path(__file__).resolve().parents[1] / "demo-catalogo-sintetico.json"
POLITICA = Politica(aislamiento=False)


def bloque(tipo, texto=None, katex=None, pasos=(), respuesta=None, alternativas=False):
    return {"tipo": tipo, "texto": texto, "katex": katex,
            "pasos": [{"katex": k, "explicacion": e} for k, e in pasos], "respuesta": respuesta,
            "nivel": None, "parafraseado": False, "alternativas_omitidas": alternativas, "grafico": None}


def _instancias(p):
    nombres = list(p.variables)
    for combinacion in itertools.product(*(p.variables[n] for n in nombres)):
        texto = p.enunciado
        for n, v in zip(nombres, combinacion):
            texto = texto.replace("{" + n + "}", str(v))
        yield texto


# ── Lectura y respuesta ──────────────────────────────────────────────────────

@pytest.mark.parametrize("katex,instruccion,respuesta", [
    ("4y + 6y - 3y", None, "7 y"),
    ("(x+7)^{2}", None, "x^{2} + 14 x + 49"),
    ("P = (x+2)^{2} - x(x+4)", None, "4"),
    ("(2x^{2}y)(-3x^{4}y^{3})", None, "- 6 x^{6} y^{4}"),
    ("x^{2}+9x+20", "Factoriza:", "\\left(x + 4\\right)\\left(x + 5\\right)"),
    ("6(x-2)=4(x+1)", None, "8"),
    ("x^{2}-x-20=0", None, "\\{-4, 5\\}"),
    ("2(x+3) - (x+1) > 9", None, "x > 4"),
    ("k + 5 = 12", None, "7"),  # la incógnita se escribe con x para el verificador
])
def test_analiza_y_calcula(katex, instruccion, respuesta):
    item = AL.analizar(katex, instruccion)
    assert item.respuesta.replace(" ", "") == respuesta.replace(" ", "")
    assert verificar_ejercicio({"enunciado": item.katex, "respuesta": item.respuesta}).ok


@pytest.mark.parametrize("katex,motivo", [
    # T29: los sistemas lineales 2×2 ya se leen; uno no lineal sigue sin admitirse.
    ("\\begin{cases} xy=12 \\\\ x+y=7 \\end{cases}", "primer grado"),
    ("p+q=9, pq=14", "condiciones"),
    ("5x^{m} + 2x^{4} \\equiv 7x^{4}", "≡"),
    ("A = [-2; 5\\rangle", "intervalo"),
    ("x + 1 = x + 1", "ninguna o todas"),
])
def test_lo_no_admitido_se_explica(katex, motivo):
    with pytest.raises(AL.NoAlgebraico, match=re.escape(motivo) if motivo != "≡" else "≡"):
        AL.analizar(katex)


def test_letras_pegadas_se_separan():
    assert AL.separar_letras("3ab + \\frac{2}{5}xy") == "3a b + \\frac{2}{5}x y"


def test_voz_lee_el_enunciado_sin_simplificarlo():
    item = AL.analizar("4y + 6y - 3y")
    voz = AL.locucion(item)
    assert "4 ye más 6 ye menos 3 ye" in voz and "7" not in voz  # no revela la respuesta
    assert not re.search(r"[\\{}^]", voz)
    frac = AL.locucion(AL.analizar("\\frac{x+1}{3} = 2"))
    assert "la fracción equis más 1, entre 3," in frac


@pytest.mark.parametrize("katex,instruccion,titulo", [
    ("4y + 6y - 3y", None, "Reducir términos semejantes"),
    ("(x+7)^{2}", None, "Desarrollar un binomio al cuadrado"),
    ("(x+2)(x-6)", None, "Multiplicar polinomios"),
    ("-3x^{2}(2x^{3}-5x)", None, "Multiplicar un monomio por un polinomio"),
    ("x^{2}-49", "Factoriza", "Factorizar una diferencia de cuadrados"),
    ("x^{2}+9x+20", "Factoriza", "Factorizar un trinomio por aspa simple"),
    ("9x^{2}+12x+4", "Factoriza", "Factorizar un trinomio cuadrado perfecto"),
    ("6x^{3}-9x^{2}", "Factoriza", "Factorizar por factor común"),
    ("pq+3p+2q+6", "Factoriza", "Factorizar por agrupación de términos"),
    ("\\frac{x}{3}+1=4", None, "Resolver una ecuación con fracciones"),
    ("x^{2}-x-20=0", None, "Resolver una ecuación cuadrática"),
    ("2x-1<7", None, "Resolver una inecuación de primer grado"),
])
def test_titulos_por_la_forma(katex, instruccion, titulo):
    assert AL.titulo(AL.analizar(katex, instruccion)) == titulo


def test_respuesta_factorizada_legible():
    assert AL.analizar("3px+6qx-9rx", "Factoriza").respuesta == "3 x\\left(p + 2 q - 3 r\\right)"
    assert AL.analizar("10xy+4y-15x-6", "Factoriza").respuesta == "\\left(2 y - 3\\right)\\left(5 x + 2\\right)"


# ── Anti-plagio: plantillas y variantes ──────────────────────────────────────

@pytest.mark.parametrize("katex", ["4y + 6y - 3y", "(x+7)^{2}", "6(x-2)=4(x+1)",
                                   "\\frac{x+4}{3}-\\frac{x-2}{2}=1", "x+5=12", "3x-2=10"])
def test_plantilla_sin_valores_del_molde_y_verificada(katex):
    item = AL.analizar(katex)
    p = AL.plantilla(item)
    assert p is not None, katex
    for texto in _instancias(p):
        assert AL._compacto(AL.preparar(texto)) != AL._compacto(item.katex)
    r = verificar_ejercicio({"es_plantilla": True, "enunciado": p.enunciado, "formula_respuesta": p.formula,
                             "variables": p.variables})
    assert r.ok, r.motivo


# ── Plantillas que la app pueda guardar (lib/docente/validador.ts) ───────────

def test_formula_plana_para_la_app():
    assert AL.formula_plana("\\frac{{b}}{3} + \\frac{{a}}{3}") == "({b})/(3) + ({a})/(3)"
    assert AL.formula_plana("x^{2} \\left({c} + {b}\\right)") == "x^{2} ({c} + {b})"
    assert AL.formula_plana("\\frac{\\frac{{a}}{2}}{3}") == "(({a})/(2))/(3)"


@pytest.mark.parametrize("formula,apta", [("({b})/(3)", True), ("x^{2} ({c} + {b})", True), ("x > {a}", False),
                                          ("\\{-{a}, {b}\\}", False), ("(sqrt({a}) m - 7 n)", False),
                                          ("\\left(\\sqrt{{a}} m\\right)", False)])
def test_apta_para_la_app(formula, apta):
    assert AL.apta_para_la_app(formula) is apta


@pytest.mark.parametrize("katex,instruccion", [("2(x+3) - (x+1) > 9", None), ("x^{2}-5x+6=0", None),
                                               ("4m^{2}-49n^{2}", "Factoriza")])
def test_sin_plantilla_si_la_app_no_puede_guardar_la_respuesta(katex, instruccion):
    """Intervalos, conjuntos de soluciones y raíces: la app no los evalúa como
    respuesta de plantilla; el ítem queda como variante concreta."""
    item = AL.analizar(katex, instruccion)
    assert AL.plantilla(item) is None
    assert AL.variante(item, 2, instruccion) is not None


def test_formulas_de_plantilla_en_notacion_plana():
    for katex in ["\\frac{x+4}{3}-\\frac{x-2}{2}=1", "3x-2=10", "(x+7)^{2}"]:
        f = AL.plantilla(AL.analizar(katex)).formula
        assert "\\" not in f and AL.apta_para_la_app(f), f


def test_plantilla_de_ecuacion_lineal_con_solucion_entera():
    p = AL.plantilla(AL.analizar("3x-2=10"))
    for texto in _instancias(p):
        x = next(iter(AL.analizar(texto).valor))
        assert x.is_integer, texto


@pytest.mark.parametrize("katex,forma", [
    ("x^{2}-49", "Factorizar una diferencia de cuadrados"),
    ("x^{2}+9x+20", "Factorizar un trinomio por aspa simple"),
    ("9x^{2}+12x+4", "Factorizar un trinomio cuadrado perfecto"),
    ("pq+3p+2q+6", "Factorizar por agrupación de términos"),
    ("x^{2}y+xy^{2}", "Factorizar por factor común"),
])
def test_variante_de_factorizacion_conserva_la_forma(katex, forma):
    item = AL.analizar(katex, "Factoriza")
    v = AL.variante(item, 1, "Factoriza")
    assert v is not None and AL.titulo(v) == forma
    assert AL._compacto(v.katex) != AL._compacto(item.katex)


def test_variante_de_inecuacion_conserva_el_sentido():
    item = AL.analizar("2(x+3) - (x+1) > 9")
    for d in (1, 2, 3):
        v = AL.variante(item, d)
        assert v is not None and v.valor.end == sp.oo


def test_variante_sin_fracciones_sin_simplificar():
    item = AL.analizar("\\frac{x}{2}+\\frac{x}{4}=\\frac{3}{2}")
    for d in (1, 2, 3):
        v = AL.variante(item, d)
        if v is not None:
            assert AL._fracciones_reducidas(v.katex), v.katex


def test_regla_solo_con_letras_se_practica_con_numeros():
    v = AL.variante(AL.analizar("(p+q)^{2}"), 1)
    assert v is not None and v.letras == {"x"} and v.katex == "(x+3)^{2}"


# ── Cadenas, métodos, términos semejantes ───────────────────────────────────

def test_cadena_recorta_el_paso_que_no_cuadra():
    cad = AL.cadena([("(x+3)^{2} - x(x+6)", None), ("x^{2}+6x+9-x^{2}-6x", "Desarrollamos."),
                     ("8", "Reducimos.")])
    assert cad is not None and any("no cuadraba" in m for m in cad.motivos)
    assert cad.pasos[-1][0].endswith("= 9")  # el resultado lo escribe el sistema


def test_cadena_de_ecuacion_verificada():
    cad = AL.cadena([("4(x-1)=2(x+3)", None), ("4x-4=2x+6", "Quitamos paréntesis."), ("2x=10", None), ("x=5", None)])
    formula = " \\implies ".join([cad.item.katex] + [p for p, _ in cad.pasos])
    assert verificar_cadena(formula).ok


def test_cuadratica_irracional_termina_en_cuadrado_completo():
    cad = AL.cadena([("x^{2}-6x+2=0", None)])
    assert cad.pasos[-1][0].replace(" ", "") == "\\left(x-3\\right)^{2}=7"


def test_identidad_con_x_y_parametros_es_valida():
    # Regla general con x y otras letras (antes «no se puede despejar»).
    assert verificar_cadena("(x+p)(x+q) = x^{2}+(p+q)x+p q").ok
    assert not verificar_cadena("(x+p)(x+q) = x^{2}+(p+q)x+2p q").ok


def test_igualdades_de_regla():
    r = AL.igualdades_de_regla("4y^{3} + 2y^{3} = (4+2)y^{3} = 6y^{3};\\quad (p+q)(p-q) = p^{2}-q^{2}")
    assert [x[0] for x in r] == ["4y^{3} + 2y^{3} = 6y^{3}", "(p+q)(p-q) = p^{2}-q^{2}"]
    assert AL.igualdad("x = 4") is None  # ya es la respuesta


def test_exponentes_iguales():
    assert AL.exponentes_iguales("T_{1} = 2y^{3k+1};\\ T_{2} = 5y^{k+7}") == ["3k+1 = k+7"]
    assert AL.exponentes_iguales("6p^{n-2}q + 3p^{5}q \\equiv 9p^{5}q") == ["n-2 = 5"]


def test_descomponer_termino():
    forma = AL.descomponer_termino("9m^{2}n^{5}")
    assert forma[0] == "9m^{2}n^{5} = 9 \\cdot m^{2}n^{5}" and "el coeficiente es 9" in forma[1]


def test_pasos_generados_de_ecuacion():
    pasos = AL.pasos_generados(AL.analizar("3x+4=19"))
    assert [p for p, _ in pasos] == ["3 x = 15", "x = 5"]


# ── Ensamblado de capítulos (páginas sintéticas) ────────────────────────────

def paginas_productos() -> list[dict]:
    return [{"pagina": 30, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "PRODUCTOS NOTABLES"),
        bloque("introduccion", "Hay productos que aparecen tanto que conviene recordarlos. Se obtienen sin multiplicar "
                               "término a término. Ahorran tiempo en los cálculos."),
        bloque("regla", "Binomio al cuadrado: el cuadrado de una suma es el cuadrado del primero, más el doble del "
                        "primero por el segundo, más el cuadrado del segundo.", katex="(p+q)^{2}=p^{2}+2pq+q^{2}"),
        bloque("ejemplo_resuelto", "Efectúa:", katex="(x+6)^{2}",
               pasos=[("(x+6)^{2}=x^{2}+2(x)(6)+6^{2}", "Aplicamos el binomio al cuadrado."),
                      ("(x+6)^{2}=x^{2}+12x+36", "Operamos.")]),
        bloque("ejemplo_resuelto", "Reduce:", katex="Q=(x+1)^{2}-x(x+2)",
               pasos=[("Q=x^{2}+2x+1-x^{2}-2x", "Desarrollamos."), ("Q=1", None)]),
        bloque("ejemplo_resuelto", "Efectúa:", katex="(x-4)^{2}",
               pasos=[("(x-4)^{2}=x^{2}-8x+16", "Aplicamos el cuadrado de una diferencia.")]),
        bloque("regla", "Suma por diferencia: da la diferencia de cuadrados.", katex="(p+q)(p-q)=p^{2}-q^{2}"),
        bloque("ejemplo_resuelto", "Efectúa:", katex="(x+5)(x-5)", pasos=[("(x+5)(x-5)=x^{2}-25", None)]),
    ]}, {"pagina": 31, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Efectúa:", katex=k, alternativas=True) for k in (
            "(x+8)^{2}", "(x-2)^{2}+4x", "(2x+1)^{2}-4x^{2}", "(x+3)(x-3)+9", "(x+4)^{2}-(x+2)^{2}",
            "(3x+2)(3x-2)-9x^{2}", "(x+1)^{2}+(x-1)^{2}", "(2x+5)^{2}-(2x-5)^{2}", "(x+6)(x-6)-(x+1)(x-1)",
            "(x+2)^{2}-(x-3)(x+3)-4x", "(5x+1)(5x-1)-(5x+2)^{2}+20x")
    ]}]


@pytest.fixture(scope="module")
def productos():
    return armar_capitulo(paginas_productos(), DatosCapitulo(numero=8), cargar_catalogo(CATALOGO), POLITICA)


def test_capitulo_de_productos_completo_y_valido(productos):
    r = productos.resumen
    assert r["metodos"] >= 1 and r["procedimientos"] >= 3 and r["ejercicios"] >= 9, r
    assert all(r["ejercicios_por_nivel"][n] >= 3 for n in ("Básico", "Intermedio", "Avanzado")), r
    otros = [h for h in productos.informe["hallazgos"] if h["codigo"] != "revision_humana_pendiente"]
    assert not [h for h in otros if h["severidad"] == "error"], otros


def test_metodo_con_la_regla_general_y_un_ejemplo(productos):
    m = productos.paquete["metodos"][0]
    assert m["formula_katex"] == "(p+q)^{2} = p^{2}+2p q+q^{2}"
    assert m["ejemplo_katex"] != m["formula_katex"]
    assert verificar_cadena(m["ejemplo_katex"]).ok


def test_procedimientos_con_pasos_del_libro_y_ahora_tu(productos):
    procs = productos.paquete["procedimientos"]
    assert any(p["titulo"].startswith("Desarrollar un binomio al cuadrado") for p in procs)
    for p in procs:
        assert p["ahora_tu"]["enunciado_katex"] != p["enunciado_katex"].split(" = ")[0]
        assert verificar_ejercicio({"enunciado": p["ahora_tu"]["enunciado_katex"],
                                    "respuesta": p["ahora_tu"]["respuesta_correcta"]}).ok


def test_banco_sin_enunciados_del_libro(productos):
    del_libro = {re.sub(r"\s+", "", b["katex"]) for b in paginas_productos()[1]["bloques"]}
    for ej in productos.paquete["ejercicios"]:
        textos = list(_instancias(type("P", (), {"enunciado": ej["enunciado_katex"], "variables": ej["variables"]})))\
            if ej["es_plantilla"] else [ej["enunciado_katex"]]
        for t in textos:
            assert re.sub(r"\s+", "", t) not in del_libro, t


def paginas_teoria() -> list[dict]:
    return [{"pagina": 40, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "TÉRMINOS ALGEBRAICOS"),
        bloque("introduccion", "En álgebra usamos letras para representar números. Un término une números y letras. "
                               "Así escribimos reglas generales."),
        bloque("definicion", "Partes de un término: el coeficiente es el número y la parte variable son las letras con "
                             "sus exponentes.", katex="6a^{3}b^{2}"),
    ]}, {"pagina": 41, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Si los términos tienen el mismo exponente, halla n.", katex="5y^{n+4};\\ 2y^{9}"),
        bloque("ejercicio", "Los términos tienen la misma parte literal. Halla k.", katex="3y^{2k-1}z;\\ 8y^{7}z"),
        bloque("ejercicio", "¿Cuántas variables hay en el abecedario entre la A y la D?"),
    ]}]


def test_capitulo_de_teoria_deriva_metodo_ejercicios_y_procedimientos():
    b = armar_capitulo(paginas_teoria(), DatosCapitulo(numero=5), cargar_catalogo(CATALOGO), POLITICA)
    r = b.resumen
    m = b.paquete["metodos"][0]
    assert m["formula_katex"] == "6a^{3}b^{2} = 6 \\cdot a^{3}b^{2}" and m["ejemplo_katex"] != m["formula_katex"]
    assert r["ejercicios"] >= 9 and all(r["ejercicios_por_nivel"][n] >= 3 for n in ("Básico", "Intermedio", "Avanzado"))
    assert r["procedimientos"] >= 3
    assert all("semejantes" in p["introduccion_avatar"] for p in b.paquete["procedimientos"])
    otros = [h for h in b.informe["hallazgos"] if h["codigo"] != "revision_humana_pendiente"]
    assert not [h for h in otros if h["severidad"] == "error"], otros


# ── Lectura real del modelo: fórmulas en el texto y bloques sueltos ─────────

def paginas_teoria_como_el_modelo() -> list[dict]:
    """Como lee el modelo un capítulo de teoría: «Ejemplo:» y la fórmula en
    bloques separados, fórmulas en línea con $…$ y el campo katex vacío, y un
    exponente 1 escrito («9y^1»)."""
    return [{"pagina": 40, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "TÉRMINOS ALGEBRAICOS"),
        bloque("definicion", "Un término algebraico une números y letras mediante la multiplicación."),
        bloque("ejemplo_resuelto", "Ejemplo:"),
        bloque("ejemplo_resuelto", "9y", katex="9y^1"),
        bloque("ejemplo_resuelto", "Ejemplo:"),
        bloque("nota", "Un término puede tener varias letras. Ejemplo: $4m^2n^5$"),
    ]}, {"pagina": 41, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Si los términos $5y^{n+4}$ y $2y^{9}$ tienen el mismo exponente, halla n."),
        bloque("ejercicio", "Une cada frase con su número."),
        bloque("ejercicio", "¿Cuántas letras hay entre la A y la D?"),
    ]}]


def test_formulas_en_linea_se_leen():
    b = armar_capitulo(paginas_teoria_como_el_modelo(), DatosCapitulo(numero=5), cargar_catalogo(CATALOGO), POLITICA)
    origenes = [e["revision_humana"]["motivos"][0] for e in b.paquete["ejercicios"]]
    assert any("pág. 41" in o for o in origenes), origenes  # el ejercicio con $…$ sirvió de molde
    assert not any("$" in (d.get("detalle") or "") and "sin expresión" in d["motivo"] for d in b.descartes)


def test_capitulo_de_teoria_como_lo_lee_el_modelo_es_importable():
    b = armar_capitulo(paginas_teoria_como_el_modelo(), DatosCapitulo(numero=5), cargar_catalogo(CATALOGO), POLITICA)
    r = b.resumen
    formulas = [m["formula_katex"] for m in b.paquete["metodos"]]
    assert "9y = 9 \\cdot y" in formulas and not any("^1" in f for f in formulas), formulas
    assert r["ejercicios"] >= 9 and all(r["ejercicios_por_nivel"][n] >= 3 for n in ("Básico", "Intermedio", "Avanzado"))
    assert r["procedimientos"] >= 3 and r["plantillas"] >= 3
    assert any(sorted(e["variables"]) == ["a", "b", "c"] for e in b.paquete["ejercicios"] if e["es_plantilla"])
    errores = [h for h in b.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    assert not errores, errores


def test_capitulo_de_teoria_sin_ninguna_formula_legible():
    """Si el modelo no deja ni una fórmula, el sistema escribe el método y los
    ejercicios desde la definición (decisión del cliente), marcados como propios."""
    paginas = [{"pagina": 40, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "TÉRMINOS ALGEBRAICOS"),
        bloque("definicion", "Un término algebraico une números y letras mediante la multiplicación."),
        bloque("ejercicio", "Une cada frase con su número."),
    ]}]
    b = armar_capitulo(paginas, DatosCapitulo(numero=5), cargar_catalogo(CATALOGO), POLITICA)
    assert b.paquete["metodos"][0]["formula_katex"].startswith("6a^{3}b^{2}")
    assert "escrito por el sistema" in b.paquete["metodos"][0]["revision_humana"]["motivos"][0]
    assert b.resumen["ejercicios"] >= 9 and b.resumen["procedimientos"] >= 3
    concretos = [e for e in b.paquete["ejercicios"] if not e["es_plantilla"]]
    assert all("propio del sistema" in e["revision_humana"]["motivos"][0] for e in concretos)
    assert all(e["revision_humana"]["pendiente"] for e in b.paquete["ejercicios"])
    errores = [h for h in b.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    assert not errores, errores


def test_capitulo_sin_definicion_de_termino_no_inventa_metodos():
    """El método propio es sólo para capítulos que definen el término algebraico."""
    paginas = [{"pagina": 40, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "SISTEMAS"), bloque("texto", "Un sistema tiene varias ecuaciones."),
        bloque("ejemplo_resuelto", "2x"),
    ]}]
    b = armar_capitulo(paginas, DatosCapitulo(numero=18), cargar_catalogo(CATALOGO), POLITICA)
    assert b.paquete["metodos"] == [] and b.paquete["ejercicios"] == []


def test_exponente_uno_no_se_escribe():
    assert AL.preparar("7x^1") == "7x" and AL.preparar("x^{1}y^{2}") == "x y^{2}" and AL.preparar("x^{10}") == "x^{10}"
    with pytest.raises(AL.NoAlgebraico):
        AL.analizar("7x^1")  # ya está reducido


def test_mencionar_expresiones_algebraicas_no_hace_un_capitulo_de_teoria():
    """Una definición de otro tema que menciona «expresiones algebraicas» no
    dispara los ejercicios propios: el tema se mira en los títulos."""
    paginas = [{"pagina": 40, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "IDENTIDADES CONDICIONALES"),
        bloque("definicion", "Valor de una expresión: el número que resulta al reemplazar las letras de las expresiones "
                             "algebraicas por números."),
        bloque("ejercicio", "Si p + q = 4 y pq = 1, halla p^2 + q^2."),
    ]}]
    b = armar_capitulo(paginas, DatosCapitulo(numero=10), cargar_catalogo(CATALOGO), POLITICA)
    # Ningún método ni ejercicio de la teoría del término algebraico (coeficiente
    # por parte variable, «Ejercicio propio del sistema»). T35: el ejercicio con la
    # fórmula en el texto ya se lee, y da un método de valor numérico verificado.
    assert not any("\\cdot" in m["formula_katex"] and "\\implies" not in m["formula_katex"] for m in b.paquete["metodos"])
    assert all("\\implies" in m["formula_katex"] for m in b.paquete["metodos"])
    assert not any("propio" in str(e.get("revision_humana")) for e in b.paquete["ejercicios"])
