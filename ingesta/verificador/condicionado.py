"""Valor numérico con condiciones (cap. «Productos notables III»).

Un enunciado da dos condiciones sobre dos letras y pide el valor de una
expresión, separados por «;» (o «,»):

    a + b = 3;\\ a b = 2;\\ M = a^2 + b^2            → 5
    x^2 + y^2 = 25;\\ x y = 12;\\ R = x + y;\\ x > y > 0 → 7

Las incógnitas son las dos letras de lo que se pide (sin el nombre, «M»); las
demás letras de las condiciones son parámetros («a − b = n; ab = n²» → 3n²).
Se resuelven las condiciones (también con soluciones complejas: «m + n = 3,
mn = 4» da m² + n² = 1) y el valor pedido debe ser ÚNICO en todas las
soluciones; una desigualdad («x > y > 0») elige entre soluciones reales.

En una cadena (procedimiento), cada paso es una igualdad con las incógnitas,
los parámetros y el nombre (que vale lo que se pide): es válido si se cumple en
todas las soluciones admitidas.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import sympy as sp

from .base import ErrorMatematico, ErrorNoSoportado, ErrorSintaxis, ErrorVerificacion, Limites

_RE_SEPARADOR = re.compile(r";|,(?![^{(]*[})])|\\qquad|\\quad")
_RE_ESPACIOS = re.compile(r"\\[,;:! ]|\\ ")
_RE_NOMBRE = re.compile(r"^\s*([A-Z])\s*=\s*(?!=)")
_RE_DESIGUALDAD = re.compile(r"^\s*\(?\s*([a-z])\s*([<>])\s*([a-z])\s*(?:([<>])\s*(-?\d+))?\s*\)?\s*$")


class ErrorPasoFalso(ErrorVerificacion):
    codigo = "enunciado_falso"


def _limpio(texto: str) -> str:
    return re.sub(r"\s+", " ", _RE_ESPACIOS.sub(" ", texto)).strip()


def piezas(texto: str) -> list[str]:
    """Separa por «;», «,» de nivel superior (no dentro de llaves o paréntesis) y `\\quad`.
    «R = x + y (x > y > 0)»: la desigualdad entre paréntesis es otra pieza."""
    salida: list[str] = []
    for p in _RE_SEPARADOR.split(_limpio(texto)):
        p = p.strip()
        if not p:
            continue
        m = re.match(r"^(.*?)\s*(\(\s*[a-z]\s*[<>][^()]*\))\s*$", p)
        if m and "=" in m.group(1):
            salida.extend([m.group(1).strip(), m.group(2).strip()])
        else:
            salida.append(p)
    return salida


def es_condicionado(texto: object) -> bool:
    """¿Dos condiciones («=») y lo que se pide (con o sin nombre), quizá una desigualdad?"""
    if not isinstance(texto, str) or "x_" in texto:
        return False
    p = piezas(texto)
    if not 3 <= len(p) <= 4:
        return False
    if len(p) == 4 and not _RE_DESIGUALDAD.match(p[3]):
        return False
    condiciones, pedido = p[:2], p[2]
    return all(c.count("=") == 1 and "<" not in c and ">" not in c for c in condiciones) and (
        "=" not in pedido or _RE_NOMBRE.match(pedido) is not None)


@dataclass(frozen=True)
class Condicionado:
    texto: str
    condiciones: tuple            # Relacion de cada condición
    incognitas: tuple[sp.Symbol, sp.Symbol]
    parametros: frozenset
    nombre: str | None
    pedido_texto: str             # lo que se pide (sin el nombre)
    pedido: sp.Expr
    soluciones: tuple[dict, ...]  # las admitidas (tras la desigualdad)
    valor: sp.Expr


def _desigualdad(texto: str) -> tuple:
    m = _RE_DESIGUALDAD.match(texto)
    if m is None:
        raise ErrorSintaxis("la condición extra debe ser una desigualdad como «x > y» o «x > y > 0»")
    return m.groups()


def _cumple(sol: dict, desigualdad: tuple) -> bool:
    a, op1, b, op2, c = desigualdad
    va, vb = sol.get(sp.Symbol(a)), sol.get(sp.Symbol(b))
    if va is None or vb is None or not (va.is_real and vb.is_real):
        return False
    bien = (va > vb) if op1 == ">" else (va < vb)
    if op2:
        bien = bien and ((vb > int(c)) if op2 == ">" else (vb < int(c)))
    return bool(bien)


def _distintos(valores: list[sp.Expr]) -> list[sp.Expr]:
    salida: list[sp.Expr] = []
    for v in valores:
        if not any(sp.simplify(v - w) == 0 for w in salida):
            salida.append(v)
    return salida


def analizar_condicionado(texto: str, limites: Limites | None = None) -> Condicionado:
    from .normalizar import Relacion, analizar_enunciado, analizar_expresion

    lim = limites or Limites()
    if not es_condicionado(texto):
        raise ErrorSintaxis("no es un valor numérico con condiciones")
    p = piezas(texto)
    condiciones = []
    for c in p[:2]:
        rel = analizar_enunciado(c, lim)
        if not isinstance(rel, Relacion) or rel.op != "=":
            raise ErrorNoSoportado("cada condición debe ser una igualdad")
        condiciones.append(rel)
    nombre, pedido_texto = None, p[2]
    m = _RE_NOMBRE.match(pedido_texto)
    if m:
        nombre, pedido_texto = m.group(1), pedido_texto[m.end():].strip()
    pedido = analizar_expresion(pedido_texto, lim)
    incognitas = tuple(sorted(pedido.free_symbols, key=str))
    if len(incognitas) != 2:
        raise ErrorNoSoportado("lo que se pide debe usar exactamente dos letras (las de las condiciones)")
    libres = set().union(*((r.izquierda - r.derecha).free_symbols for r in condiciones))
    if not set(incognitas) <= libres or any(not (set(incognitas) & (r.izquierda - r.derecha).free_symbols)
                                            for r in condiciones):
        raise ErrorNoSoportado("cada condición debe usar las letras de lo que se pide")
    parametros = frozenset(libres - set(incognitas))
    if len(parametros) > 1:
        raise ErrorNoSoportado("las condiciones admiten a lo sumo un parámetro")
    try:
        soluciones = sp.solve([sp.expand(r.izquierda - r.derecha) for r in condiciones], list(incognitas), dict=True)
    except (NotImplementedError, ValueError) as e:
        raise ErrorNoSoportado("no se pudieron resolver las condiciones") from e
    soluciones = [s for s in soluciones if set(s) == set(incognitas)]
    if not soluciones:
        raise ErrorMatematico("las condiciones no tienen solución")
    if len(p) == 4:
        if parametros:
            raise ErrorNoSoportado("una desigualdad con parámetros no se puede decidir")
        desigualdad = _desigualdad(p[3])
        if {desigualdad[0], desigualdad[2]} != {str(v) for v in incognitas}:
            raise ErrorNoSoportado("la desigualdad debe comparar las dos letras")
        soluciones = [s for s in soluciones if _cumple(s, desigualdad)]
        if not soluciones:
            raise ErrorMatematico("ninguna solución cumple la desigualdad")
    valores = _distintos([sp.simplify(pedido.subs(s)) for s in soluciones])
    if len(valores) != 1:
        raise ErrorNoSoportado("las condiciones no determinan un único valor (falta una condición como «x > y»)")
    valor = sp.nsimplify(valores[0]) if not valores[0].free_symbols else sp.factor(valores[0])
    if valor.has(sp.I) or valor.has(sp.zoo, sp.nan) or (valor.free_symbols - parametros):
        raise ErrorMatematico("el valor pedido no es un número real")
    return Condicionado(texto, tuple(condiciones), incognitas, parametros, nombre, pedido_texto, pedido,
                        tuple(soluciones), valor)


def formatear(c: Condicionado) -> str:
    return sp.latex(c.valor)


def _valor_respuesta(texto: str, c: Condicionado, lim: Limites) -> sp.Expr:
    from .normalizar import analizar_expresion

    t = _limpio(texto)
    if "=" in t:
        t = t.rsplit("=", 1)[1]
    v = analizar_expresion(t, lim)
    if v.free_symbols - c.parametros:
        raise ErrorSintaxis("la respuesta sólo puede usar los parámetros del enunciado")
    return v


def comprobar(enunciado: str, respuesta: object, limites: Limites | None = None) -> tuple[bool, str]:
    from .normalizar import expresiones_iguales

    lim = limites or Limites()
    c = analizar_condicionado(enunciado, lim)
    if not isinstance(respuesta, str):
        raise ErrorSintaxis("la respuesta debe ser un texto")
    return expresiones_iguales(_valor_respuesta(respuesta, c, lim), c.valor), formatear(c)


def analizar_respuesta_condicionada(respuesta: str, limites: Limites | None = None) -> None:
    from .normalizar import analizar_expresion

    t = _limpio(respuesta)
    analizar_expresion(t.rsplit("=", 1)[1] if "=" in t else t, limites or Limites())


# ── Pasos de un procedimiento ───────────────────────────────────────────────


def _proposicion(c: Condicionado, texto: str, lim: Limites):
    from .normalizar import analizar_proposicion

    t = _limpio(texto)
    if c.nombre:  # el nombre vale lo que se pide
        t = re.sub(rf"(?<![A-Za-z\\]){c.nombre}(?![A-Za-z])", lambda _: f"({c.pedido_texto})", t)
    return analizar_proposicion(t, lim)


def comprobar_paso(c: Condicionado, texto: str, limites: Limites | None = None) -> None:
    """Válido si todos sus miembros valen lo mismo en cada solución admitida."""
    lim = limites or Limites()
    prop = _proposicion(c, texto, lim)
    if prop.op != "=":
        raise ErrorNoSoportado("cada paso debe ser una igualdad")
    libres = set().union(*(m.free_symbols for m in prop.terminos))
    if not libres <= set(c.incognitas) | set(c.parametros):
        raise ErrorNoSoportado("el paso usa letras que no son del enunciado")
    for sol in c.soluciones:
        valores = [sp.simplify(m.subs(sol)) for m in prop.terminos]
        for x, y in zip(valores, valores[1:]):
            if sp.simplify(x - y) != 0:
                raise ErrorPasoFalso("el paso no se cumple con las condiciones del enunciado")


def concluye(c: Condicionado, texto: str, limites: Limites | None = None) -> bool:
    """¿El último paso da el valor pedido? («M = 5», o el último miembro igual al valor)."""
    from .normalizar import expresiones_iguales

    try:
        prop = _proposicion(c, texto, limites or Limites())
    except ErrorVerificacion:
        return False
    ultimo = prop.terminos[-1]
    primero = re.sub(r"\s+", "", _limpio(texto).split("=", 1)[0])
    da_nombre = (c.nombre is not None and primero == c.nombre) or sp.simplify(prop.terminos[0] - c.pedido) == 0
    return (da_nombre and not (ultimo.free_symbols - c.parametros) and expresiones_iguales(ultimo, c.valor))
