"""T26 — Banco anti-plagio (decisión del cliente, 2026-12-21).

«No copiar ejercicios literales: los ejercicios del PDF sólo sirven como
referencia para extraer plantillas parametrizadas […] Marcar las variantes
generadas como plantillas (es_plantilla), validarlas con SymPy/KaTeX y dejarlas
con revision_humana pendiente.» Y: «el procedimiento sí se puede copiar».

Estas pruebas comprueban, con los capítulos de T23 (operaciones), T24
(potenciación) y T25 (ecuaciones exponenciales), que:

* ningún ítem del banco ni ningún «Ahora tú» es un enunciado del libro;
* ninguna combinación de valores de una plantilla reproduce el del libro;
* cada ítem generado queda con revisión humana pendiente y dice su origen;
* el paquete sigue siendo válido (salvo la revisión) y con los tres niveles.
"""

from __future__ import annotations

import itertools
import re
from fractions import Fraction
from pathlib import Path

import pytest

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica
from extraccion import aritmetica as A
from extraccion import ecuaciones as E
from extraccion.capitulo import DatosCapitulo, _bloques, _Ensamblador, armar_capitulo
from test_capitulo_t23 import paginas_sinteticas
from test_ecuaciones_t25 import paginas_ecuaciones
from test_potenciacion_t24 import paginas_potenciacion, paginas_segundo_informe, paginas_todo_combinado

CATALOGO = Path(__file__).resolve().parents[1] / "demo-catalogo-sintetico.json"
POLITICA = Politica(aislamiento=False)

CAPITULOS = {
    "operaciones": (paginas_sinteticas, 1),
    "potenciacion": (paginas_potenciacion, 2),
    "potenciacion_2": (paginas_segundo_informe, 2),
    "potenciacion_combinado": (paginas_todo_combinado, 2),
    "ecuaciones": (paginas_ecuaciones, 4),
}


def _compacto(t: str) -> str:
    t = t.replace("\\left", "").replace("\\right", "").replace("^x", "^{x}")
    return re.sub(r"\s+", "", t)


def _instancias(ej: dict):
    nombres = list(ej["variables"])
    for combinacion in itertools.product(*(ej["variables"][n] for n in nombres)):
        texto = ej["enunciado_katex"]
        for n, v in zip(nombres, combinacion):
            texto = texto.replace("{" + n + "}", str(v))
        yield texto


@pytest.fixture(scope="module", params=list(CAPITULOS))
def caso(request):
    paginas, numero = CAPITULOS[request.param]
    datos = DatosCapitulo(numero=numero)
    moldes = _Ensamblador(datos, None).candidatos(_bloques(paginas()))
    borrador = armar_capitulo(paginas(), datos, cargar_catalogo(CATALOGO), POLITICA)
    return borrador, {_compacto(c.katex) for c in moldes}


def test_ningun_item_del_banco_es_del_libro(caso):
    borrador, del_libro = caso
    assert del_libro, "el capítulo de prueba trae ejercicios"
    for ej in borrador.paquete["ejercicios"]:
        if ej["es_plantilla"]:
            for texto in _instancias(ej):
                assert _compacto(texto) not in del_libro, (ej["enunciado_katex"], texto)
        else:
            assert _compacto(ej["enunciado_katex"]) not in del_libro, ej["enunciado_katex"]


def test_ningun_ahora_tu_es_del_libro(caso):
    borrador, del_libro = caso
    for p in borrador.paquete["procedimientos"]:
        assert _compacto(p["ahora_tu"]["enunciado_katex"]) not in del_libro, p["ahora_tu"]


def test_cada_item_generado_queda_pendiente_y_dice_su_origen(caso):
    borrador, _ = caso
    for ej in borrador.paquete["ejercicios"]:
        marca = ej.get("revision_humana")
        assert marca and marca["pendiente"], ej
        assert any("sólo sirvió de molde" in m for m in marca["motivos"]), marca


def test_banco_valido_con_plantillas_y_tres_niveles(caso):
    borrador, _ = caso
    r = borrador.resumen
    assert r["plantillas"] >= 3, r
    assert 3 <= r["ejercicios"] <= 12, r
    assert any(len(e.get("variables") or {}) >= 3 for e in borrador.paquete["ejercicios"]), "falta una con {a},{b},{c}"
    otros = [h for h in borrador.informe["hallazgos"] if h["codigo"] != "revision_humana_pendiente"]
    assert not [h for h in otros if h["severidad"] == "error"], otros


def test_capitulos_reales_con_los_tres_niveles():
    for nombre in ("operaciones", "potenciacion", "potenciacion_combinado", "ecuaciones"):
        paginas, numero = CAPITULOS[nombre]
        b = armar_capitulo(paginas(), DatosCapitulo(numero=numero), cargar_catalogo(CATALOGO), POLITICA)
        niveles = b.resumen["ejercicios_por_nivel"]
        assert all(niveles[n] >= 3 for n in niveles), (nombre, niveles)


# ── Generadores ──

@pytest.mark.parametrize("texto", ["2^{3} \\cdot 2^{2} - 30", "24 \\div 6 + 5 \\times (7 - 2)", "(-3)^{4} + 5^{2} - 7"])
def test_plantilla_aritmetica_sin_valores_del_libro(texto):
    nodo = A.analizar(texto)
    p = A.plantilla(nodo, sin_original=True)
    assert p is not None
    originales = [int(n.valor) for n in A.numeros(nodo) if A.es_entero_positivo(n)]
    for nombre, valores in p.variables.items():
        assert len(valores) >= 2, p.variables
    assert all(_compacto(t) != _compacto(A.a_katex(nodo)) for t in _instancias(
        {"enunciado_katex": p.enunciado, "variables": p.variables}))
    assert originales  # el molde tenía números que se cambiaron


@pytest.mark.parametrize("texto", ["2^{x+1} = 2^{5}", "9^{x-1} = 27^{x-2}", "5^{x-1} = 5^{6}", "7^{x} = 49^{2}"])
def test_plantilla_de_ecuacion_sin_valores_del_libro(texto):
    ec = E.analizar(texto)
    p = E.plantilla(ec, sin_original=True)
    assert p is not None
    for t in _instancias({"enunciado_katex": p.enunciado, "variables": p.variables}):
        assert _compacto(t) != _compacto(E.katex(ec)), t
        x = E.resolver(E.analizar(t.replace("^x", "^{x}")))
        assert x.denominator == 1


def test_sin_original_por_defecto_no_cambia():
    # Las plantillas existentes (T23) siguen incluyendo el valor del libro si no se pide lo contrario.
    p = A.plantilla(A.analizar("24 \\div 6 + 5 \\times (7 - 2)"))
    assert any(5 in v or 7 in v for v in p.variables.values())


def test_variante_con_fraccion_para_el_banco():
    nodo = A.analizar("5^{-1}")
    assert A.variar(nodo, 1) is None or A.valor(A.variar(nodo, 1)).denominator == 1
    v = A.variar(nodo, 1, enteros=False)
    assert v is not None and A.a_katex(v) != "5^{-1}"
    assert A.valor(v) == Fraction(1, A.valor(v).denominator)  # sigue siendo 1/n
