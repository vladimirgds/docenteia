"""T24 — capítulos de POTENCIACIÓN (informe del cliente, 21-12-2026).

En staging, «Potenciación I» (cap. 2, págs. 6–9) dio 102 bloques leídos y
0 métodos, 0 procedimientos y 0 ejercicios: el armador sólo entendía sumas,
restas, productos y signos de colección, así que descartaba todo lo que
llevaba un exponente. Además el título salió «Potenciación i».

Estas pruebas usan un capítulo INVENTADO con la forma de esas páginas (no es
texto del libro): potencias con base positiva y negativa, exponente cero y
negativo, producto y cociente de potencias de igual base, \\frac, ejercicios
con nombre («E = …») y exponentes en Unicode (2³).
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import pytest

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica
from extraccion import aritmetica as A
from extraccion.capitulo import DatosCapitulo, armar_capitulo
from extraccion.saneo import sanear_katex, sanear_voz, tipo_oracion

CATALOGO = Path(__file__).resolve().parents[1] / "demo-catalogo-sintetico.json"
POLITICA = Politica(aislamiento=False)


def bloque(tipo, texto=None, katex=None, pasos=(), respuesta=None, alternativas=False):
    return {"tipo": tipo, "texto": texto, "katex": katex, "respuesta": respuesta, "nivel": None,
            "parafraseado": False, "alternativas_omitidas": alternativas,
            "pasos": [{"katex": k, "explicacion": e} for k, e in pasos], "grafico": None}


def paginas_potenciacion() -> list[dict]:
    p6 = {"pagina": 6, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "ÁLGEBRA"),
        bloque("titulo", "POTENCIACIÓN I"),
        bloque("introduccion", "La potenciación es una multiplicación abreviada de factores iguales."),
        bloque("definicion", "DEFINICIÓN. La potencia es el producto de la base por sí misma tantas veces como indica el exponente."),
        bloque("ejemplo_resuelto", "Ejemplo:", katex="2^{5} = 2 \\cdot 2 \\cdot 2 \\cdot 2 \\cdot 2 = 32"),
        bloque("ejercicio", katex="3^{4} ="),
        bloque("regla", "SIGNO DE LA POTENCIA. Una base negativa con exponente par da resultado positivo; con exponente impar, negativo."),
        bloque("ejemplo_resuelto", "Ejemplo:", katex="(-2)^{4} = 16"),
        bloque("ejercicio", katex="(-3)^{3} ="),
        bloque("regla", "EXPONENTE CERO. Todo número distinto de cero elevado a cero es igual a uno."),
        bloque("ejercicio", katex="7^{0} ="),
        bloque("ejercicio", katex="(-15)^{0} ="),
    ]}
    p7 = {"pagina": 7, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("regla", "PRODUCTO DE BASES IGUALES. Se escribe la misma base y se suman los exponentes."),
        bloque("ejemplo_resuelto", "Ejemplo:", katex="2^{3} \\cdot 2^{2} = 2^{5} = 32"),
        bloque("ejercicio", katex="3^{2} \\cdot 3^{1} ="),
        bloque("regla", "COCIENTE DE BASES IGUALES. Se escribe la misma base y se restan los exponentes."),
        bloque("ejemplo_resuelto", "Ejemplo:", katex="\\frac{5^{6}}{5^{4}} = 5^{2} = 25"),
        bloque("ejercicio", katex="\\frac{2^{7}}{2^{4}} ="),
        bloque("ejemplo_resuelto", "Calcula:", katex="E = 2^{3} + 3^{2} - 4^{0}", pasos=[
            ("8 + 9 - 1", "Se calculan las potencias."), ("16", "Se suma y se resta.")]),
        bloque("ejemplo_resuelto", "Reduce:", pasos=[
            ("(-2)^{3} + (-3)^{2} \\cdot 2", "Primero las potencias."), ("-8 + 9 \\cdot 2", "Luego el producto."),
            ("-8 + 18", "Se suma."), ("10", "Resultado.")]),
    ]}
    p8 = {"pagina": 8, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("regla", "EXPONENTE NEGATIVO. Una potencia con exponente negativo es igual al inverso de la base con exponente positivo."),
        bloque("ejemplo_resuelto", "Ejemplo:", katex="2^{-3} = \\frac{1}{2^{3}} = \\frac{1}{8}"),
        bloque("ejemplo_resuelto", "Efectúa:", pasos=[
            ("\\frac{3^{5} \\cdot 3^{2}}{3^{6}} + 2^{4}", "Se reducen las potencias de base 3."),
            ("3 + 16", "Se calcula 2 a la cuarta."), ("19", "Se suma.")]),
    ]}
    p9 = {"pagina": 9, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Calcula:", katex=k, alternativas=True) for k in (
            "2^{4} + 3^{2}", "(-2)^{5} + 4^{2}", "5^{0} + 2^{3} \\cdot 2", "M = 3^{3} - 2^{4} + 1",
            "\\frac{4^{5}}{4^{3}} - 10", "(-1)^{20} + (-1)^{15}", "2³ · 2² - 30", "10^{2} \\div 5^{2} + 6",
            "\\left[(-2)^{2}\\right]^{3} - 60", "3^{-2} \\cdot 9 + 2",
        )
    ]}
    return [p6, p7, p8, p9]


@pytest.fixture(scope="module")
def borrador():
    return armar_capitulo(paginas_potenciacion(), DatosCapitulo(numero=2), cargar_catalogo(CATALOGO), POLITICA)


# ─── aritmética con potencias ───────────────────────────────────────────────

@pytest.mark.parametrize("texto,valor", [
    ("2^3", 8), ("2^{10}", 1024), ("-3^2", -9), ("(-3)^2", 9), ("(-2)^{3}", -8), ("5^{0}", 1),
    ("2^{-3}", Fraction(1, 8)), ("2^{3} \\cdot 2^{2}", 32), ("\\frac{5^{6}}{5^{4}}", 25),
    ("\\left[(-2)^{2}\\right]^{3}", 64), ("10^{2} \\div 5^{2} + 6", 10), ("3^{-2} \\cdot 9", 1),
])
def test_potencias_exactas(texto, valor):
    assert A.calcular(texto) == valor


@pytest.mark.parametrize("texto", ["3^2^2", "0^{0}", "0^{-1}", "2^{99}", "2^10", "{a}^{2}"])
def test_potencias_ambiguas_o_imposibles_se_rechazan(texto):
    with pytest.raises(A.ExpresionNoAritmetica):
        A.calcular(texto)


def test_katex_y_voz_de_potencias():
    assert A.a_katex(A.analizar("(−2)^3".replace("−", "-"))) == "(-2)^{3}"
    assert A.a_voz(A.analizar("2^3 + 3^2")) == "2 al cubo más 3 al cuadrado"
    assert A.a_voz(A.analizar("(-3)^2")) == "menos 3, entre paréntesis, al cuadrado"
    assert A.a_voz(A.analizar("2^{-3}")) == "2 elevado a menos 3"
    assert A.a_plano(A.analizar("\\frac{2^5}{2^3}")) == "(2^(5)) / (2^(3))"


def test_nombre_de_la_expresion_no_se_calcula():
    assert A.sin_nombre("E = 2^{3} + 1") == "2^{3} + 1"
    assert A.sin_nombre("M_{1} = 4") == "4"
    assert A.sin_nombre("2 + 3 = 5") == "2 + 3 = 5"


def test_decimales_pizarra_y_voz_iguales():
    """Pizarra y voz con el mismo separador (pedido del cliente: 5.4 no se lee «5 coma 4»)."""
    punto, coma = A.analizar("5.4 + 1"), A.analizar("5,4 + 1")
    assert A.a_katex(punto) == "5.4 + 1" and A.a_voz(punto) == "5 punto 4 más 1"
    assert A.a_katex(coma) == "5{,}4 + 1" and A.a_voz(coma) == "5 coma 4 más 1"
    assert A.a_plano(coma) == "5.4 + 1" and A.valor(coma) == Fraction(32, 5)
    assert sanear_voz("Mide 5.4 cm y 3,25 kg; hay 1.000 alumnos.") == "Mide 5 punto 4 cm y 3 coma 25 kg; hay 1.000 alumnos."


def test_unicode_y_titulos():
    assert sanear_katex("2³ · 2²") == "2^{3} \\cdot 2^{2}"
    assert tipo_oracion("POTENCIACIÓN I") == "Potenciación I"
    assert tipo_oracion("POTENCIACIÓN II") == "Potenciación II"
    assert tipo_oracion("LEYES DE EXPONENTES") == "Leyes de exponentes"


def test_plantillas_y_ahora_tu_conservan_las_bases_iguales():
    """«2^3 · 2^2»: la ley del producto sólo se practica si las bases siguen iguales."""
    p = A.plantilla(A.analizar("2^{3} \\cdot 2^{2} + 4"))
    assert p is not None and p.enunciado == "{a}^{3} \\cdot {a}^{2} + {b}", p
    assert min(p.variables["a"]) >= 2 and p.formula == "{a}^(3) * {a}^(2) + {b}"
    v = A.variar(A.analizar("2^{3} \\cdot 2^{2}"), 1)
    assert v is not None and A.a_katex(v) == "3^{3} \\cdot 3^{2}"
    assert A.numero_en_voz(Fraction(1, 8)) == "un octavo" and A.numero_en_voz(Fraction(-1, 2)) == "menos un medio"


# ─── el capítulo armado ─────────────────────────────────────────────────────

def test_capitulo_de_potenciacion_ya_no_sale_vacio(borrador):
    r = borrador.resumen
    assert r["metodos"] >= 3, borrador.descartes
    assert r["procedimientos"] >= 3, borrador.descartes
    assert r["ejercicios"] >= 9, borrador.descartes
    assert borrador.informe is not None
    errores = [h for h in borrador.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    assert errores == [], errores


def test_cabecera_codigo_y_titulo(borrador):
    p = borrador.paquete
    assert p["metadata_catalogo"]["codigo_paquete"] == "SEC-1-ALG-CAP02-V2_2"
    assert p["unidad"]["tema"] == "Potenciación I"


def test_metodos_y_procedimientos_de_potencias(borrador):
    titulos = [m["titulo"] for m in borrador.paquete["metodos"]]
    assert any("Producto de bases iguales" in t for t in titulos), titulos
    for m in borrador.paquete["metodos"]:
        assert "\\" not in m["locucion_avatar"] and "^" not in m["locucion_avatar"]
        assert any("Fórmula de la pizarra" in x for x in m["revision_humana"]["motivos"])
    procs = borrador.paquete["procedimientos"]
    assert any("potencias" in p["titulo"].lower() for p in procs), [p["titulo"] for p in procs]
    for p in procs:
        assert p["ahora_tu"]["respuesta_correcta"]
        assert "\\" not in p["introduccion_avatar"]


def test_ejercicios_con_nombre_y_unicode_entran(borrador):
    # Se leen como moldes (el banco ya no copia el enunciado: anti-plagio).
    from extraccion.capitulo import _Ensamblador, _bloques
    moldes = [c.katex for c in _Ensamblador(DatosCapitulo(numero=2), None).candidatos(_bloques(paginas_potenciacion()))]
    assert any(t.startswith("3^{3} - 2^{4} + 1") for t in moldes), moldes  # «M = …» sin el nombre
    assert any(t.startswith("2^{3} \\cdot 2^{2} - 30") for t in moldes), moldes  # «2³ · 2²»
    enunciados = {e["enunciado_katex"] for e in borrador.paquete["ejercicios"]}
    assert not enunciados & set(moldes)


def test_exponente_negativo_con_resultado_fraccion(borrador):
    procs = [p for p in borrador.paquete["procedimientos"] if "2^{-3}" in p["enunciado_katex"]]
    descartado = [d for d in borrador.descartes if "2^{-3}" in d.get("detalle", "")]
    assert procs or all(d["motivo"].startswith("sobra") for d in descartado), borrador.descartes


def test_hay_plantillas_de_potencias(borrador):
    plantillas = [e for e in borrador.paquete["ejercicios"] if e["es_plantilla"]]
    assert len(plantillas) >= 1, borrador.descartes
    assert all("^" in p["enunciado_katex"] or "{" in p["enunciado_katex"] for p in plantillas)


def test_descartes_dicen_cual_fallo(borrador):
    sobras = [d for d in borrador.descartes if d["motivo"].startswith("sobra")]
    assert sobras and all(d.get("detalle") for d in sobras), borrador.descartes


# ─── segundo informe del cliente (21-12-2026, tarde) ────────────────────────
# Con el capítulo real salieron: 0 ejercicios Básico, un título cortado
# («… elevado a la»), un título «1», «Potencias de siete» con la fórmula de
# otra regla y la introducción «Pero también:.». Capítulo inventado con esa forma.

def paginas_segundo_informe() -> list[dict]:
    p6 = {"pagina": 6, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "POTENCIACIÓN I"),
        bloque("introduccion", "La potenciación abrevia productos de factores iguales. Pero también:"),
        bloque("regla", "Cualquier número diferente de cero elevado a la potencia cero da como resultado la unidad siempre"),
        bloque("ejemplo_resuelto", "Ejemplo:", katex="9^{0} = 1"),
        bloque("regla", "1. Exponente negativo"),
        bloque("ejemplo_resuelto", "Ejemplo:", katex="2^{-2} = \\frac{1}{4}"),
        bloque("regla", "1"),
        bloque("ejemplo_resuelto", "Ejemplo:", katex="(-2)^{3} = -8"),
    ]}
    p7 = {"pagina": 7, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("regla", "Potencias de siete: sus resultados terminan en 7, 9, 3 o 1."),
        bloque("ejemplo_resuelto", "Ejemplo:", katex="\\frac{2^{5}}{2^{3}} = 4"),
        bloque("ejemplo_resuelto", "Ejemplo:", katex="7^{2} = 49"),
    ]}
    p9 = {"pagina": 9, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Calcula:", katex=k) for k in (
            "5^{-1}", "(-4)^{0}", "\\left(\\frac{2}{3}\\right)^{2}", "2^{3} + 3^{2}", "(-2)^{4} \\cdot 3 - 10",
            "\\left[(-2)^{2}\\right]^{3} - 60",
        )
    ]}
    return [p6, p7, p9]


@pytest.fixture(scope="module")
def segundo():
    return armar_capitulo(paginas_segundo_informe(), DatosCapitulo(numero=2), cargar_catalogo(CATALOGO), POLITICA)


def test_potencia_directa_es_basico():
    for k in ("5^{-1}", "(-4)^{0}", "\\left(\\frac{2}{3}\\right)^{2}", "2^{6}", "-3^{2}"):
        assert A.dificultad(A.analizar(k)) == "Básico", k
    assert A.dificultad(A.analizar("2^{3} + 3^{2}")) == "Intermedio"


def test_banco_con_ejercicios_basicos(segundo):
    basicos = [e for e in segundo.paquete["ejercicios"] if e["dificultad"] == "Básico"]
    assert len(basicos) >= 3, segundo.resumen["ejercicios_por_nivel"]


def test_titulos_de_metodo_completos(segundo):
    titulos = [m["titulo"] for m in segundo.paquete["metodos"]]
    assert "Potencias con exponente cero" in titulos, titulos
    assert "Exponente negativo" in titulos, titulos
    for t in titulos:
        assert t.strip() != "1" and not t.lower().endswith((" la", " a", " de", "…")), titulos


def test_formula_de_metodo_corresponde_a_la_regla(segundo):
    siete = next(m for m in segundo.paquete["metodos"] if m["titulo"].startswith("Potencias de siete"))
    assert siete["formula_katex"] == "7^{2} = 49", siete


def test_introduccion_sin_frases_cortadas(segundo):
    intro = segundo.paquete["unidad"]["introduccion"]
    assert ":." not in intro and "Pero también" not in intro, intro


def test_metodo_con_un_solo_ejemplo_usa_una_variante(segundo):
    cero = next(m for m in segundo.paquete["metodos"] if m["titulo"] == "Potencias con exponente cero")
    assert cero["formula_katex"] == "9^{0} = 1" and cero["ejemplo_katex"] != cero["formula_katex"], cero
    negativo = next(m for m in segundo.paquete["metodos"] if m["titulo"] == "Exponente negativo")
    assert negativo["formula_katex"] == "2^{-2} = \\frac{1}{4}", negativo
    assert negativo["locucion_avatar"].endswith("da un cuarto."), negativo
    siete = next(m for m in segundo.paquete["metodos"] if m["titulo"].startswith("Potencias de siete"))
    assert "7" in siete["ejemplo_katex"], siete


# ─── tercer informe (21-12-2026, noche): con el capítulo REAL seguía «0 básico» ─
# En el libro, todos los ejercicios de práctica combinan 3–5 potencias; la
# clasificación fija los dejaba en Intermedio/Avanzado. Ejercicios INVENTADOS
# con esa forma: los niveles se reparten dentro del capítulo.

def paginas_todo_combinado() -> list[dict]:
    p6 = {"pagina": 6, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "POTENCIACIÓN I"),
        bloque("regla", "Exponente Cero", katex="a^{0} = 1"),
        bloque("ejemplo_resuelto", "Ejemplos:", katex="(4)^{0} = 1"),
        bloque("ejemplo_resuelto", "Ejemplos:", katex="(-9)^{0} = 1"),
    ]}
    p9 = {"pagina": 9, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Calcula:", katex=k, alternativas=True) for k in (
            "3^{4} + 5^{2} + 3(-4)", "4^{0} + 4^{1} + 4^{2} + 4^{3}", "-3^{4} + 2^{5} - 7^{1}",
            "(-1)^{7} + 3^{3} - 2^{2} - 6^{0}", "5^{0} - 2^{5} + 3^{4}", "(-5)^{2} + (-3)^{2} + (-2)^{3}",
            "(-10)^{2} - (-8)^{2} - (-6)^{2}", "2^{5} - (2^{2} + 2^{3} + 2^{4})",
            "(-3)^{2} + (-4)^{2} + (-6)^{2} + (-7)^{2} - 9^{2}", "2^{3} + 3^{3} + 5^{3} + 6^{3} - 11^{2}",
        )
    ]}
    return [p6, p9]


def test_capitulo_todo_combinado_reparte_los_tres_niveles():
    b = armar_capitulo(paginas_todo_combinado(), DatosCapitulo(numero=2), cargar_catalogo(CATALOGO), POLITICA)
    niveles = b.resumen["ejercicios_por_nivel"]
    assert all(niveles[n] >= 3 for n in ("Básico", "Intermedio", "Avanzado")), niveles
    assert b.resumen["niveles_relativos"] is True
    assert not [h for h in b.informe["hallazgos"] if h["codigo"] == "conteo_insuficiente" and h["ruta"] == "$.ejercicios"]
    assert any("de más sencillo a más largo" in m for m in b.paquete["unidad"]["revision_humana"]["motivos"])
    # Los niveles los fija el molde: el más corto, Básico; el más largo, Avanzado.
    from extraccion.capitulo import _Ensamblador, _bloques
    e = _Ensamblador(DatosCapitulo(numero=2), None)
    moldes = e.candidatos(_bloques(paginas_todo_combinado()))
    e.nivelar(moldes)
    por_texto = {c.katex: c.dificultad for c in moldes}
    assert por_texto.get("3^{4} + 5^{2} + 3(-4)") == "Básico", por_texto
    assert por_texto.get("(-3)^{2} + (-4)^{2} + (-6)^{2} + (-7)^{2} - 9^{2}") == "Avanzado", por_texto
    assert not {x["enunciado_katex"] for x in b.paquete["ejercicios"]} & set(por_texto)


def test_un_nivel_corto_tambien_se_reparte(borrador):
    """El primer capítulo inventado tenía sólo 2 Avanzado: también se reparte."""
    assert all(borrador.resumen["ejercicios_por_nivel"][n] >= 3 for n in ("Básico", "Intermedio", "Avanzado"))


def test_metodo_de_dos_palabras_tiene_dos_oraciones():
    b = armar_capitulo(paginas_todo_combinado(), DatosCapitulo(numero=2), cargar_catalogo(CATALOGO), POLITICA)
    cero = b.paquete["metodos"][0]
    assert cero["explicacion_avatar"].count(".") >= 2, cero
    assert not [h for h in b.informe["hallazgos"] if "explicacion_avatar" in h["ruta"]]
