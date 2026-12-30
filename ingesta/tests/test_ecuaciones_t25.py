"""T25 — capítulos de ECUACIONES EXPONENCIALES (informe del cliente, 21-12-2026).

En staging, el capítulo 4 «Ecuaciones exponenciales» salió con 0 métodos,
0 procedimientos y 0 ejercicios: el armador sólo entendía expresiones que dan
un número. Estas pruebas usan ecuaciones INVENTADAS con las mismas formas que
el libro (no se copia su contenido).
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import pytest

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica
from extraccion import ecuaciones as E
from extraccion.capitulo import DatosCapitulo, armar_capitulo
from verificador.verificar import verificar_cadena, verificar_ejercicio

CATALOGO = Path(__file__).resolve().parents[1] / "demo-catalogo-sintetico.json"
POLITICA = Politica(aislamiento=False)


def bloque(tipo, texto=None, katex=None, pasos=(), respuesta=None, alternativas=False):
    return {"tipo": tipo, "texto": texto, "katex": katex, "respuesta": respuesta, "nivel": None,
            "parafraseado": False, "alternativas_omitidas": alternativas,
            "pasos": [{"katex": k, "explicacion": e} for k, e in pasos], "grafico": None}


# ─── el módulo de ecuaciones ────────────────────────────────────────────────

@pytest.mark.parametrize("texto,x", [
    ("2^{x} = 32", 5), ("7^{x} = (49)^{4}", 8), ("2^{x} = (2)(4)(8)", 6), ("3^{x} = (9)^{2}(3)", 5),
    ("10^{x} = (10)^{3}(100)^{2}", 7), ("9^{x-2} = 3^{x+2}", 6), ("3^{x} \\cdot 3^{x+1} = 243", 2),
    ("4^{2x-1} = 8^{x+1}", 5), ("125^{x+1} = 25^{2x}", 3), ("(2^{3})^{x-1} = 2^{x+5}", 4),
    ("16^{x+1} = 4^{3x-1}", 3), ("2ˣ = 64", 6), ("2^x . 2^{x+2} = 64", 2), ("49^{2x+1} = 7^{x-4}", -2),
])
def test_resuelve_exacto(texto, x):
    assert E.resolver(E.analizar(texto)) == x


@pytest.mark.parametrize("texto", ["2^{x} = 48", "2^{x} = 3^{x+1}", "4^{x} = 2^{2x+1}"])
def test_sin_solucion_exacta_se_informa(texto):
    with pytest.raises(E.SinSolucion):
        E.resolver(E.analizar(texto))


@pytest.mark.parametrize("texto", ["2 + 3 = 5", "x^{2} = 9", "2^{x^{2}} = 16", "2^{y} = 8"])
def test_lo_que_no_es_ecuacion_exponencial(texto):
    with pytest.raises(E.NoEsEcuacion):
        E.analizar(texto)


@pytest.mark.parametrize("texto", ["9^{x-2} = 3^{x+2}", "7^{x} = (49)^{4}", "3^{x} \\cdot 3^{x+1} = 243",
                                   "4^{2x-1} = 8^{x+1}", "10^{x} = (10)^{3}(100)^{2}", "49^{2x+1} = 7^{x-4}"])
def test_pasos_verificados_por_sympy(texto):
    ec = E.analizar(texto)
    pasos = E.pasos(ec)
    assert pasos[-1].katex == f"x = {E.resolver(ec)}"
    cadena = " \\implies ".join([E.katex(ec)] + [p.katex for p in pasos])
    assert verificar_cadena(cadena).ok, cadena
    assert all("\\" not in p.voz and "^" not in p.voz for p in pasos)


def test_pasos_del_metodo_del_libro():
    pasos = E.pasos(E.analizar("9^{x-2} = 3^{x+2}"))
    assert [p.katex for p in pasos] == ["(3^{2})^{x - 2} = 3^{x + 2}", "3^{2x - 4} = 3^{x + 2}", "2x - 4 = x + 2", "x = 6"]
    assert pasos[0].explicacion == "Escribimos 9 como potencia de base 3."


@pytest.mark.parametrize("texto", ["7^{x} = (49)^{4}", "9^{x-2} = 3^{x+2}", "9^{x-1} = 27^{x-2}", "4^{2x-1} = 8^{x+1}"])
def test_plantillas_verificadas(texto):
    p = E.plantilla(E.analizar(texto))
    assert p is not None and "{x}" not in p.enunciado
    r = verificar_ejercicio({"es_plantilla": True, "enunciado": p.enunciado, "variables": p.variables,
                             "formula_respuesta": p.formula})
    assert r.ok, (p, r.motivo)


def test_niveles():
    assert E.dificultad(E.analizar("2^{x} = 32")) == "Básico"
    assert E.dificultad(E.analizar("9^{x-2} = 3^{x+2}")) == "Intermedio"
    assert E.dificultad(E.analizar("4^{2x-1} = 8^{x+1}")) == "Avanzado"


# ─── capítulo completo ──────────────────────────────────────────────────────

def paginas_ecuaciones() -> list[dict]:
    p1 = {"pagina": 20, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "ECUACIONES EXPONENCIALES"),
        bloque("introduccion", "Una ecuación exponencial tiene la incógnita en el exponente."),
        bloque("ejemplo_resuelto", "Ejemplos:", katex="2^{x} = 16"),
        bloque("regla", "“Si dos potencias de la misma base son iguales, sus exponentes también lo son”.",
               katex="a^{m} = a^{n} \\Rightarrow m = n"),
        bloque("definicion", "siendo: a > 0 y a ≠ 1"),
        bloque("ejemplo_resuelto", "Ejemplos:", katex="7^{x} = 7^{3} \\Rightarrow x = 3"),
        bloque("ejemplo_resuelto", "Ejemplos:", katex="2^{x+1} = 2^{5} \\Rightarrow x = 4"),
        bloque("ejemplo_resuelto", "1. Resuelve:", katex="3^{x} = 729", respuesta="6", pasos=[
            ("3^{x} = 729 \\Rightarrow 3^{x} = 3^{6}", "Expresamos 729 como potencia de 3."), ("x = 6", "")]),
        bloque("ejemplo_resuelto", "2. Resuelve:", katex="2^{x} = (16)^{3}", respuesta="12", pasos=[
            ("2^{x} = (2^{4})^{3}", "Base 2."), ("2^{x} = 2^{12} \\Rightarrow x = 12", "")]),
        bloque("ejemplo_resuelto", "3. Resuelve:", katex="25^{x-2} = 5^{x+3}", respuesta="7", pasos=[
            ("(5^{2})^{x-2} = 5^{x+3}", "Base 5."), ("2x - 4 = x + 3", ""), ("x = 7", "")]),
    ]}
    p2 = {"pagina": 22, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Resolver:", katex=k, alternativas=True) for k in (
            "2^{x} = 48", "7^{x} = (49)^{4}", "2^{x} = (2)(4)(8)", "3^{x} = (9)^{2}(3)", "10^{x} = (10)^{3}(100)^{2}",
            "9^{x-2} = 3^{x+2}", "3^{x} \\cdot 3^{x+1} = 243", "4^{2x-1} = 8^{x+1}", "125^{x+1} = 25^{2x}",
            "16^{x+1} = 4^{3x-1}", "2^{x+5} = 4^{x+1}",
        )
    ]}
    return [p1, p2]


@pytest.fixture(scope="module")
def capitulo():
    return armar_capitulo(paginas_ecuaciones(), DatosCapitulo(numero=4), cargar_catalogo(CATALOGO), POLITICA)


def test_capitulo_completo_y_valido(capitulo):
    r = capitulo.resumen
    assert r["metodos"] >= 1 and r["procedimientos"] >= 3 and r["ejercicios"] >= 9, r
    assert all(r["ejercicios_por_nivel"][n] >= 3 for n in ("Básico", "Intermedio", "Avanzado")), r
    assert r["plantillas"] >= 3, r
    otros = [h for h in capitulo.informe["hallazgos"] if h["codigo"] != "revision_humana_pendiente"]
    assert not [h for h in otros if h["severidad"] == "error"], otros


def test_metodo_con_la_regla_y_sus_ejemplos(capitulo):
    m = capitulo.paquete["metodos"][0]
    assert m["titulo"] == "Igualdad de potencias de la misma base", m
    assert m["formula_katex"] == "7^{x} = 7^{3} \\implies x = 3"
    assert m["ejemplo_katex"] == "2^{x + 1} = 2^{5} \\implies x = 4"
    assert "“" not in m["explicacion_avatar"] and "equis vale 4" in m["locucion_avatar"]


def test_procedimientos_paso_a_paso(capitulo):
    procs = capitulo.paquete["procedimientos"]
    enunciados = [p["enunciado_katex"] for p in procs]
    assert "25^{x - 2} = 5^{x + 3}" in enunciados, enunciados
    p = next(p for p in procs if p["enunciado_katex"] == "25^{x - 2} = 5^{x + 3}")
    assert [s["formula_katex"] for s in p["pasos"]] == ["(5^{2})^{x - 2} = 5^{x + 3}", "5^{2x - 4} = 5^{x + 3}",
                                                       "2x - 4 = x + 3", "x = 7"]
    assert p["ahora_tu"]["respuesta_correcta"] == str(E.resolver(E.analizar(p["ahora_tu"]["enunciado_katex"])))


def test_errata_del_libro_se_informa(capitulo):
    d = next(d for d in capitulo.descartes if d.get("detalle") == "2^{x} = 48")
    assert "errata" in d["motivo"]


def test_respuestas_del_banco(capitulo):
    for e in capitulo.paquete["ejercicios"]:
        if not e["es_plantilla"]:
            assert Fraction(e["respuesta_correcta"]) == E.resolver(E.analizar(e["enunciado_katex"])), e
            assert e["locucion_avatar"].startswith("Resuelve:") and "equis" in e["locucion_avatar"]


def test_plantilla_con_a_b_c_desde_un_ejemplo_del_libro(capitulo):
    """El cliente pide al menos una plantilla con {a}, {b}, {c} (T23)."""
    tres = [e for e in capitulo.paquete["ejercicios"] if e["es_plantilla"] and set(e["variables"]) == {"a", "b", "c"}]
    assert tres, [e["enunciado_katex"] for e in capitulo.paquete["ejercicios"] if e["es_plantilla"]]
    p = E.plantilla(E.analizar("2^{x+1} = 2^{5}"))
    assert p is not None and p.enunciado == "{a}^{x + {c}} = {a}^{{b}}" and p.formula == "{b} - {c}", p
