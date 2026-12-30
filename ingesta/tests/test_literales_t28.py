"""T28 · Ecuaciones literales (cap. «Ecuación de primer grado II»).

«Resuelve en x: 3x + m + 1 = 2x + 2m» → x = m − 1. La incógnita es x; las
demás letras (a, b, m, n…) son parámetros. y y z siguen siendo incógnitas:
«x + y = 3» no es una ecuación literal sino de dos incógnitas.
Ejemplos genéricos, no del libro.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica
from extraccion import algebra as AL
from extraccion.capitulo import DatosCapitulo, armar_capitulo
from verificador.verificar import verificar_ejercicio

CATALOGO = Path(__file__).resolve().parents[1] / "demo-catalogo-sintetico.json"
POLITICA = Politica(aislamiento=False)


def ok(enunciado, respuesta):
    return verificar_ejercicio({"enunciado": enunciado, "respuesta": respuesta})


# ── Verificador ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("enunciado,respuesta", [
    ("5x + p = 4x + 3p", "2p"),
    ("5x + p = 4x + 3p", "x = 2p"),
    ("q(x - q) + r(x - r) = 2q r", "q + r"),
    ("(x + r)(x + q) = x^2", "-q r/(q + r)"),
    ("k x = 7", "7/k"),
])
def test_ecuacion_literal_verificada(enunciado, respuesta):
    r = ok(enunciado, respuesta)
    assert r.ok, r.motivo


def test_ecuacion_literal_con_respuesta_equivocada():
    r = ok("5x + p = 4x + 3p", "3p")
    assert not r.ok and r.codigo == "respuesta_incorrecta"


@pytest.mark.parametrize("enunciado,motivo", [
    ("x^2 + p = 0", "primer grado"),           # cuadrática literal: no se admite
    ("p x = p x + 2", "solución única"),         # el coeficiente de x se anula
    ("x + y = 3", "una incógnita"),             # y es incógnita, no parámetro
])
def test_ecuacion_literal_no_admitida(enunciado, motivo):
    r = ok(enunciado, "1")
    assert not r.ok and motivo in r.motivo, r.motivo


def test_plantilla_literal_verificada_por_fuerza_bruta():
    r = verificar_ejercicio({"es_plantilla": True, "enunciado": "5x + p + {a} = 4x + 3p", "formula_respuesta": "2p - {a}",
                             "variables": {"a": [2, 3, 5]}})
    assert r.ok and r.combinaciones_verificadas == 3


# ── Álgebra: lectura, respuesta, voz, variantes ─────────────────────────────

def test_analiza_ecuacion_literal():
    item = AL.analizar("5x+p=4x+3p")
    assert item.tipo == "ecuacion" and item.literal and item.respuesta == "2 p"
    assert "pe" in AL.locucion(item)


def test_respuesta_literal_en_una_sola_fraccion():
    assert AL.analizar("5x+q+2r=q+r").respuesta == "- \\frac{r}{5}"
    assert AL.analizar("5x+q=2r").respuesta == "\\frac{2 r - q}{5}"
    assert AL.analizar("2x+5q=x+2p+q").respuesta == "2 p - 4 q"


def test_voz_de_respuesta_con_parametro_en_el_denominador():
    import sympy as sp
    q, r = sp.symbols("q r")
    assert "fracción" in AL.voz(-q * r / (q + r))


def test_variante_literal_sigue_siendo_literal():
    item = AL.analizar("5x+p+2=4x+3p")
    v = AL.variante(item, 2)
    assert v is not None and v.literal and AL._compacto(v.katex) != AL._compacto(item.katex)


def test_plantilla_literal_apta_para_la_app():
    p = AL.plantilla(AL.analizar("5x+p+2=4x+3p"))
    assert p is not None and AL.apta_para_la_app(p.formula) and "p" in p.formula


# ── Capítulo ─────────────────────────────────────────────────────────────────

def bloque(tipo, texto=None, katex=None, pasos=()):
    return {"tipo": tipo, "texto": texto, "katex": katex,
            "pasos": [{"katex": k, "explicacion": e} for k, e in pasos], "respuesta": None,
            "nivel": None, "parafraseado": False, "alternativas_omitidas": False, "grafico": None}


def paginas_literales() -> list[dict]:
    ejercicios = ["5x+p+2=4x+3p", "6x+3q=4x+7", "3x+p+q+2x=4q+2p", "2(x+p)=7p+3", "4(x-q)=2x+6",
                  "7x+2p=5x+4p+6", "3x+q+5=x+3q", "5(x+p)=3x+9p"]
    return [{"pagina": 40, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "ECUACIONES LITERALES"),
        bloque("definicion", "Ecuación literal: además de la incógnita x, tiene otras letras que se tratan como números."),
        bloque("ejemplo_resuelto", "Resuelve en x.", "4x+2p=3x+5p", pasos=[("4x-3x=5p-2p", "Agrupamos"), ("x=3p", "Reducimos")]),
    ]}, {"pagina": 41, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Resuelve en x.", k) for k in ejercicios
    ]}]


def test_capitulo_de_ecuaciones_literales_es_importable():
    b = armar_capitulo(paginas_literales(), DatosCapitulo(numero=14), cargar_catalogo(CATALOGO), POLITICA)
    r = b.resumen
    assert r["metodos"] >= 1 and r["procedimientos"] >= 3, r
    assert r["ejercicios"] >= 9 and r["plantillas"] >= 3, r
    errores = [h for h in b.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    assert not errores, errores
    for e in b.paquete["ejercicios"]:
        if e["es_plantilla"]:
            assert AL.apta_para_la_app(e["formula_respuesta"]), e
