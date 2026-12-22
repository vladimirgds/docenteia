"""T29 · Sistemas de ecuaciones lineales 2×2 (cap. «Sistema de ecuaciones lineales»).

La respuesta es el par «(x; y)». El verificador comprueba el par y las cadenas
de pasos en las que CADA paso es un sistema completo. Los pasos los escribe el
sistema con el método que nombra el libro (reducción, sustitución o
igualación); el sistema del libro sólo es el molde de la variante.
Ejemplos genéricos, no del libro.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import sympy as sp

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica
from extraccion import algebra as AL
from extraccion import sistemas as SI
from extraccion.capitulo import DatosCapitulo, armar_capitulo
from extraccion.saneo import sanear_katex
from verificador.latex import validar_latex
from verificador.sistemas import analizar_par, es_sistema
from verificador.verificar import verificar_cadena, verificar_ejercicio

CATALOGO = Path(__file__).resolve().parents[1] / "demo-catalogo-sintetico.json"
POLITICA = Politica(aislamiento=False)


def sistema(*filas: str) -> str:
    return SI.a_katex(list(filas))


S1 = sistema("x + y = 9", "x - y = 1")            # (5; 4)
S2 = sistema("2x + 5y = 19", "3x - 2y = 0")       # (2; 3)
S3 = sistema("x - 2y = -3", "4x + y = 15")        # (3; 3)


# ── Verificador ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("respuesta", ["(5; 4)", "(5, 4)", "\\{(5; 4)\\}", "x = 5, y = 4", "y = 4; x = 5",
                                       "x = 5 \\quad y = 4"])
def test_par_correcto_en_varias_notaciones(respuesta):
    r = verificar_ejercicio({"enunciado": S1, "respuesta": respuesta})
    assert r.ok, r.motivo


@pytest.mark.parametrize("respuesta", ["(4; 5)", "(5; 3)", "5"])
def test_par_incorrecto_se_rechaza(respuesta):
    assert not verificar_ejercicio({"enunciado": S1, "respuesta": respuesta}).ok


def test_analizar_par():
    assert analizar_par("(2; 3)") == (2, 3)
    assert analizar_par("y = 3, x = 2") == (2, 3)


def test_cadena_de_sistemas():
    bien = f"{S1} \\implies {sistema('2x = 10', 'x + y = 9')} \\implies {sistema('x = 5', 'y = 4')}"
    assert verificar_cadena(bien).ok
    mal = f"{S1} \\implies {sistema('2x = 12', 'x + y = 9')}"
    assert not verificar_cadena(mal).ok


def test_latex_de_sistema():
    assert validar_latex(S1).ok
    assert not validar_latex(S1.replace("cases", "matrix")).ok  # sólo el entorno «cases»
    r = verificar_ejercicio({"enunciado": sistema("{a}x + y = 9", "x - y = 1"), "respuesta": "(5; 4)"})
    assert not r.ok and r.codigo == "hueco_sin_resolver"


@pytest.mark.parametrize("texto", [sistema("xy = 3", "x + y = 4"), sistema("x + y = 2", "2x + 2y = 4"),
                                   sistema("x + y = 2", "x + y = 5")])
def test_sistemas_sin_solucion_unica_no_son_ejercicios(texto):
    with pytest.raises(AL.NoAlgebraico):
        AL.analizar(texto)


# ── Lectura de Gemini ────────────────────────────────────────────────────────

@pytest.mark.parametrize("crudo", [
    "\\left\\{ \\begin{array}{l} x+y=9 \\\\ x-y=1 \\end{array} \\right.",
    "\\begin{cases} x &+ y = 9 \\\\ x - y &= 1 \\end{cases}",
    "$\\begin{cases} x + y = 9 \\\\ x - y = 1 \\end{cases}$",
    "\\left\\{\\begin{aligned} x + y &= 9 \\\\ x - y &= 1 \\end{aligned}\\right.",
])
def test_notaciones_de_gemini_se_normalizan(crudo):
    limpio = sanear_katex(crudo)
    assert limpio is not None and es_sistema(limpio), limpio
    assert "\\cdot" not in limpio
    assert AL.analizar(limpio).respuesta == "(5; 4)"


# ── Ítem, voz, variantes ─────────────────────────────────────────────────────

def test_item_sistema():
    item = AL.analizar(S2)
    assert item.tipo == "sistema" and item.respuesta == "(2; 3)"
    assert AL.titulo(item) == "Resolver un sistema por reducción"
    assert len(AL.pistas(item)) == 3
    assert AL.plantilla(item) is None
    assert AL.locucion(item).startswith("Resuelve: el sistema formado por 2 equis más 5 ye igual a 19, y 3 equis")
    assert AL.voz(item.valor) == "equis igual a 2 y ye igual a 3"


def test_niveles():
    assert AL.dificultad(AL.analizar(S1)) == "Básico"          # se suma tal cual
    assert AL.dificultad(AL.analizar(S2)) == "Intermedio"      # hay que multiplicar
    assert AL.dificultad(AL.analizar(sistema("3(x - 1) = y", "2(y + 1) = 5x"))) == "Avanzado"  # filas desordenadas


@pytest.mark.parametrize("texto", [S1, S2, S3, sistema("2(x + 1) = y + 5", "x + 3 = 2y - 1")])
def test_variante_cambia_la_solucion_y_conserva_los_primeros_miembros(texto):
    item = AL.analizar(texto)
    for d in (1, 2, 3):
        v = AL.variante(item, d)
        assert v is not None and v.tipo == "sistema"
        assert v.valor != item.valor and AL._compacto(v.katex) != AL._compacto(item.katex)
        izquierdas = [f.split("=")[0].replace(" ", "") for f in SI.filas(v.katex)]
        assert izquierdas == [f.split("=")[0].replace(" ", "") for f in SI.filas(item.katex)]
        assert all(x.is_integer for x in v.valor)
        assert verificar_ejercicio({"enunciado": v.katex, "respuesta": v.respuesta}).ok


def test_variante_no_alarga_la_constante():
    v = AL.variante(AL.analizar(sistema("x - 1 = y + 1", "x - 3 = 3y - 7")), 1)
    assert v is not None
    for f in SI.filas(v.katex):
        assert len([c for c in f.split("=")[1] if c in "+-"]) <= 1, f  # «3y − 9», no «3y − 7 − 2»


# ── Pasos por método ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("metodo", SI.METODOS)
@pytest.mark.parametrize("texto", [S1, S2, S3, sistema("3(x + 1) = 2y", "2(y - 3) = 2x + 1")])
def test_pasos_verificados(texto, metodo):
    usado, pasos = SI.escribir(texto, metodo)
    assert usado == metodo and pasos
    assert all(es_sistema(p) for p, _ in pasos)
    assert verificar_cadena(" \\implies ".join([texto] + [p for p, _ in pasos])).ok
    x0, y0 = AL.analizar(texto).valor
    assert AL._compacto(pasos[-1][0]) == AL._compacto(sistema(f"x = {sp.latex(x0)}", f"y = {sp.latex(y0)}"))
    assert all(len(e) <= 90 for _, e in pasos)  # el título del paso sale de la explicación


def test_sustitucion_escribe_el_reemplazo():
    pasos = SI.pasos(S3, "sustitucion")  # ye tiene coeficiente uno en la segunda: se despeja ye
    assert pasos[0] == (sistema("y = 15 - 4x", "x - 2y = -3"), "Despejamos ye de la segunda ecuación.")
    assert pasos[1][0] == sistema("y = 15 - 4x", "x - 2(15 - 4x) = -3")
    pasos = SI.pasos(sistema("x + 2y = 7", "3x + 4y = 17"), "sustitucion")  # sólo equis tiene coeficiente uno
    assert pasos[0][0] == sistema("x = 7 - 2y", "3x + 4y = 17")
    assert pasos[1][0] == sistema("x = 7 - 2y", "3(7 - 2y) + 4y = 17")


def test_igualacion_iguala_las_expresiones():
    pasos = SI.pasos(S1, "igualacion")
    assert pasos[0][0] == sistema("y = 9 - x", "y = x - 1")
    assert pasos[1][0] == sistema("9 - x = x - 1", "y = 9 - x")


def test_metodo_de():
    assert SI.metodo_de("Resuelve por sustitución.") == "sustitucion"
    assert SI.metodo_de("Método de igualación") == "igualacion"
    assert SI.metodo_de("Resuelve el sistema.") == "reduccion"


def test_cadena_usa_el_metodo_del_libro():
    cad = AL.cadena([(S3, None)], "Resuelve el sistema por sustitución.")
    assert cad is not None and cad.item.metodo == "sustitucion"
    assert AL.titulo(cad.item) == "Resolver un sistema por sustitución"
    assert cad.motivos and "sustitución" in cad.motivos[0]
    assert AL.variante(cad.item, 1).metodo == "sustitucion"


def test_metodo_igualdad():
    formula, voz, _ = AL.igualdad(S1)
    assert verificar_cadena(formula).ok and formula.endswith(sistema("x = 5", "y = 4"))
    assert voz.endswith("la solución es equis igual a 5 y ye igual a 4")


# ── Capítulo ─────────────────────────────────────────────────────────────────

def bloque(tipo, texto=None, katex=None, pasos=()):
    return {"tipo": tipo, "texto": texto, "katex": katex,
            "pasos": [{"katex": k, "explicacion": e} for k, e in pasos], "respuesta": None,
            "nivel": None, "parafraseado": False, "alternativas_omitidas": False, "grafico": None}


def paginas_sistemas() -> list[dict]:
    ejercicios = [sistema("x + y = 11", "x - y = 3"), sistema("x + y = 8", "x - y = 4"),
                  sistema("2x + y = 7", "x + y = 4"), sistema("4x + y = 14", "x + y = 5"),
                  sistema("3x + 2y = 12", "x - 2y = -4"), sistema("2x + 3y = 12", "3x - y = 7"),
                  sistema("x + 3y = 10", "2x + 5y = 17"), sistema("5x - 2y = 4", "3x + 4y = 18"),
                  sistema("2(x - 1) = y", "3(y - 2) = 2x + 4"), sistema("x + 2 = 2y", "y + 4 = 3x - 1")]
    return [{"pagina": 49, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "SISTEMAS DE ECUACIONES"),
        bloque("regla", "Método de reducción: se multiplican las ecuaciones para que una incógnita tenga coeficientes "
                        "opuestos y se suman."),
        bloque("ejemplo_resuelto", "Resuelve por reducción.", S2,
               pasos=[("4x + 10y = 38", "Se multiplica"), ("19y = 57", "Se resta"), ("y = 3", "Se divide")]),
        bloque("regla", "Método de sustitución: se despeja una incógnita y se reemplaza en la otra ecuación."),
        bloque("ejemplo_resuelto", "Resuelve por sustitución.", S3, pasos=[("x = 2y - 3", "Se despeja")]),
        bloque("regla", "Método de igualación: se despeja la misma incógnita en las dos ecuaciones y se igualan."),
        bloque("ejemplo_resuelto", "Resuelve por igualación.", S1, pasos=[("y = 9 - x", "Se despeja")]),
    ]}, {"pagina": 52, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Resuelve:", k) for k in ejercicios
    ]}]


def test_capitulo_de_sistemas_es_importable():
    b = armar_capitulo(paginas_sistemas(), DatosCapitulo(numero=18), cargar_catalogo(CATALOGO), POLITICA)
    r = b.resumen
    assert r["metodos"] >= 3 and r["procedimientos"] >= 3 and r["ejercicios"] >= 9, r
    assert set(r["ejercicios_por_nivel"]) == {"Básico", "Intermedio", "Avanzado"}, r
    errores = [h for h in b.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    assert not errores, errores
    titulos = [p["titulo"] for p in b.paquete["procedimientos"]]
    for metodo in ("reducción", "sustitución", "igualación"):
        assert any(metodo in t for t in titulos), titulos
    libro = {AL._compacto(k) for k in [S1, S2, S3] + [e["katex"] for e in paginas_sistemas()[1]["bloques"]]}
    for e in b.paquete["ejercicios"]:
        assert es_sistema(e["enunciado_katex"]) and not e["es_plantilla"]
        assert AL._compacto(e["enunciado_katex"]) not in libro  # anti-plagio: sólo moldes
        assert verificar_ejercicio({"enunciado": e["enunciado_katex"], "respuesta": e["respuesta_correcta"]}).ok
    for p in b.paquete["procedimientos"]:
        assert p["revision_humana"]["pendiente"]
        assert AL._compacto(p["ahora_tu"]["enunciado_katex"]) not in libro
        assert all(not paso["titulo"].startswith("Paso ") for paso in p["pasos"])
