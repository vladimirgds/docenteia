"""Sistemas de ecuaciones lineales 2×2 (cap. «Sistema de ecuaciones lineales»).

Un enunciado `\\begin{cases} x + y = 6 \\\\ x - y = 2 \\end{cases}` es un
sistema en **x** e **y**: cada fila es una igualdad de primer grado y el
sistema debe tener **una** solución. La respuesta es el par ordenado; se
admiten `(4, 2)`, `(4; 2)`, `\\{(4; 2)\\}` y `x = 4, y = 2` (en cualquier
orden). Fuera de un sistema, `(4, 2)` sigue siendo un intervalo.

En una cadena de implicaciones, cada paso de un sistema es otro sistema
(`{2x = 8, x + y = 6} ⇒ {x = 4, x + y = 6} ⇒ {x = 4, y = 2}`): el paso es
válido si la solución del anterior cumple todas las filas del siguiente.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import sympy as sp

from .base import ErrorNoSoportado, ErrorSintaxis, Limites

_RE_SISTEMA = re.compile(r"^\s*\$?\s*\\begin\{cases\}(?P<cuerpo>.*)\\end\{cases\}\s*\$?\s*$", re.S)
_X, _Y = sp.Symbol("x"), sp.Symbol("y")


def es_sistema(texto: object) -> bool:
    return isinstance(texto, str) and _RE_SISTEMA.match(texto) is not None


def filas(texto: str) -> list[str]:
    """Las ecuaciones del sistema (sin `&` de alineación)."""
    m = _RE_SISTEMA.match(texto)
    if m is None:
        raise ErrorSintaxis("no es un sistema de ecuaciones")
    salida = [f.replace("&", " ").strip() for f in re.split(r"\\\\", m.group("cuerpo"))]
    salida = [f for f in salida if f]
    if not 2 <= len(salida) <= 3:
        raise ErrorNoSoportado("el sistema debe tener dos ecuaciones")
    return salida


@dataclass(frozen=True)
class Sistema:
    ecuaciones: tuple  # Relacion de cada fila
    solucion: tuple[sp.Expr, sp.Expr]


def analizar_sistema(texto: str, limites: Limites | None = None, exigir_lineal: bool = True) -> Sistema:
    """Analiza y resuelve; falla si no es un sistema lineal en x, y con solución única."""
    from .normalizar import Relacion, analizar_enunciado

    lim = limites or Limites()
    ecuaciones = []
    for fila in filas(texto):
        rel = analizar_enunciado(fila, lim)
        if not isinstance(rel, Relacion) or rel.op != "=":
            raise ErrorNoSoportado("cada fila del sistema debe ser una igualdad")
        libres = rel.izquierda.free_symbols | rel.derecha.free_symbols
        if not libres or not libres <= {_X, _Y}:
            raise ErrorNoSoportado("el sistema sólo admite las incógnitas x e y")
        if exigir_lineal:
            diferencia = sp.expand(rel.izquierda - rel.derecha)
            if sp.Poly(diferencia, _X, _Y).total_degree() != 1:
                raise ErrorNoSoportado("el sistema debe ser de primer grado")
        ecuaciones.append(rel)
    soluciones = sp.solve([sp.expand(r.izquierda - r.derecha) for r in ecuaciones], [_X, _Y], dict=True)
    if len(soluciones) != 1 or set(soluciones[0]) != {_X, _Y}:
        raise ErrorNoSoportado("el sistema no tiene una solución única")
    s = soluciones[0]
    return Sistema(tuple(ecuaciones), (sp.nsimplify(s[_X]), sp.nsimplify(s[_Y])))


def cumple(sistema: Sistema, punto: tuple[sp.Expr, sp.Expr]) -> bool:
    """¿El par cumple todas las filas del sistema?"""
    for rel in sistema.ecuaciones:
        valor = (rel.izquierda - rel.derecha).subs({_X: punto[0], _Y: punto[1]})
        if sp.simplify(valor) != 0:
            return False
    return True


_RE_PAR = re.compile(r"^\s*(?:\\\{|\{)?\s*(?:\\left)?\(\s*(?P<a>[^;,()]+(?:\([^()]*\)[^;,()]*)*)\s*[;,]\s*"
                     r"(?P<b>[^;,()]+(?:\([^()]*\)[^;,()]*)*)\s*(?:\\right)?\)\s*(?:\\\}|\})?\s*$")
_RE_ASIGNACION = re.compile(r"^\s*(?P<v>[xy])\s*=\s*(?P<valor>.+?)\s*$")


def analizar_par(texto: object, limites: Limites | None = None) -> tuple[sp.Expr, sp.Expr]:
    """Respuesta de un sistema: `(4, 2)`, `(4; 2)`, `\\{(4; 2)\\}` o `x = 4, y = 2`."""
    from .normalizar import analizar_expresion

    lim = limites or Limites()
    if not isinstance(texto, str) or not texto.strip():
        raise ErrorSintaxis("la respuesta de un sistema es un par ordenado")
    m = _RE_PAR.match(texto)
    if m:
        valores = (analizar_expresion(m.group("a"), lim), analizar_expresion(m.group("b"), lim))
    else:
        partes = [p for p in re.split(r"[;,]|\\quad", texto) if p.strip()]
        asignado: dict[str, sp.Expr] = {}
        for parte in partes:
            a = _RE_ASIGNACION.match(parte)
            if a is None or a.group("v") in asignado:
                raise ErrorSintaxis("la respuesta de un sistema es un par ordenado: (x; y) o «x = …, y = …»")
            asignado[a.group("v")] = analizar_expresion(a.group("valor"), lim)
        if set(asignado) != {"x", "y"}:
            raise ErrorSintaxis("la respuesta debe dar x e y")
        valores = (asignado["x"], asignado["y"])
    if any(v.free_symbols for v in valores):
        raise ErrorSintaxis("los valores del par deben ser numéricos")
    return valores


def formatear_par(punto: tuple[sp.Expr, sp.Expr]) -> str:
    return f"({sp.latex(punto[0])}; {sp.latex(punto[1])})"
