"""T35 · La matemática que el modelo deja en el texto se rescata.

Kim (30-12-2026, caps. 10 y 11, lectura con gemini-2.5-flash-lite): el capítulo
10 salía con 0 métodos y 0 ejercicios, y el 11 con 0 métodos. Ese modelo deja
`katex` vacío y escribe la fórmula en el texto con símbolos Unicode, pone la
expresión de partida de un ejemplo como primer paso y marca como «ejercicio» los
ejemplos que traen su resolución.

Los enunciados de estas pruebas son propios (no son del libro).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica, validar_paquete
from extraccion.capitulo import DatosCapitulo, _titulo_aceptable, armar_capitulo, marcar_revisado
from extraccion.pagina import validar_pagina
from extraccion.rescate import matematica_del_texto, rescatar, unicode_a_katex

CATALOGO = Path(__file__).resolve().parent.parent / "demo-catalogo-sintetico.json"
POLITICA = Politica()


# ── 1. Del texto a KaTeX ────────────────────────────────────────────────────

def test_unicode_a_katex():
    assert unicode_a_katex("p² + q³ − 1") == "p^{2} + q^{3} - 1"
    assert unicode_a_katex("m · n") == "m \\cdot n"
    assert unicode_a_katex("x¹⁰") == "x^{10}"


@pytest.mark.parametrize("texto, esperado", [
    ("Si p + q = 9 y pq = 4, calcula p² + q².", "p + q = 9,\\; pq = 4,\\; p^{2} + q^{2}"),
    # la «y» de «p + y» es una variable, no la conjunción
    ("Si p + y = 5 y py = 6, calcula K = p² + y².", "p + y = 5,\\; py = 6,\\; K = p^{2} + y^{2}"),
    # el modelo perdió la coma entre las dos condiciones
    ("6. Si u² + v² = 7² uv = 3(5) calcula W = u + v (u > v > 0)",
     "u^{2} + v^{2} = 7^{2},\\; uv = 3(5),\\; W = u + v\\; (u>v>0)"),
    ("Si u² + v² = 20 u - v = 2, calcula T = uv.", "u^{2} + v^{2} = 20,\\; u - v = 2,\\; T = uv"),
    ("Luego de factorizar:\nQ(x) = 6x^4 + 9x^2, indica el número de factores primos.", "Q(x) = 6x^4 + 9x^2"),
    ("Factoriza e indica la suma de coeficientes: R(x, y) = x(y + 2) + 3(y + 2)", "R(x, y) = x(y + 2) + 3(y + 2)"),
])
def test_matematica_del_texto(texto, esperado):
    assert matematica_del_texto(texto) == esperado


@pytest.mark.parametrize("texto", [
    "Se denomina así al proceso inverso a la multiplicación.",
    "Factor o Divisor",
    "2' AGRUPACIÓN DE TÉRMINOS",
    "Reemplazando: (4)² = 20 - 2T",  # trozo de una resolución, no un enunciado
])
def test_sin_matematica_no_se_inventa(texto):
    assert matematica_del_texto(texto) is None


def test_ejemplo_con_la_expresion_como_primer_paso():
    texto, katex, pasos = rescatar("ejemplo_resuelto", "Ejemplo:", None, [
        {"katex": "E = 4x^3 + 6x^2", "explicacion": None},
        {"katex": "E = 2x^2(2x + 3)", "explicacion": "Factor común."},
    ])
    assert katex == "E = 4x^3 + 6x^2" and [p["katex"] for p in pasos] == ["E = 2x^2(2x + 3)"]


def test_frase_en_el_campo_de_la_formula_pasa_a_la_explicacion():
    _, katex, pasos = rescatar("ejemplo_resuelto", None, "E = 9mn + 6mp", [
        {"katex": '"3" es divisor común de los coeficientes', "explicacion": None},
        {"katex": "E = 3m(3n + 2p)", "explicacion": None},
    ])
    assert katex == "E = 9mn + 6mp" and [p["katex"] for p in pasos] == ["E = 3m(3n + 2p)"]


def test_ejemplo_con_enunciado_en_el_texto_conserva_todos_los_pasos():
    _, katex, pasos = rescatar("ejemplo_resuelto", "Ejemplo: Si p + q = 5 y pq = 3, calcula K = p² + q². Sabemos que…", None, [
        {"katex": "(p+q)^2 = p^2 + q^2 + 2pq", "explicacion": None},
        {"katex": "K = 19", "explicacion": None},
    ])
    assert katex == "p + q = 5,\\; pq = 3,\\; K = p^{2} + q^{2}" and len(pasos) == 2


def test_la_lectura_con_katex_no_cambia():
    assert rescatar("ejercicio", "Factoriza:", "x^{2} + 3x", []) == ("Factoriza:", "x^{2} + 3x", [])


def test_ejercicio_con_resolucion_es_ejemplo_resuelto():
    crudo = json.dumps({"pagina": 31, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        {"tipo": "ejercicio", "texto": "Factoriza:", "katex": "ax + 2a + bx + 2b",
         "pasos": [{"katex": "a(x + 2) + b(x + 2)"}, {"katex": "(x + 2)(a + b)"}]}]})
    contenido, avisos = validar_pagina(crudo, 31)
    assert contenido["bloques"][0]["tipo"] == "ejemplo_resuelto" and len(contenido["bloques"][0]["pasos"]) == 2
    assert avisos == []


def test_titulo_que_empieza_como_definicion_no_se_acepta():
    assert not _titulo_aceptable("Se denomina así")
    assert not _titulo_aceptable("Es aquel polinomio de grado")
    assert _titulo_aceptable("Multiplicar polinomios")


# ── 2. Un capítulo leído así se arma entero ─────────────────────────────────

def _b(tipo, texto=None, katex=None, pasos=None, respuesta=None):
    return {"tipo": tipo, "texto": texto, "katex": katex, "respuesta": respuesta, "nivel": None,
            "parafraseado": False, "alternativas_omitidas": False, "pasos": pasos or [], "grafico": None}


def paginas_valor_numerico_en_texto() -> list[dict]:
    """Capítulo de valor numérico leído como flash-lite: fórmulas sólo en el texto."""
    return [{"pagina": 60, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        _b("titulo", "Valor numérico con productos notables"),
        _b("definicion", "VALOR NUMÉRICO Es el número que resulta de reemplazar las letras por números."),
        _b("ejemplo_resuelto", "Ejemplo: Si p + q = 5 y pq = 3, calcula K = p² + q². Sabemos que: (p + q)² = p² + q² + 2pq",
           pasos=[{"katex": "(p+q)^2 = p^2 + q^2 + 2pq"}, {"katex": "(5)^2 = K + 2(3)"}, {"katex": "K = 19"}],
           respuesta="K = 19"),
        _b("ejemplo_resuelto", "Ejemplo: Si p - q = 3 y pq = 2, calcula L = p² + q².",
           pasos=[{"katex": "(p-q)^2 = p^2 + q^2 - 2pq"}, {"katex": "(3)^2 = L - 2(2)"}, {"katex": "L = 13"}],
           respuesta="L = 13"),
    ]}, {"pagina": 61, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        _b("ejercicio", "Si u + v = 6 y uv = 5, calcula u² + v²."),
        _b("ejercicio", "Si u - v = 2 y uv = 8, calcula u² + v²."),
        _b("ejercicio", "Si r + s = 7 y rs = 10, calcula r² + s²."),
        _b("ejercicio", "Si r - s = 1 y rs = 12, calcula N = r² + s²."),
    ]}]


def test_capitulo_con_formulas_en_el_texto_tiene_metodos_y_ejercicios():
    b = armar_capitulo(paginas_valor_numerico_en_texto(), DatosCapitulo(numero=10), cargar_catalogo(CATALOGO), POLITICA)
    r = b.resumen
    assert r["metodos"] >= 1 and r["ejercicios"] >= 9 and r["procedimientos"] >= 3, r
    assert all(r["ejercicios_por_nivel"][n] >= 3 for n in ("Básico", "Intermedio", "Avanzado")), r
    marcar_revisado(b.paquete)
    informe = validar_paquete(b.paquete, cargar_catalogo(CATALOGO), POLITICA).a_dict()
    assert informe["ok"] and informe["importable"], [h for h in informe["hallazgos"] if h["severidad"] == "error"]
