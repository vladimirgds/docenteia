"""Operaciones con las raíces de una ecuación cuadrática (cap. «Ecuación cuadrática III»).

Un enunciado junta la ecuación y lo que se pregunta, separados por «;» (o `\\quad`):

* **Valor** — `2x^2 - 3x + 7 = 0;\\ x_1 + x_2` pide la suma de raíces (3/2).
  También `M = x_1 + x_2 + x_1 x_2` (la letra mayúscula es sólo un nombre).
* **Condición** — `ax^2 - 8x + 4 = 0;\\ x_1 + x_2 = 2` pide el parámetro (a = 4):
  la ecuación lleva UNA letra además de x, y la condición la determina.

Lo que se pregunta debe ser **simétrico** en x₁ y x₂ (no depender de cuál raíz se
llama x₁): se reduce a la suma S = −b/a y al producto P = c/a (teorema de
Cardano–Vieta), sin calcular las raíces, que pueden ser complejas.

En una cadena (procedimiento), cada paso es una igualdad con x₁, x₂, el nombre
(M) o el parámetro: es válido si sus miembros valen lo mismo con la ecuación
del enunciado (y, en una condición, con el valor del parámetro que la cumple).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import sympy as sp
from sympy.polys.polyfuncs import symmetrize

from .base import ErrorMatematico, ErrorNoSoportado, ErrorSintaxis, ErrorVerificacion, Limites

_RE_RAIZ = re.compile(r"x_(?:\{\s*([12])\s*\}|([12]))")
_RE_SEPARADOR = re.compile(r";|\\qquad|\\quad")
_RE_ESPACIOS = re.compile(r"\\[,;:! ]|\\ ")
_RE_NOMBRE = re.compile(r"^\s*([A-Z])\s*=\s*(?!=)")
_X = sp.Symbol("x")
_S, _P = sp.Symbol("S"), sp.Symbol("P")
_LETRAS_RAIZ = ("u", "v", "w", "r", "s", "t", "p", "q")


class ErrorPasoFalso(ErrorVerificacion):
    codigo = "enunciado_falso"


def tiene_raices(texto: object) -> bool:
    return isinstance(texto, str) and _RE_RAIZ.search(texto) is not None


def _piezas(texto: str) -> list[str]:
    return [p.strip() for p in _RE_SEPARADOR.split(_RE_ESPACIOS.sub(" ", texto)) if p.strip()]


def es_vieta(texto: object) -> bool:
    """¿Ecuación cuadrática + pregunta sobre x₁, x₂, separadas por «;»?"""
    if not tiene_raices(texto):
        return False
    piezas = _piezas(texto)  # type: ignore[arg-type]
    return (len(piezas) == 2 and not tiene_raices(piezas[0]) and "=" in piezas[0]
            and tiene_raices(piezas[1]))


@dataclass(frozen=True)
class Vieta:
    ecuacion: str
    parametro: sp.Symbol | None
    a: sp.Expr
    b: sp.Expr
    c: sp.Expr
    raices: tuple[sp.Symbol, sp.Symbol]
    nombre: str | None            # «M» en `M = x_1 + x_2 + x_1 x_2`
    pregunta: str                  # lo que se pregunta, con las raíces ya como letras
    valor: sp.Expr | None          # pregunta de valor: el número
    soluciones: tuple[sp.Expr, ...]  # pregunta de condición: los valores del parámetro
    #: Letras de los coeficientes. Con una condición, sólo el parámetro; sin
    #: condición, la regla general (`a x^2 + b x + c = 0;\ x_1 + x_2` vale −b/a).
    letras: frozenset = frozenset()

    @property
    def es_condicion(self) -> bool:
        return self.parametro is not None


def _letras_raiz(texto: str) -> tuple[sp.Symbol, sp.Symbol]:
    usadas = set(re.findall(r"(?<![A-Za-z\\])[a-z](?![A-Za-z])", re.sub(r"\\[A-Za-z]+", " ", texto)))
    libres = [l for l in _LETRAS_RAIZ if l not in usadas]
    return sp.Symbol(libres[0]), sp.Symbol(libres[1])


def con_letras(texto: str, raices: tuple[sp.Symbol, sp.Symbol]) -> str:
    """`x_1 + x_2` → `(u) + (v)`: el analizador sólo admite variables de una letra."""
    return _RE_RAIZ.sub(lambda m: f"({raices[int(m.group(1) or m.group(2)) - 1]})", texto)


def _a_suma_producto(e: sp.Expr, raices: tuple[sp.Symbol, sp.Symbol]) -> sp.Expr:
    """Reescribe una expresión simétrica en x₁, x₂ con S = x₁ + x₂ y P = x₁x₂."""
    r1, r2 = raices
    if sp.simplify(e - e.subs({r1: r2, r2: r1}, simultaneous=True)) != 0:
        raise ErrorNoSoportado("lo que se pregunta depende de cuál raíz es x₁ (no es simétrico en x₁ y x₂)")
    numerador, denominador = sp.fraction(sp.together(e))
    partes = []
    for parte in (sp.expand(numerador), sp.expand(denominador)):
        simetrica, resto, definiciones = symmetrize(parte, r1, r2, formal=True)
        if resto != 0:
            raise ErrorNoSoportado("lo que se pregunta no se reduce a la suma y el producto de raíces")
        partes.append(simetrica.subs({s: (_S if d == r1 + r2 else _P) for s, d in definiciones}))
    return partes[0] / partes[1]


def _evaluar(v_raices: tuple[sp.Symbol, sp.Symbol], a: sp.Expr, b: sp.Expr, c: sp.Expr, e: sp.Expr) -> sp.Expr:
    reducida = _a_suma_producto(e, v_raices)
    return sp.simplify(reducida.subs({_S: -b / a, _P: c / a}))


def analizar_vieta(texto: str, limites: Limites | None = None) -> Vieta:
    from .normalizar import Relacion, analizar_enunciado, analizar_expresion, analizar_proposicion

    lim = limites or Limites()
    if not es_vieta(texto):
        raise ErrorSintaxis("no es una pregunta sobre las raíces de una ecuación cuadrática")
    ecuacion, pregunta = _piezas(texto)
    rel = analizar_enunciado(ecuacion, lim)
    if not isinstance(rel, Relacion) or rel.op != "=":
        raise ErrorNoSoportado("la primera parte debe ser la ecuación cuadrática")
    diferencia = sp.expand(rel.izquierda - rel.derecha)
    otras = diferencia.free_symbols - {_X}
    if _X not in diferencia.free_symbols:
        raise ErrorNoSoportado("la ecuación no tiene la incógnita x")
    if any(str(s) in "yz" for s in otras):
        raise ErrorNoSoportado("la ecuación sólo admite parámetros además de x (no otra incógnita)")
    parametro = next(iter(otras)) if len(otras) == 1 else None
    try:
        poli = sp.Poly(diferencia, _X)
    except sp.PolynomialError as e:
        raise ErrorNoSoportado("la ecuación no es polinómica en x") from e
    if poli.degree() != 2 or any(sp.Poly(k, *otras).total_degree() > 2 for k in poli.all_coeffs() if otras):
        raise ErrorNoSoportado("la ecuación no es cuadrática")
    a, b, c = (sp.expand(k) for k in poli.all_coeffs())
    if a == 0:
        raise ErrorNoSoportado("la ecuación no es cuadrática")

    raices = _letras_raiz(texto)
    nombre = None
    m = _RE_NOMBRE.match(pregunta)
    if m:
        nombre, pregunta = m.group(1), pregunta[m.end():]
    plano = con_letras(pregunta, raices)
    permitidas = set(raices)

    if "=" in plano:
        if parametro is None:
            raise ErrorNoSoportado("una condición sobre las raíces necesita UN parámetro que hallar")
        prop = analizar_proposicion(plano, lim)
        if prop.op != "=" or len(prop.terminos) != 2:
            raise ErrorNoSoportado("la condición debe ser una igualdad")
        izquierda, derecha = prop.terminos
        if not (izquierda.free_symbols | derecha.free_symbols) <= permitidas:
            raise ErrorNoSoportado("la condición sólo puede usar x₁, x₂ y números")
        g = sp.together(_evaluar(raices, a, b, c, izquierda) - _evaluar(raices, a, b, c, derecha))
        num, den = sp.fraction(g)
        candidatas = sp.solveset(sp.expand(num), parametro, sp.S.Reals)
        if not isinstance(candidatas, sp.FiniteSet):
            raise ErrorNoSoportado("la condición no determina el parámetro")
        validas = tuple(sorted(
            (sp.nsimplify(k) for k in candidatas
             if sp.simplify(a.subs(parametro, k)) != 0 and sp.simplify(den.subs(parametro, k)) != 0),
            key=lambda k: float(k)))
        if not validas:
            raise ErrorMatematico("ningún valor del parámetro cumple la condición")
        return Vieta(texto, parametro, a, b, c, raices, nombre, plano, None, validas, frozenset({parametro}))

    e = analizar_expresion(plano, lim)
    if not e.free_symbols or not e.free_symbols <= permitidas:
        raise ErrorNoSoportado("la pregunta debe usar x₁, x₂ y números")
    valor = _evaluar(raices, a, b, c, e)
    if valor.has(sp.zoo, sp.oo, -sp.oo, sp.nan) or (not otras and not valor.is_finite):
        raise ErrorMatematico("lo que se pregunta no tiene un valor finito")
    # Con letras en los coeficientes y sin condición, el valor es una expresión
    # (la regla general); como respuesta de un ejercicio sólo vale un número.
    return Vieta(texto, None, a, b, c, raices, nombre, plano, valor, (), frozenset(otras))


# ── Respuesta ───────────────────────────────────────────────────────────────


def _valores_respuesta(texto: str, lim: Limites) -> list[sp.Expr]:
    from .normalizar import analizar_expresion

    t = _RE_ESPACIOS.sub(" ", texto).strip()
    t = re.sub(r"^\\\{|\\\}$", "", t).strip()
    salida = []
    for parte in re.split(r",|;|\\vee|\\lor", t):
        parte = parte.strip()
        if not parte:
            continue
        if "=" in parte:
            parte = parte.rsplit("=", 1)[1]  # «a = 4», «M = 1», «x_1 + x_2 = 3/2»
        valor = analizar_expresion(parte, lim)
        if valor.free_symbols:
            raise ErrorSintaxis("la respuesta debe ser numérica")
        salida.append(valor)
    if not salida:
        raise ErrorSintaxis("respuesta vacía")
    return salida


def formatear(v: Vieta) -> str:
    if v.valor is not None:
        return sp.latex(v.valor)
    return ", ".join(sp.latex(k) for k in v.soluciones)


def comprobar(enunciado: str, respuesta: object, limites: Limites | None = None) -> tuple[bool, str]:
    from .normalizar import expresiones_iguales

    lim = limites or Limites()
    v = analizar_vieta(enunciado, lim)
    if not isinstance(respuesta, str):
        raise ErrorSintaxis("la respuesta debe ser un texto")
    dados = _valores_respuesta(respuesta, lim)
    esperados = [v.valor] if v.valor is not None else list(v.soluciones)
    ok = len(dados) == len(esperados) and all(
        any(expresiones_iguales(d, e) for e in esperados) for d in dados) and all(
        any(expresiones_iguales(d, e) for d in dados) for e in esperados)
    return ok, formatear(v)


def analizar_respuesta_vieta(respuesta: str, limites: Limites | None = None) -> None:
    """Sólo el formato (T1): números, o «a = 4»."""
    lim = limites or Limites()
    _valores_respuesta(respuesta, lim)


# ── Pasos de un procedimiento ───────────────────────────────────────────────


def _proposicion(v: Vieta, texto: str, lim: Limites):
    from .normalizar import analizar_proposicion

    t = _RE_ESPACIOS.sub(" ", texto)
    if v.nombre:  # «M = …»: el nombre vale lo que se pregunta
        t = re.sub(rf"(?<![A-Za-z\\]){v.nombre}(?![A-Za-z])", lambda _: f"({v.pregunta})", t)
    return analizar_proposicion(con_letras(t, v.raices), lim)


def _comprobar_ecuacion_equivalente(v: Vieta, terminos: list, libres: set) -> None:
    """Un paso con x (sin subíndice) es la misma ecuación reordenada: «2x² + x − 2 = 0»."""
    if len(terminos) != 2 or libres & set(v.raices) or not libres <= {_X} | set(v.letras):
        raise ErrorNoSoportado("un paso con x debe ser la misma ecuación, ordenada")
    diferencia = sp.expand(terminos[0] - terminos[1])
    original = sp.expand(v.a * _X**2 + v.b * _X + v.c)
    contextos = [{}] if v.parametro is None else [{v.parametro: k} for k in v.soluciones]
    for ctx in contextos:
        cociente = sp.simplify(diferencia.subs(ctx) / original.subs(ctx))
        if cociente.free_symbols or cociente == 0 or not cociente.is_finite:
            raise ErrorPasoFalso("el paso no es la misma ecuación del enunciado")


def comprobar_paso(v: Vieta, texto: str, limites: Limites | None = None) -> None:
    """Un paso es válido si todos sus miembros valen lo mismo (con el parámetro hallado)."""
    from .normalizar import expresiones_iguales

    prop = _proposicion(v, texto, limites or Limites())
    if prop.op != "=":
        raise ErrorNoSoportado("cada paso debe ser una igualdad")
    permitidas = set(v.raices) | set(v.letras)
    libres = set().union(*(m.free_symbols for m in prop.terminos))
    if _X in libres:
        _comprobar_ecuacion_equivalente(v, prop.terminos, libres)
        return
    if not libres <= permitidas:
        raise ErrorNoSoportado("el paso usa letras que no son de la ecuación")
    contextos = [{}] if v.parametro is None else [{v.parametro: k} for k in v.soluciones]
    for ctx in contextos:
        a, b, c = (k.subs(ctx) for k in (v.a, v.b, v.c))
        valores = []
        for miembro in prop.terminos:
            m = miembro.subs(ctx)
            valores.append(_evaluar(v.raices, a, b, c, m) if m.free_symbols & set(v.raices) else sp.simplify(m))
        for x, y in zip(valores, valores[1:]):
            if not expresiones_iguales(x, y):
                raise ErrorPasoFalso("los miembros del paso no valen lo mismo con esta ecuación")


def concluye(v: Vieta, texto: str, limites: Limites | None = None) -> bool:
    """¿El último paso da la respuesta? («a = 4» en una condición, un número en un valor)."""
    from .normalizar import expresiones_iguales

    if "=" not in texto:
        return False
    try:
        prop = _proposicion(v, texto, limites or Limites())
    except ErrorVerificacion:
        return False
    if v.parametro is None:
        ultimo = prop.terminos[-1]
        return ultimo.free_symbols <= set(v.letras) and expresiones_iguales(ultimo, v.valor)
    if len(prop.terminos) != 2:
        return False
    diferencia = prop.terminos[0] - prop.terminos[1]
    if diferencia.free_symbols != {v.parametro}:
        return False
    conjunto = sp.solveset(diferencia, v.parametro, sp.S.Reals)
    return conjunto == sp.FiniteSet(*v.soluciones)
