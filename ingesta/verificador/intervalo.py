"""Intervalos (cap. «Intervalos»).

Notación peruana y la habitual: `\\langle a; b]`, `]a; b]`, `(a, b]`, `[a; +\\infty\\rangle`.
Un enunciado junta datos y lo que se pide, separados por «;\\ », «,\\ » o `\\quad`
(dentro de un intervalo el «;» separa los extremos):

    -2 < x \\le 7                                   → \\langle -2; 7]
    A = \\langle -5; 0],\\ B = [-2; 6];\\ A \\cup B     → \\langle -5; 6]
    x \\in [-1; 8\\rangle;\\ 5x + 3                    → [-2; 43\\rangle     (valores de la expresión)
    x \\in \\langle 3; 9\\rangle;\\ \\max_{\\mathbb{Z}}(x)    → 8
    a + 3 \\ge 0;\\ \\min_{\\mathbb{Z}}(a + 5)            → 2
    3 < x < 8;\\ x \\in \\langle a; b\\rangle;\\ b^{1/3}    → 2               (extremos con letras)

Datos: conjuntos con nombre («A = …») y condiciones sobre UNA letra
(«x \\in S», «(x + 3) \\in S», «-2 < x \\le 7», «a + 3 \\ge 0»). Lo pedido: una
operación de conjuntos (∪, ∩, −), una expresión en la letra (el conjunto de sus
valores), o un número con `\\max`/`\\min` (sobre ℝ, ℤ, ℤ⁺ o ℤ⁻) o con las letras
de los extremos. Sin nada pedido, la respuesta es el conjunto de la letra.

En una cadena (procedimiento), cada paso debe ser cierto con esos datos: una
pertenencia o desigualdad (los valores de la expresión son ese conjunto), o
una igualdad de conjuntos o de números.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import sympy as sp
from sympy.calculus.util import continuous_domain

from .base import ErrorMatematico, ErrorNoSoportado, ErrorSintaxis, ErrorVerificacion, Limites
from .normalizar import Relacion, analizar_enunciado, analizar_expresion

_MAX_ENTEROS = 10_000


class ErrorPasoFalso(ErrorVerificacion):
    codigo = "enunciado_falso"


# ── Texto ────────────────────────────────────────────────────────────────────

_NUMERO = r"(?:\\frac\{\s*-?\d+\s*\}\{\s*\d+\s*\}|\d+(?:\.\d+)?)"
# Un extremo: número (también «(4)», como lo deja una plantilla al rellenar), ±∞ o una letra.
_EXTREMO = rf"\s*(?:[-+]\s*)?(?:\\infty|∞|{_NUMERO}|\(\s*-?\s*{_NUMERO}\s*\)|[a-z])\s*"
_RE_INTERVALO = re.compile(rf"(⟨|\[|\]|\()({_EXTREMO})[;,]({_EXTREMO})(⟩|\]|\[|\))")
_RE_SEPARADOR = re.compile(r"\s*[;,]?\s*\\q?quad\s*[;,]?\s*|;\\\s|,\\\s|;(?=\s*[A-Z]\s*=)|,(?=\s*[A-Z]\s*=)")
_RE_REL = re.compile(r"\\le(?:q)?(?![a-z])|\\ge(?:q)?(?![a-z])|\\lt(?![a-z])|\\gt(?![a-z])|<=|>=|≤|≥|<|>")
_RE_OPT = re.compile(r"\\(max|min)\s*(?:_\s*\{?\s*\\mathbb\{Z\}\s*(?:\^\s*\{?\s*([+-])\s*\}?)?\s*\}?)?\s*")
_MARCAS = ("\\langle", "⟨", "\\rangle", "⟩", "\\cap", "∩", "\\in", "∈", "\\setminus", "\\mathbb{Z}",
           "\\max", "\\min", "\\left]", "\\right[")


def limpiar(texto: str) -> str:
    t = re.sub(r"\\(?:left|right)\s*\.", "", texto)
    t = re.sub(r"\\(?:left|right|big|Big|bigl|bigr)(?![a-z])\s*", "", t)
    t = t.replace("\\lbrace", "\\{").replace("\\rbrace", "\\}")
    t = t.replace("\\langle", "⟨").replace("\\rangle", "⟩").replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    t = re.sub(r"\\in(?![a-z])", " ∈ ", t)
    t = re.sub(r"\\cup(?![a-z])", " ∪ ", t)
    t = re.sub(r"\\cap(?![a-z])", " ∩ ", t)
    t = re.sub(r"\\setminus(?![a-z])", " - ", t)
    t = re.sub(r"\\(?:emptyset|varnothing)(?![a-z])|\\\{\s*\\\}", " ∅ ", t)
    t = re.sub(r"\\mathbb\{R\}", " ℝ ", t)
    t = re.sub(r"\\[,:!]", " ", t)
    return re.sub(r"[ \t]+", " ", t).strip()


def es_intervalo(texto: object) -> bool:
    """¿Intervalos, pertenencia, operaciones de conjuntos o una desigualdad doble?"""
    if not isinstance(texto, str) or re.search(r"x_\{?\s*[12]", texto) or "\\begin" in texto:
        return False
    if any(re.search(re.escape(m) + (r"(?![a-z])" if m[-1].isalpha() else ""), texto) for m in _MARCAS):
        return True
    t = limpiar(texto)
    if re.search(r"\]\s*[-+]?\s*(?:\d|\\frac|\\infty)[^\[\]]*;[^\[\]]*\[", t):  # «]a; b[»
        return True
    return any(len(_RE_REL.findall(p)) >= 2 and "=" not in re.sub(r"<=|>=", "", p)
               and len(_letras_libres(p)) == 1 for p in _piezas_crudas(t))


def _letras_libres(p: str) -> set[str]:
    """Letras sueltas de una pieza (sin los comandos LaTeX): «a > b > 0» tiene dos, no es un intervalo."""
    return set(re.findall(r"[A-Za-z]", re.sub(r"\\[A-Za-z]+", " ", p)))


def _proteger(t: str) -> tuple[str, list[sp.Set | tuple]]:
    """Cambia cada intervalo por «⟦k⟧» (así el «;» de los extremos no separa piezas)."""
    guardados: list = []

    def poner(m: re.Match) -> str:
        guardados.append((m.group(1), m.group(2), m.group(3), m.group(4)))
        return f" ⟦{len(guardados) - 1}⟧ "
    return _RE_INTERVALO.sub(poner, t), guardados


def _piezas_crudas(t: str) -> list[str]:
    protegido, guardados = _proteger(t)
    salida = []
    for p in _RE_SEPARADOR.split(protegido):
        p = re.sub(r"⟦(\d+)⟧", lambda m: "{}{};{}{}".format(*guardados[int(m.group(1))]), p).strip()
        if p:
            salida.append(p)
    return salida


def piezas(texto: str) -> list[str]:
    return _piezas_crudas(limpiar(texto))


# ── Conjuntos ────────────────────────────────────────────────────────────────

def _extremo(texto: str, lim: Limites) -> sp.Expr:
    s = texto.replace(" ", "")
    if s in ("\\infty", "+\\infty", "∞", "+∞"):
        return sp.oo
    if s in ("-\\infty", "-∞"):
        return -sp.oo
    if re.fullmatch(r"[a-z]", s):
        return sp.Symbol(s)
    return analizar_expresion(s, lim)


def _a_intervalo(partes: tuple, lim: Limites) -> sp.Set:
    abre, a, b, cierra = partes
    izq, der = _extremo(a, lim), _extremo(b, lim)
    izq_abierto, der_abierto = abre in "⟨](", cierra in "⟩[)"
    if izq == -sp.oo and not izq_abierto or der == sp.oo and not der_abierto:
        raise ErrorSintaxis("un extremo infinito va siempre abierto")
    if izq.free_symbols or der.free_symbols:
        return ("letras", izq, der, izq_abierto, der_abierto)  # type: ignore[return-value]
    if not bool(izq < der):
        raise ErrorSintaxis("el extremo izquierdo debe ser menor que el derecho")
    return sp.Interval(izq, der, izq_abierto, der_abierto)


class _Conjuntos:
    """Expresión de conjuntos: nombres, intervalos, ∅, ℝ, ∪, ∩ (más fuerte) y −."""

    def __init__(self, texto: str, nombres: dict, lim: Limites):
        protegido, guardados = _proteger(texto)
        self.fichas = re.findall(r"⟦\d+⟧|[A-Z]|∪|∩|-|\(|\)|∅|ℝ|\S", protegido)
        self.guardados, self.nombres, self.lim, self.i = guardados, nombres, lim, 0

    def leer(self) -> sp.Set:
        valor = self._union()
        if self.i != len(self.fichas):
            raise ErrorSintaxis("expresión de conjuntos mal formada")
        return valor

    def _union(self) -> sp.Set:
        valor = self._interseccion()
        while self.i < len(self.fichas) and self.fichas[self.i] in ("∪", "-"):
            op = self.fichas[self.i]
            self.i += 1
            otro = self._interseccion()
            valor = sp.Union(valor, otro) if op == "∪" else sp.Complement(valor, otro)
        return valor

    def _interseccion(self) -> sp.Set:
        valor = self._atomo()
        while self.i < len(self.fichas) and self.fichas[self.i] == "∩":
            self.i += 1
            valor = sp.Intersection(valor, self._atomo())
        return valor

    def _atomo(self) -> sp.Set:
        if self.i >= len(self.fichas):
            raise ErrorSintaxis("expresión de conjuntos incompleta")
        f = self.fichas[self.i]
        self.i += 1
        if f == "(":
            valor = self._union()
            if self.i >= len(self.fichas) or self.fichas[self.i] != ")":
                raise ErrorSintaxis("paréntesis sin cerrar")
            self.i += 1
            return valor
        if f.startswith("⟦"):
            valor = _a_intervalo(self.guardados[int(f[1:-1])], self.lim)
            if not isinstance(valor, sp.Set):
                raise ErrorSintaxis("intervalo con letras en una operación")
            return valor
        if f == "∅":
            return sp.S.EmptySet
        if f == "ℝ":
            return sp.S.Reals
        if f in self.nombres:
            return self.nombres[f]
        raise ErrorSintaxis(f"«{f}» no es un conjunto conocido")


def _es_conjunto(texto: str) -> bool:
    protegido, _ = _proteger(texto)
    resto = re.sub(r"⟦\d+⟧|[A-Z]|∪|∩|-|\(|\)|∅|ℝ|\s", "", protegido)
    return not resto and bool(re.search(r"⟦\d+⟧|[A-Z]|∅|ℝ", protegido))


def conjunto(texto: str, nombres: dict | None = None, limites: Limites | None = None) -> sp.Set:
    return _Conjuntos(limpiar(texto), nombres or {}, limites or Limites()).leer()


# ── Datos y lo pedido ────────────────────────────────────────────────────────

@dataclass
class Intervalo:
    texto: str
    variable: sp.Symbol | None
    nombres: dict = field(default_factory=dict)
    dominio: sp.Set | None = None          # valores de la letra
    letras: dict = field(default_factory=dict)  # extremos con letras («a = 3»)
    pedido: str | None = None
    tipo: str = "conjunto"                 # "conjunto" | "numero"
    valor: sp.Set | sp.Expr | None = None
    expresion: sp.Expr | None = None       # la expresión cuyos valores se piden


def _relacional(texto: str) -> list[str]:
    return _RE_REL.findall(texto)


def _cadena_desigualdad(texto: str, lim: Limites) -> tuple[sp.Expr, sp.Set]:
    """«-2 < x \\le 7» → (x, ⟨-2; 7]); «a + 3 \\ge 0» → (a + 3, [0; +∞⟩)."""
    ops = [{"\\le": "<=", "\\leq": "<=", "≤": "<=", "\\ge": ">=", "\\geq": ">=", "≥": ">=",
            "\\lt": "<", "\\gt": ">"}.get(o, o) for o in _relacional(texto)]
    partes = [p.strip() for p in _RE_REL.split(texto)]
    if len(ops) not in (1, 2) or any(not p for p in partes):
        raise ErrorSintaxis("desigualdad mal formada")
    valores = [analizar_expresion(p, lim) for p in partes]
    con_letra = [k for k, v in enumerate(valores) if v.free_symbols]
    if len(con_letra) != 1:
        raise ErrorNoSoportado("la desigualdad debe tener la letra en un solo miembro")
    k = con_letra[0]
    if len({s for s in valores[k].free_symbols}) != 1:
        raise ErrorNoSoportado("sólo se admite una letra")
    y = sp.Symbol("_y", real=True)
    conjunto_y = sp.S.Reals
    for j, op in enumerate(ops):
        izq = y if j == k else valores[j]
        der = y if j + 1 == k else valores[j + 1]
        rel = {"<": sp.Lt, "<=": sp.Le, ">": sp.Gt, ">=": sp.Ge}[op](izq, der)
        conjunto_y = sp.Intersection(conjunto_y, _resolver(rel, y))
    if len(ops) == 2 and k != 1:
        raise ErrorNoSoportado("en una desigualdad doble la letra va en medio")
    return valores[k], conjunto_y


def _resolver(rel, x: sp.Symbol) -> sp.Set:
    if rel is sp.true:
        return sp.S.Reals
    if rel is sp.false:
        return sp.S.EmptySet
    return sp.solveset(rel, x, sp.S.Reals)


def _preimagen(e: sp.Expr, y_set: sp.Set, x: sp.Symbol) -> sp.Set:
    if e == x:
        return y_set
    partes = y_set.args if isinstance(y_set, sp.Union) else (y_set,)
    salida = sp.S.EmptySet
    for p in partes:
        if not isinstance(p, sp.Interval):
            raise ErrorNoSoportado("condición no admitida")
        parte = sp.S.Reals
        if p.start != -sp.oo:
            parte = sp.Intersection(parte, _resolver(sp.Lt(p.start, e) if p.left_open else sp.Le(p.start, e), x))
        if p.end != sp.oo:
            parte = sp.Intersection(parte, _resolver(sp.Lt(e, p.end) if p.right_open else sp.Le(e, p.end), x))
        salida = sp.Union(salida, parte)
    if not _es_simple(salida):
        raise ErrorNoSoportado("la condición no da un intervalo verificable")
    return salida


def _es_simple(s: sp.Set) -> bool:
    if isinstance(s, (sp.Interval, sp.FiniteSet)) or s in (sp.S.EmptySet, sp.S.Reals):
        return True
    return isinstance(s, sp.Union) and all(_es_simple(a) for a in s.args)


def valores_de(e: sp.Expr, dominio: sp.Set, x: sp.Symbol) -> sp.Set:
    """El conjunto de valores de `e` cuando la letra recorre `dominio` (continua en él)."""
    if e == x:
        return dominio
    if not dominio.is_subset(continuous_domain(e, x, sp.S.Reals)):
        raise ErrorMatematico("la expresión no está definida en todo el intervalo")
    imagen = sp.imageset(sp.Lambda(x, e), dominio)
    if not _es_simple(imagen):
        raise ErrorNoSoportado("no se pudo calcular de forma exacta el conjunto de valores")
    return imagen


def _optimo(r: sp.Set, maximo: bool, enteros: str | None) -> sp.Expr:
    """Máximo o mínimo de `r` (sobre ℝ o sobre los enteros, positivos o negativos)."""
    if enteros == "+":
        r = sp.Intersection(r, sp.Interval(1, sp.oo))
    elif enteros == "-":
        r = sp.Intersection(r, sp.Interval(-sp.oo, -1))
    partes = r.args if isinstance(r, sp.Union) else (() if r == sp.S.EmptySet else (r,))
    candidatos: list[sp.Expr] = []
    for p in partes:
        if isinstance(p, sp.FiniteSet):
            candidatos += [v for v in p.args if enteros is None or v.is_integer]
            continue
        if not isinstance(p, sp.Interval):
            raise ErrorNoSoportado("conjunto no admitido")
        borde = p.end if maximo else p.start
        if borde in (sp.oo, -sp.oo):
            raise ErrorMatematico("el conjunto no tiene " + ("máximo" if maximo else "mínimo"))
        abierto = p.right_open if maximo else p.left_open
        if enteros is None:
            if abierto:
                raise ErrorMatematico("el extremo no está incluido: no hay " + ("máximo" if maximo else "mínimo"))
            candidatos.append(borde)
            continue
        n = sp.floor(borde) if maximo else sp.ceiling(borde)
        if abierto and n == borde:
            n = n - 1 if maximo else n + 1
        if n in p:
            candidatos.append(n)
    if not candidatos:
        raise ErrorMatematico("no hay ningún valor que cumpla")
    return max(candidatos) if maximo else min(candidatos)


def _evaluar_pedido(texto: str, c: Intervalo, lim: Limites) -> sp.Expr:
    """Número: `\\max_{\\mathbb{Z}}(T)`, `\\min(T)`… combinados, o con las letras de los extremos."""
    salida, i = "", 0
    for m in list(_RE_OPT.finditer(texto)):
        if m.start() < i:
            continue
        j = m.end()
        if j < len(texto) and texto[j] == "(":
            nivel, k = 0, j
            while k < len(texto):
                nivel += {"(": 1, ")": -1}.get(texto[k], 0)
                if nivel == 0:
                    break
                k += 1
            if nivel:
                raise ErrorSintaxis("paréntesis sin cerrar")
            interior, fin = texto[j + 1:k], k + 1
        else:
            mm = re.match(r"\s*([a-z])", texto[j:])
            if not mm:
                raise ErrorSintaxis("falta la expresión del máximo o mínimo")
            interior, fin = mm.group(1), j + mm.end()
        if c.variable is None or c.dominio is None:
            raise ErrorNoSoportado("máximo o mínimo sin la condición de la letra")
        t = analizar_expresion(interior, lim)
        if t.free_symbols - {c.variable}:
            raise ErrorNoSoportado("el máximo o mínimo debe ser de una expresión en la letra")
        v = _optimo(valores_de(t, c.dominio, c.variable), m.group(1) == "max",
                    ("+" if m.group(2) == "+" else "-" if m.group(2) == "-" else "z") if "mathbb" in m.group(0) else None)
        salida += texto[i:m.start()] + f"({sp.latex(v)})"
        i = fin
    salida += texto[i:]
    valor = analizar_expresion(salida, lim)
    valor = valor.subs(c.letras)
    if valor.free_symbols:
        raise ErrorNoSoportado("lo pedido debe dar un número")
    return sp.nsimplify(valor) if valor.is_Float else sp.simplify(valor)


def _letras_de_extremos(partes: tuple, dominio: sp.Set) -> dict:
    _, izq, der, izq_abierto, der_abierto = partes
    if not isinstance(dominio, sp.Interval):
        raise ErrorNoSoportado("los extremos con letras piden un solo intervalo")
    if (izq_abierto, der_abierto) != (dominio.left_open, dominio.right_open):
        raise ErrorPasoFalso("los corchetes no coinciden con la desigualdad")
    salida = {}
    for letra, valor in ((izq, dominio.start), (der, dominio.end)):
        if letra.free_symbols:
            salida[letra] = valor
        elif letra != valor:
            raise ErrorPasoFalso("el extremo no coincide")
    return salida


def _pertenencia(pieza: str) -> tuple[str, str] | None:
    partes = pieza.split("∈")
    return (partes[0].strip(), partes[1].strip()) if len(partes) == 2 else None


def _sin_parentesis(t: str) -> str:
    t = t.strip()
    while t.startswith("(") and t.endswith(")"):
        nivel = 0
        for k, ch in enumerate(t):
            nivel += {"(": 1, ")": -1}.get(ch, 0)
            if nivel == 0 and k < len(t) - 1:
                return t
        t = t[1:-1].strip()
    return t


def _letra_de(e: sp.Expr) -> sp.Symbol:
    libres = e.free_symbols
    if len(libres) != 1:
        raise ErrorNoSoportado("la condición debe ser sobre una sola letra")
    return next(iter(libres))


def analizar_intervalo(texto: str, limites: Limites | None = None) -> Intervalo:
    lim = limites or Limites()
    if not isinstance(texto, str):
        raise ErrorNoSoportado("no es un ejercicio de intervalos")
    ps = piezas(texto)
    if not ps or len(ps) > 6:
        raise ErrorNoSoportado("número de piezas no admitido")
    c = Intervalo(texto=texto, variable=None)
    pendientes: list[tuple] = []
    for k, p in enumerate(ps):
        ultima = k == len(ps) - 1
        m = re.match(r"^\s*([A-Z])\s*=\s*(.+)$", p)
        if m and "∈" not in p and _es_conjunto(m.group(2)):
            c.nombres[m.group(1)] = _Conjuntos(m.group(2), c.nombres, lim).leer()
            continue
        par = _pertenencia(p)
        if par is not None:
            izq, der = par
            protegido, guardados = _proteger(der)
            m_letras = re.fullmatch(r"\s*⟦(\d+)⟧\s*", protegido)
            if m_letras and not isinstance(_a_intervalo(guardados[int(m_letras.group(1))], lim), sp.Set):
                pendientes.append(_a_intervalo(guardados[int(m_letras.group(1))], lim))
                continue
            e = analizar_expresion(_sin_parentesis(izq), lim)
            _condicion(c, e, _Conjuntos(der, c.nombres, lim).leer())
            continue
        if len(_relacional(p)) >= 1 and "=" not in re.sub(r"<=|>=", "", p):
            e, y = _cadena_desigualdad(p, lim)
            _condicion(c, e, y)
            continue
        if not ultima:
            raise ErrorNoSoportado(f"pieza no admitida: «{p}»")
        c.pedido = p
    for partes in pendientes:
        if c.dominio is None:
            raise ErrorNoSoportado("extremos con letras sin la desigualdad")
        c.letras.update(_letras_de_extremos(partes, c.dominio))
    _resolver_pedido(c, lim)
    return c


def _condicion(c: Intervalo, e: sp.Expr, y_set: sp.Set) -> None:
    x = _letra_de(e)
    if c.variable is not None and x != c.variable:
        raise ErrorNoSoportado("las condiciones deben ser sobre la misma letra")
    c.variable = x
    pre = _preimagen(e, y_set, x)
    c.dominio = pre if c.dominio is None else sp.Intersection(c.dominio, pre)
    if not _es_simple(c.dominio):
        raise ErrorNoSoportado("condiciones no admitidas")


def _resolver_pedido(c: Intervalo, lim: Limites) -> None:
    p = c.pedido
    if p is None:
        if c.dominio is None or c.letras:
            raise ErrorNoSoportado("no se pide nada")
        c.tipo, c.valor = "conjunto", c.dominio
        return
    if _es_conjunto(p):
        if not c.nombres:
            raise ErrorNoSoportado("operación sin conjuntos con nombre")
        c.tipo, c.valor = "conjunto", _Conjuntos(p, c.nombres, lim).leer()
        if not _es_simple(c.valor):
            raise ErrorNoSoportado("resultado no verificable")
        return
    if _RE_OPT.search(p) or c.letras:
        c.tipo, c.valor = "numero", _evaluar_pedido(p, c, lim)
        return
    if c.variable is None or c.dominio is None:
        raise ErrorNoSoportado("falta la condición de la letra")
    e = analizar_expresion(p, lim)
    if e.free_symbols != {c.variable}:
        raise ErrorNoSoportado("lo pedido debe ser una expresión en la letra")
    c.tipo, c.expresion = "conjunto", e
    c.valor = valores_de(e, c.dominio, c.variable)


# ── Respuestas ───────────────────────────────────────────────────────────────

def _ultimo_miembro(texto: str) -> str:
    partes = re.split(r"(?<![<>!\\])=(?!=)", texto)
    return partes[-1].strip()


def valor_respuesta(texto: object, c: Intervalo | None = None, limites: Limites | None = None) -> sp.Set | sp.Expr:
    """Conjunto (intervalo, unión, ∅, ℝ, «x ∈ …», desigualdad) o número."""
    lim = limites or Limites()
    if not isinstance(texto, str) or not texto.strip():
        raise ErrorSintaxis("respuesta vacía")
    t = _ultimo_miembro(limpiar(texto))
    par = _pertenencia(t)
    if par is not None:
        t = par[1]
    if _es_conjunto(t) and not re.fullmatch(r"\s*[A-Z]\s*", t):
        return _Conjuntos(t, {}, lim).leer()
    if _relacional(t):
        e, y = _cadena_desigualdad(t, lim)
        if c is not None and c.variable is not None:
            return _preimagen(e, y, _letra_de(e))
        return _preimagen(e, y, _letra_de(e))
    v = analizar_expresion(t, lim)
    if v.free_symbols:
        raise ErrorSintaxis("se esperaba un número o un intervalo")
    return v


def _iguales(a, b) -> bool:
    if isinstance(a, sp.Set) or isinstance(b, sp.Set):
        if not (isinstance(a, sp.Set) and isinstance(b, sp.Set)):
            return False
        return sp.Complement(a, b) == sp.S.EmptySet and sp.Complement(b, a) == sp.S.EmptySet
    return sp.simplify(a - b) == 0


def _extremo_latex(v: sp.Expr) -> str:
    return "+\\infty" if v == sp.oo else "-\\infty" if v == -sp.oo else sp.latex(v)


def formatear(valor) -> str:
    """Notación del libro: `\\langle -2; 7]`, `[3; +\\infty\\rangle`, `… \\cup …`."""
    if isinstance(valor, Intervalo):
        valor = valor.valor
    if not isinstance(valor, sp.Set):
        return sp.latex(valor)
    if valor == sp.S.EmptySet:
        return "\\emptyset"
    if valor == sp.S.Reals:
        return "\\mathbb{R}"
    if isinstance(valor, sp.Interval):
        return (("\\langle " if valor.left_open else "[") + f"{_extremo_latex(valor.start)}; {_extremo_latex(valor.end)}"
                + ("\\rangle" if valor.right_open else "]"))
    if isinstance(valor, sp.FiniteSet):
        return "\\{" + "; ".join(sp.latex(v) for v in sorted(valor.args)) + "\\}"
    if isinstance(valor, sp.Union):
        return " \\cup ".join(formatear(a) for a in sorted(valor.args, key=lambda s: s.inf))
    raise ErrorNoSoportado("conjunto no admitido")


def comprobar(enunciado: str, respuesta: object, limites: Limites | None = None) -> tuple[bool, str]:
    lim = limites or Limites()
    c = analizar_intervalo(enunciado, lim)
    dada = valor_respuesta(respuesta, c, lim)
    return _iguales(c.valor, dada), formatear(c.valor)


def analizar_respuesta_intervalo(respuesta: str, limites: Limites | None = None) -> None:
    valor_respuesta(respuesta, None, limites)


# ── Pasos de un procedimiento ────────────────────────────────────────────────

def _miembro(texto: str, c: Intervalo, lim: Limites):
    t = texto.strip()
    if _es_conjunto(t):
        return _Conjuntos(t, c.nombres, lim).leer()
    return _evaluar_pedido(t, c, lim)


def comprobar_paso(c: Intervalo, texto: str, limites: Limites | None = None) -> None:
    lim = limites or Limites()
    for p in piezas(texto):
        par = _pertenencia(p)
        if par is not None:
            izq, der = par
            protegido, guardados = _proteger(der)
            m = re.fullmatch(r"\s*⟦(\d+)⟧\s*", protegido)
            if m and not isinstance(_a_intervalo(guardados[int(m.group(1))], lim), sp.Set):
                letras = _letras_de_extremos(_a_intervalo(guardados[int(m.group(1))], lim), c.dominio)
                if any(c.letras.get(k, v) != v for k, v in letras.items()):
                    raise ErrorPasoFalso("los extremos no coinciden")
                continue
            e = analizar_expresion(_sin_parentesis(izq), lim)
            _comprobar_valores(c, e, _Conjuntos(der, c.nombres, lim).leer())
            continue
        if _relacional(p) and "=" not in re.sub(r"<=|>=", "", p):
            e, y = _cadena_desigualdad(p, lim)
            _comprobar_valores(c, e, y)
            continue
        miembros = [m for m in re.split(r"(?<![<>!\\])=(?!=)", p)]
        if len(miembros) < 2:
            raise ErrorNoSoportado(f"paso no admitido: «{p}»")
        valores = [_miembro(m, c, lim) for m in miembros]
        if not all(_iguales(valores[0], v) for v in valores[1:]):
            raise ErrorPasoFalso(f"la igualdad no se cumple: «{p}»")


def _comprobar_valores(c: Intervalo, e: sp.Expr, y_set: sp.Set) -> None:
    if c.variable is None or c.dominio is None or e.free_symbols != {c.variable}:
        raise ErrorNoSoportado("el paso debe ser sobre la letra de los datos")
    if not _iguales(valores_de(e, c.dominio, c.variable), y_set):
        raise ErrorPasoFalso("los valores de la expresión no son ese conjunto")


def concluye(c: Intervalo, texto: str, limites: Limites | None = None) -> bool:
    lim = limites or Limites()
    ultima = piezas(texto)[-1] if piezas(texto) else ""
    try:
        par = _pertenencia(ultima)
        if par is not None and c.tipo == "conjunto":
            e = analizar_expresion(_sin_parentesis(par[0]), lim)
            objetivo = c.expresion if c.expresion is not None else c.variable
            return e == objetivo and _iguales(c.valor, _Conjuntos(par[1], c.nombres, lim).leer())
        if _relacional(ultima) and "=" not in re.sub(r"<=|>=", "", ultima) and c.tipo == "conjunto":
            e, y = _cadena_desigualdad(ultima, lim)
            objetivo = c.expresion if c.expresion is not None else c.variable
            return e == objetivo and _iguales(c.valor, y)
        return _iguales(c.valor, _miembro(_ultimo_miembro(ultima), c, lim))
    except ErrorVerificacion:
        return False


# ── LaTeX ────────────────────────────────────────────────────────────────────

def validar_piezas(texto: str, plano) -> None:
    """Lista blanca pieza por pieza: los intervalos, ∈, ∪, ∩, ∅, ℝ y `\\max_{\\mathbb{Z}}`
    se reconocen aquí; lo demás (extremos, expresiones, desigualdades) pasa por
    `plano` (`latex_a_plano`), que rechaza cualquier comando no admitido."""
    for p in piezas(texto):
        t, guardados = _proteger(p)
        for g in guardados:
            for e in (g[1], g[2]):
                s = e.replace(" ", "")
                if s not in ("\\infty", "+\\infty", "-\\infty", "∞", "+∞", "-∞") and not re.fullmatch(r"[a-z]", s):
                    plano(s)
        t = _RE_OPT.sub(" ", t)
        for f in re.split(r"⟦\d+⟧|∪|∩|∈|∅|ℝ", t):
            if re.sub(r"[A-Z()\-=\s]", "", f):
                plano(f.strip())


# ── Reglas con letras ────────────────────────────────────────────────────────

_MUESTRAS = ((-3, 2), (1, 6), (-7, -1), (0, 5))


def parametros(texto: str) -> list[str]:
    """Letras de los extremos de una regla («a < x < b ⇒ x ∈ ⟨a; b⟩»): todas menos x."""
    sin_comandos = re.sub(r"\\[A-Za-z]+(?:\{[A-Za-z]\})?", " ", texto)
    letras = set(re.findall(r"(?<![A-Za-z])([a-z])(?![A-Za-z])", sin_comandos))
    return sorted(letras - {"x"}) if "x" in letras else []


def instancias(texto: str) -> list[str]:
    """La regla con números en lugar de las letras, en orden (a < b): se comprueba en varias."""
    letras = parametros(texto)
    if not letras or len(letras) > 2:
        return []
    salida = []
    for muestra in _MUESTRAS:
        valores = dict(zip(letras, muestra))
        partes = re.split(r"(\\[A-Za-z]+)", texto)
        salida.append("".join(p if p.startswith("\\") else re.sub(
            r"(?<![A-Za-z])([a-z])(?![A-Za-z])",
            lambda m: (f"({valores[m.group(1)]})" if valores[m.group(1)] < 0 else str(valores[m.group(1)]))
            if m.group(1) in valores else m.group(1), p) for p in partes))
    return salida
