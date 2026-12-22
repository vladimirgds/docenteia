"""Ecuaciones exponenciales del libro: lectura, solución exacta y pasos.

Informe del cliente (21-12-2026): el capítulo 4 «Ecuaciones exponenciales»
salía con 0 métodos, 0 procedimientos y 0 ejercicios, porque el armador sólo
entendía expresiones que dan un número. Este módulo entiende ecuaciones con la
incógnita en el exponente, como las del libro:

    3^{x} = (81)^{5}        4^{x-3} = 2^{x+1}        2^{x} \\cdot 2^{x+3} = 128
    (3^{2})^{x-1} = 3^{x+1}  5^{x} = (25)^{6}(625)^{3}  27^{3x+2} = 81^{2x+3}

Cómo resuelve (exacto, sin coma flotante): cada miembro es un producto de
potencias de enteros con exponente LINEAL en x. Se descompone en primos:
miembro = ∏ p^(a·x + b). La igualdad exige, para cada primo, a₁x + b₁ = a₂x + b₂.
Si esas igualdades no tienen una solución común (p. ej. 3^x = 343, porque
343 = 7³) se informa: suele ser una errata del libro.

Los pasos para la pizarra son los del método del libro: escribir todo con la
misma base, potencia de potencia, multiplicación de bases iguales, igualar
exponentes y despejar x. El validador (SymPy) comprueba cada paso después.

Lista blanca: sólo enteros, x, ^, paréntesis y productos. Nada se evalúa.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

MAX_BASE = 10**9
MAX_EXPONENTE = 60


class NoEsEcuacion(ValueError):
    """El texto no es una ecuación exponencial que este módulo sepa leer."""


class SinSolucion(ValueError):
    """Se lee, pero no tiene una solución exacta (p. ej. 3^x = 343)."""


# ── Expresiones lineales a·x + b ─────────────────────────────────────────────

@dataclass(frozen=True)
class Lineal:
    a: Fraction = Fraction(0)
    b: Fraction = Fraction(0)

    def __add__(self, o: "Lineal") -> "Lineal":
        return Lineal(self.a + o.a, self.b + o.b)

    def __sub__(self, o: "Lineal") -> "Lineal":
        return Lineal(self.a - o.a, self.b - o.b)

    def por(self, k: Fraction) -> "Lineal":
        return Lineal(self.a * k, self.b * k)

    @property
    def constante(self) -> bool:
        return self.a == 0

    def katex(self) -> str:
        partes: list[str] = []
        if self.a:
            coef = "" if abs(self.a) == 1 else _num(abs(self.a))
            partes.append(("-" if self.a < 0 else "") + f"{coef}x")
        if self.b or not partes:
            if partes:
                partes.append(("- " if self.b < 0 else "+ ") + _num(abs(self.b)))
            else:
                partes.append(_num(self.b))
        return " ".join(partes)

    def voz(self) -> str:
        texto = self.katex().replace("-", "menos ").replace("+", "más")
        texto = re.sub(r"(\d)x", r"\1 equis", texto).replace("x", "equis")
        return re.sub(r"\s+", " ", texto).strip()


def _num(v: Fraction | int) -> str:
    v = Fraction(v)
    return str(v.numerator) if v.denominator == 1 else f"\\frac{{{v.numerator}}}{{{v.denominator}}}"


# ── Árbol ────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Num:
    n: int


@dataclass(frozen=True)
class Pot:
    base: object  # Num | Pot | Prod
    exp: Lineal


@dataclass(frozen=True)
class Prod:
    factores: tuple


@dataclass(frozen=True)
class Ecuacion:
    izq: object
    der: object
    katex: str  # como se lee en el libro (saneado)


# ── Lectura ──────────────────────────────────────────────────────────────────

_RE_TOKEN = re.compile(
    r"\s*(?:(?P<num>\d+)|(?P<x>x)|(?P<pot>\^)|(?P<lla>\{)|(?P<llc>\})|(?P<pa>\\left\(|\(|\[)|"
    r"(?P<pc>\\right\)|\)|\])|(?P<por>\\cdot|\\times|·|×|\.|\*)|(?P<signo>[+\-−])|(?P<igual>=))"
)
_SUPERINDICE_X = {"ˣ": "^{x}"}


def _tokens(texto: str) -> list[tuple[str, str]]:
    for k, v in _SUPERINDICE_X.items():
        texto = texto.replace(k, v)
    salida, i = [], 0
    while i < len(texto):
        if texto[i].isspace():
            i += 1
            continue
        m = _RE_TOKEN.match(texto, i)
        if not m or m.end() == i:
            raise NoEsEcuacion(f"símbolo no admitido cerca de «{texto[i:i + 8]}»")
        tipo = m.lastgroup or ""
        salida.append((tipo, m.group(tipo).strip()))
        i = m.end()
    return salida


class _Lector:
    def __init__(self, tokens: list[tuple[str, str]]):
        self.t, self.i = tokens, 0

    def ver(self) -> str | None:
        return self.t[self.i][0] if self.i < len(self.t) else None

    def tomar(self, tipo: str) -> str:
        if self.ver() != tipo:
            raise NoEsEcuacion("la ecuación no está bien escrita")
        valor = self.t[self.i][1]
        self.i += 1
        return valor

    # producto = factor ((·)? factor)*
    def producto(self, cierre: str | None) -> object:
        factores = [self.factor()]
        while self.ver() not in (None, "igual", cierre):
            if self.ver() == "por":
                self.tomar("por")
            elif self.ver() not in ("num", "pa"):
                break
            factores.append(self.factor())
        return factores[0] if len(factores) == 1 else Prod(tuple(factores))

    def factor(self) -> object:
        if self.ver() == "num":
            n = int(self.tomar("num"))
            if n < 1 or n > MAX_BASE:
                raise NoEsEcuacion("número fuera de rango")
            base: object = Num(n)
        elif self.ver() == "pa":
            self.tomar("pa")
            base = self.producto("pc")
            self.tomar("pc")
        else:
            raise NoEsEcuacion("se esperaba un número o un paréntesis")
        while self.ver() == "pot":
            self.tomar("pot")
            base = Pot(base, self.exponente())
        return base

    def exponente(self) -> Lineal:
        if self.ver() == "num":  # 2^5: sólo una cifra sin llaves
            valor = self.tomar("num")
            if len(valor) > 1:
                raise NoEsEcuacion("exponente ambiguo sin llaves")
            return Lineal(b=Fraction(int(valor)))
        if self.ver() == "x":
            self.tomar("x")
            return Lineal(a=Fraction(1))
        self.tomar("lla")
        total = self.lineal("llc")
        self.tomar("llc")
        return total

    def lineal(self, cierre: str | None) -> Lineal:
        """[signo] término (signo término)*, con término = n | x | n x | n(n)."""
        total, primero = Lineal(), True
        while self.ver() not in (cierre, "igual", None):
            signo = 1
            if self.ver() == "signo":
                signo = -1 if self.tomar("signo") in "-−" else 1
            elif not primero:
                raise NoEsEcuacion("falta un signo en el exponente")
            primero = False
            coef = Fraction(1)
            tiene_num = False
            if self.ver() == "num":
                coef, tiene_num = Fraction(int(self.tomar("num"))), True
                while self.ver() == "pa":  # 3(4) en un exponente
                    self.tomar("pa")
                    coef *= int(self.tomar("num"))
                    self.tomar("pc")
            if self.ver() == "x":
                self.tomar("x")
                total += Lineal(a=signo * coef)
            elif tiene_num:
                total += Lineal(b=signo * coef)
            else:
                raise NoEsEcuacion("término no admitido en el exponente")
        if primero:
            raise NoEsEcuacion("exponente vacío")
        return total


def _miembro_lineal(texto: str) -> Lineal:
    lector = _Lector(_tokens(texto))
    valor = lector.lineal(None)
    if lector.ver() is not None:
        raise NoEsEcuacion("sobra texto")
    return valor


def analizar(texto: str) -> Ecuacion:
    """«A = B» con x en algún exponente. `NoEsEcuacion` si no lo es."""
    for k, v in _SUPERINDICE_X.items():
        texto = texto.replace(k, v)
    if texto.count("=") != 1 or "x" not in texto:
        raise NoEsEcuacion("no es una igualdad con x")
    izq_txt, der_txt = (p.strip() for p in texto.split("="))
    lados = []
    for parte in (izq_txt, der_txt):
        lector = _Lector(_tokens(parte))
        lado = lector.producto(None)
        if lector.ver() is not None:
            raise NoEsEcuacion("sobra texto en un miembro")
        lados.append(lado)
    ec = Ecuacion(lados[0], lados[1], texto.strip())
    if not any(not l.constante for lado in (ec.izq, ec.der) for l in primos(lado).values()):
        raise NoEsEcuacion("la x no está en ningún exponente")
    return ec


def analizar_enunciado(texto: str) -> Ecuacion | Lineal | tuple[Lineal, Lineal]:
    """Para cadenas «… ⇒ 2x - 2 = x + 1 ⇒ x = 3»: exponencial o lineal."""
    try:
        return analizar(texto)
    except NoEsEcuacion:
        if texto.count("=") != 1 or "^" in texto:
            raise
        izq, der = texto.split("=")
        return (_miembro_lineal(izq), _miembro_lineal(der))


# ── Primos y solución ────────────────────────────────────────────────────────

def _factorizar(n: int) -> dict[int, int]:
    salida: dict[int, int] = {}
    p = 2
    while p * p <= n:
        while n % p == 0:
            salida[p] = salida.get(p, 0) + 1
            n //= p
        p += 1
    if n > 1:
        salida[n] = salida.get(n, 0) + 1
    return salida


def primos(nodo: object) -> dict[int, Lineal]:
    """nodo = ∏ p^(a·x + b)."""
    if isinstance(nodo, Num):
        return {p: Lineal(b=Fraction(e)) for p, e in _factorizar(nodo.n).items()}
    if isinstance(nodo, Prod):
        total: dict[int, Lineal] = {}
        for f in nodo.factores:
            for p, l in primos(f).items():
                total[p] = total.get(p, Lineal()) + l
        return total
    if isinstance(nodo, Pot):
        base = primos(nodo.base)
        if not nodo.exp.constante and any(not l.constante for l in base.values()):
            raise NoEsEcuacion("x en la base y en el exponente a la vez")
        if not nodo.exp.constante:
            return {p: nodo.exp.por(l.b) for p, l in base.items()}
        if abs(nodo.exp.b) > MAX_EXPONENTE:
            raise NoEsEcuacion("exponente demasiado grande")
        return {p: l.por(nodo.exp.b) for p, l in base.items()}
    raise NoEsEcuacion("nodo desconocido")


def resolver(ec: Ecuacion | tuple[Lineal, Lineal]) -> Fraction:
    """La única x que cumple la ecuación, o `SinSolucion`."""
    if isinstance(ec, tuple):
        condiciones = [ec[0] - ec[1]]
    else:
        izq, der = primos(ec.izq), primos(ec.der)
        condiciones = [izq.get(p, Lineal()) - der.get(p, Lineal()) for p in sorted(set(izq) | set(der))]
    solucion: Fraction | None = None
    for c in condiciones:
        if c.a == 0:
            if c.b != 0:
                raise SinSolucion("los dos miembros no pueden ser iguales para ningún valor de x")
            continue
        x = -c.b / c.a
        if solucion is not None and x != solucion:
            raise SinSolucion("no hay un valor de x que iguale los dos miembros")
        solucion = x
    if solucion is None:
        raise SinSolucion("se cumple para cualquier x: no es una ecuación")
    return solucion


# ── Base común y pasos ───────────────────────────────────────────────────────

def _numeros(nodo: object) -> list[int]:
    if isinstance(nodo, Num):
        return [nodo.n]
    if isinstance(nodo, Pot):
        return _numeros(nodo.base)
    if isinstance(nodo, Prod):
        return [n for f in nodo.factores for n in _numeros(f)]
    return []


def _raiz_primitiva(n: int) -> int:
    for k in range(6, 1, -1):
        r = round(n ** (1 / k))
        for c in (r - 1, r, r + 1):
            if c > 1 and c**k == n:
                return _raiz_primitiva(c)
    return n


def _log_entero(n: int, base: int) -> int | None:
    k, v = 0, 1
    while v < n:
        v *= base
        k += 1
    return k if v == n else None


def base_comun(ec: Ecuacion) -> int | None:
    numeros = [n for n in _numeros(ec.izq) + _numeros(ec.der) if n > 1]
    if not numeros:
        return None
    r = _raiz_primitiva(min(numeros))
    return r if all(_log_entero(n, r) is not None for n in numeros) else None


def _katex(nodo: object, arriba: bool = True) -> str:
    if isinstance(nodo, Num):
        return str(nodo.n)
    if isinstance(nodo, Pot):
        base = _katex(nodo.base, False)
        if not isinstance(nodo.base, Num):
            base = f"({base})"
        return f"{base}^{{{nodo.exp.katex()}}}"
    if isinstance(nodo, Prod):
        return " \\cdot ".join(_katex(f, False) for f in nodo.factores)
    raise NoEsEcuacion("nodo desconocido")


def _voz(nodo: object) -> str:
    if isinstance(nodo, Num):
        return str(nodo.n)
    if isinstance(nodo, Pot):
        base = _voz(nodo.base)
        if not isinstance(nodo.base, Num):
            base = f"{base}, entre paréntesis,"
        e = nodo.exp
        if e == Lineal(b=Fraction(2)):
            return f"{base} al cuadrado"
        if e == Lineal(b=Fraction(3)):
            return f"{base} al cubo"
        return f"{base} elevado a {e.voz()}"
    if isinstance(nodo, Prod):
        return " por ".join(_voz(f) for f in nodo.factores)
    raise NoEsEcuacion("nodo desconocido")


def katex(ec: Ecuacion) -> str:
    return f"{_katex(ec.izq)} = {_katex(ec.der)}"


def voz(ec: Ecuacion) -> str:
    return f"{_voz(ec.izq)} igual a {_voz(ec.der)}"


def _en_base(nodo: object, r: int) -> object:
    """Cada número distinto de r (y de 1) pasa a r^k; lo demás queda igual."""
    if isinstance(nodo, Num):
        k = _log_entero(nodo.n, r)
        return nodo if nodo.n in (1, r) or k is None else Pot(Num(r), Lineal(b=Fraction(k)))
    if isinstance(nodo, Pot):
        return Pot(_en_base(nodo.base, r), nodo.exp)
    if isinstance(nodo, Prod):
        return Prod(tuple(_en_base(f, r) for f in nodo.factores))
    return nodo


def _exponente_en(nodo: object, r: int) -> Lineal:
    """Exponente total de r en un factor (ya escrito sólo con la base r)."""
    if isinstance(nodo, Num):
        return Lineal(b=Fraction(_log_entero(nodo.n, r) or 0)) if nodo.n != 1 else Lineal()
    if isinstance(nodo, Pot):
        interior = _exponente_en(nodo.base, r)
        return nodo.exp.por(interior.b) if interior.constante else interior.por(nodo.exp.b)
    if isinstance(nodo, Prod):
        total = Lineal()
        for f in nodo.factores:
            total += _exponente_en(f, r)
        return total
    raise NoEsEcuacion("nodo desconocido")


def _factores(nodo: object) -> list[object]:
    return list(nodo.factores) if isinstance(nodo, Prod) else [nodo]


def _potencia(r: int, e: Lineal) -> str:
    return f"{r}^{{{e.katex()}}}"


@dataclass(frozen=True)
class Paso:
    katex: str
    explicacion: str
    voz: str


def pasos(ec: Ecuacion) -> list[Paso]:
    """Del enunciado a «x = v»: cada paso es una ecuación equivalente."""
    x = resolver(ec)
    r = base_comun(ec)
    if r is None:
        raise SinSolucion("los números no son potencias de una misma base")
    salida: list[Paso] = []

    def agregar(texto: str, explicacion: str, hablado: str) -> None:
        anterior = salida[-1].katex if salida else katex(ec)
        if _compacto(anterior) != _compacto(texto):
            salida.append(Paso(texto, explicacion, hablado))

    # 1. Todo con la base r.
    en_base = Ecuacion(_en_base(ec.izq, r), _en_base(ec.der, r), "")
    distintos = sorted({n for n in _numeros(ec.izq) + _numeros(ec.der) if n not in (1, r)})
    if distintos:
        lista = ", ".join(str(n) for n in distintos[:-1]) + (" y " if len(distintos) > 1 else "") + str(distintos[-1])
        como = "potencias" if len(distintos) > 1 else "potencia"
        agregar(katex(en_base), f"Escribimos {lista} como {como} de base {r}.",
                f"Escribimos {lista} como {como} de base {r}: {voz(en_base)}.")
    # 2. Potencia de potencia: cada factor como r^(exponente).
    lados = [[_exponente_en(f, r) for f in _factores(lado)] for lado in (en_base.izq, en_base.der)]
    texto = " = ".join(" \\cdot ".join(_potencia(r, e) for e in lado) for lado in lados)
    agregar(texto, "Aplicamos potencia de potencia: se multiplican los exponentes.",
            "Aplicamos potencia de potencia: se multiplican los exponentes.")
    # 3. Multiplicación de bases iguales: se suman los exponentes.
    totales = []
    for lado in lados:
        t = Lineal()
        for e in lado:
            t += e
        totales.append(t)
    agregar(f"{_potencia(r, totales[0])} = {_potencia(r, totales[1])}",
            "Multiplicación de bases iguales: se suman los exponentes.",
            "En la multiplicación de bases iguales se suman los exponentes.")
    # 4. Bases iguales → exponentes iguales.
    agregar(f"{totales[0].katex()} = {totales[1].katex()}",
            "Como las bases son iguales, igualamos los exponentes.",
            f"Como las bases son iguales, igualamos los exponentes: {totales[0].voz()} igual a {totales[1].voz()}.")
    # 5. Despejar.
    agregar(f"x = {_num(x)}", "Despejamos x.", f"Despejamos equis: equis vale {numero_hablado(x)}.")
    return salida


def numero_hablado(v: Fraction) -> str:
    if v.denominator == 1:
        return f"menos {-v.numerator}" if v < 0 else str(v.numerator)
    signo = "menos " if v < 0 else ""
    return f"{signo}{abs(v.numerator)} sobre {v.denominator}"


# ── Nivel, pistas y plantillas ───────────────────────────────────────────────

def _con_x(nodo: object) -> list[Lineal]:
    if isinstance(nodo, Pot):
        return ([nodo.exp] if not nodo.exp.constante else []) + _con_x(nodo.base)
    if isinstance(nodo, Prod):
        return [e for f in nodo.factores for e in _con_x(f)]
    return []


def dificultad(ec: Ecuacion) -> str:
    """Básico: x sola en un exponente. Intermedio: x en los dos miembros o en
    varias potencias. Avanzado: además, coeficientes en x y bases distintas."""
    exps = _con_x(ec.izq) + _con_x(ec.der)
    ambos = bool(_con_x(ec.izq)) and bool(_con_x(ec.der))
    if len(exps) == 1 and exps[0] == Lineal(a=Fraction(1)):
        return "Básico"
    if ambos and any(abs(e.a) != 1 for e in exps):
        return "Avanzado"
    return "Intermedio"


def puntaje(ec: Ecuacion) -> int:
    """Trabajo que pide (para repartir niveles dentro del capítulo)."""
    exps = _con_x(ec.izq) + _con_x(ec.der)
    distintos = len({n for n in _numeros(ec.izq) + _numeros(ec.der) if n > 1})
    return (2 * len(exps) + sum(1 for e in exps if abs(e.a) != 1) + sum(1 for e in exps if e.b)
            + distintos + len(_factores(ec.izq)) + len(_factores(ec.der)))


def pistas(ec: Ecuacion) -> list[str]:
    r = base_comun(ec)
    base = f"base {r}" if r else "la misma base"
    return [
        f"Escribe todos los números como potencias de {base}.",
        "Aplica potencia de potencia y, si se multiplican potencias de igual base, suma los exponentes.",
        "Con las bases iguales, iguala los exponentes y despeja equis.",
    ]


def _constantes(nodo: object, ruta: tuple = ()) -> list[tuple[tuple, str]]:
    """Dónde hay un exponente constante (k) o un término independiente (x + k)."""
    salida: list[tuple[tuple, str]] = []
    if isinstance(nodo, Pot):
        if nodo.exp.constante and nodo.exp.b > 0:
            salida.append((ruta, "exp"))
        elif not nodo.exp.constante and nodo.exp.b != 0:
            salida.append((ruta, "termino"))
        salida += _constantes(nodo.base, ruta + ("base",))
    elif isinstance(nodo, Prod):
        for i, f in enumerate(nodo.factores):
            salida += _constantes(f, ruta + (i,))
    return salida


def _reemplazar(nodo: object, ruta: tuple, tipo: str, valor: int) -> object:
    if not ruta:
        assert isinstance(nodo, Pot)
        if tipo == "exp":
            return Pot(nodo.base, Lineal(b=Fraction(valor)))
        signo = 1 if nodo.exp.b > 0 else -1
        return Pot(nodo.base, Lineal(nodo.exp.a, Fraction(signo * valor)))
    paso, resto = ruta[0], ruta[1:]
    if paso == "base":
        return Pot(_reemplazar(nodo.base, resto, tipo, valor), nodo.exp)
    factores = list(nodo.factores)
    factores[paso] = _reemplazar(factores[paso], resto, tipo, valor)
    return Prod(tuple(factores))


def _valor_en(nodo: object, ruta: tuple, tipo: str) -> int:
    for paso in ruta:
        nodo = nodo.base if paso == "base" else nodo.factores[paso]
    return int(nodo.exp.b if tipo == "exp" else abs(nodo.exp.b))


def _hueco(nodo: object, ruta: tuple, tipo: str) -> str:
    """El KaTeX del miembro con `{a}` en lugar de la constante elegida."""
    marca = 7919  # un primo que no aparece en el libro, para ubicar el hueco
    texto = _katex(_reemplazar(nodo, ruta, tipo, marca))
    return texto.replace(str(marca), "{a}", 1)


@dataclass(frozen=True)
class Plantilla:
    enunciado: str
    variables: dict
    formula: str


_NOMBRES = ("a", "b", "c")
_MARCAS = (7919, 7907, 7901)  # primos que no aparecen en el libro: ubican cada hueco


def _base_unica(ec: Ecuacion) -> int | None:
    """Si todas las potencias tienen la misma base numérica y no hay números
    sueltos (5^{x-1} = 5^{6}), esa base puede ser un hueco más."""
    bases: set[int] = set()

    def recorrer(n: object) -> bool:
        if isinstance(n, Pot) and isinstance(n.base, Num):
            bases.add(n.base.n)
            return True
        if isinstance(n, Prod):
            return all(recorrer(f) for f in n.factores)
        return False

    return bases.pop() if recorrer(ec.izq) and recorrer(ec.der) and len(bases) == 1 else None


def _cambiar_base(n: object, vieja: int, nueva: int) -> object:
    if isinstance(n, Num):
        return Num(nueva) if n.n == vieja else n
    if isinstance(n, Pot):
        return Pot(_cambiar_base(n.base, vieja, nueva), n.exp)
    if isinstance(n, Prod):
        return Prod(tuple(_cambiar_base(f, vieja, nueva) for f in n.factores))
    return n


@dataclass(frozen=True)
class _Hueco:
    tipo: str          # "base" | "exp" | "termino"
    lado: str = ""     # "izq" | "der"
    ruta: tuple = ()
    original: int = 0


def _aplicar(ec: Ecuacion, huecos: list[_Hueco], valores: list[int]) -> Ecuacion:
    izq, der = ec.izq, ec.der
    for h, v in zip(huecos, valores):
        if h.tipo == "base":
            izq, der = _cambiar_base(izq, h.original, v), _cambiar_base(der, h.original, v)
        elif h.lado == "izq":
            izq = _reemplazar(izq, h.ruta, h.tipo, v)
        else:
            der = _reemplazar(der, h.ruta, h.tipo, v)
    return Ecuacion(izq, der, "")


def _solucion(ec: Ecuacion) -> Fraction | None:
    try:
        x = resolver(ec)
        return x if base_comun(ec) is not None else None
    except (SinSolucion, NoEsEcuacion):
        return None


def plantilla(ec: Ecuacion, por_hueco: int = 3, sin_original: bool = False) -> Plantilla | None:
    """Hasta 3 huecos {a}, {b}, {c}: la base común (si es una sola) y los
    números de los exponentes. La respuesta es lineal en los huecos de los
    exponentes y no depende de la base; se comprueban TODAS las combinaciones.
    Con `sin_original`, ningún hueco toma el valor del libro (anti-plagio)."""
    huecos: list[_Hueco] = []
    base = _base_unica(ec)
    if base is not None:
        huecos.append(_Hueco("base", original=base))
    for lado in ("der", "izq"):
        for ruta, tipo in _constantes(getattr(ec, lado)):
            huecos.append(_Hueco(tipo, lado, ruta, _valor_en(getattr(ec, lado), ruta, tipo)))
    x0 = _solucion(ec)
    if x0 is None:
        return None
    # Pendiente de cada hueco de exponente; sólo enteras (así toda combinación da x entera).
    elegidos: list[_Hueco] = []
    pendientes: list[Fraction] = []
    for h in huecos:
        if len(elegidos) == len(_NOMBRES):
            break
        if h.tipo == "base":
            elegidos.append(h)
            pendientes.append(Fraction(0))
            continue
        x1 = _solucion(_aplicar(ec, [h], [h.original + 1]))
        if x1 is None or (x1 - x0).denominator != 1 or x1 == x0:
            continue
        elegidos.append(h)
        pendientes.append(x1 - x0)
    if not elegidos or all(h.tipo == "base" for h in elegidos):
        return None
    listas: list[list[int]] = []
    for h in elegidos:
        if h.tipo == "base":
            bases = {2, 3, 5, 7} - {h.original} if sin_original else {2, 3, 5, h.original}
            listas.append(sorted(bases)[:por_hueco + 1])
        elif sin_original:
            listas.append([v for v in range(max(1, h.original - 1), h.original + por_hueco + 1)
                           if v != h.original][:por_hueco])
        else:
            listas.append([v for v in range(max(1, h.original - 1), h.original + por_hueco)][:por_hueco])
    import itertools
    for combinacion in itertools.product(*listas):
        esperado = x0 + sum(m * (v - h.original) for m, v, h in zip(pendientes, combinacion, elegidos))
        if _solucion(_aplicar(ec, elegidos, list(combinacion))) != esperado or not -60 <= esperado <= 99:
            return None
    ordenada = x0 - sum(m * h.original for m, h in zip(pendientes, elegidos))
    terminos = []
    for m, nombre in zip(pendientes, _NOMBRES):
        if m == 0:
            continue
        m = int(m)
        terminos.append(("" if m == 1 else "-" if m == -1 else f"{m} * ") + f"{{{nombre}}}")
    formula = " + ".join(terminos).replace("+ -", "- ")
    if ordenada:
        formula += f" + {int(ordenada)}" if ordenada > 0 else f" - {int(-ordenada)}"
    marcado = _aplicar(ec, elegidos, list(_MARCAS[:len(elegidos)]))
    texto = f"{_katex(marcado.izq)} = {_katex(marcado.der)}"
    for marca, nombre in zip(_MARCAS, _NOMBRES):
        texto = texto.replace(str(marca), f"{{{nombre}}}")
    # «^{x}» se leería como un hueco {x} sin declarar: en plantillas va «^x».
    texto = re.sub(r"\^\{x\}", "^x", texto)
    return Plantilla(texto, {n: l for n, l in zip(_NOMBRES, listas)}, formula)


def _rellenar(enunciado: str, valores: dict[str, int]) -> str:
    texto = enunciado
    for nombre, v in valores.items():
        texto = texto.replace(f"{{{nombre}}}", str(v))
    return texto.replace("^x", "^{x}")


def variante(ec: Ecuacion, desplazamiento: int) -> tuple[str, Fraction] | None:
    """Otra ecuación de la misma forma (para «Ahora tú»), con solución entera."""
    p = plantilla(ec)
    if p is None:
        return None
    import itertools
    nombres = list(p.variables)
    otras = []
    for combinacion in itertools.product(*(p.variables[n] for n in nombres)):
        texto = _rellenar(p.enunciado, dict(zip(nombres, combinacion)))
        if _compacto(texto) != _compacto(katex(ec)):
            otras.append(texto)
    if not otras:
        return None
    texto = otras[(desplazamiento - 1) % len(otras)]
    return texto, resolver(analizar(texto))


def _compacto(t: str) -> str:
    return re.sub(r"\s+", "", t)
