"""Álgebra simbólica para «Subir libro» (caps. de expresiones, productos
notables, factorización, ecuaciones e inecuaciones).

Lee la fórmula con el MISMO analizador del verificador del contrato
(`verificador.normalizar`), calcula la respuesta con SymPy y, antes de dar
por bueno un ítem o una plantilla, lo pasa por `verificar_ejercicio`: lo que
sale de aquí ya lo aceptó el verificador que usará el validador.

Alcance (lo demás se informa como «no admitido» con su motivo):

* Expresiones con letras: reducir/efectuar (forma desarrollada) o factorizar.
* Ecuaciones e inecuaciones en UNA incógnita (si la letra no es x, se
  escribe con x: el contrato verifica siempre en x).
* No: sistemas, intervalos, condiciones («a + b = 5, ab = 8; …»),
  identidades con parámetros (≡), relaciones y funciones.

Anti-plagio (decisión del cliente 2026-12-21): `plantilla` y `variante`
cambian los números del molde y nunca usan los del libro.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field

import sympy as sp

from verificador.base import ErrorVerificacion, Limites
from verificador.normalizar import Relacion, analizar_enunciado, resolver_literal, resolver_relacion, simbolo_variable
from verificador.sistemas import analizar_sistema, formatear_par
from verificador.latex import validar_latex
from verificador.verificar import verificar_cadena, verificar_ejercicio

from verificador import condicionado as VC
from verificador import intervalo as VN
from verificador import vieta as VV

from . import aritmetica as A
from . import condicionado as CO
from . import intervalo as IN
from . import sistemas as SI
from . import vieta as VI


class NoAlgebraico(ValueError):
    """La fórmula no es un ejercicio algebraico que se pueda verificar."""


X = simbolo_variable("x")
_LIM = Limites()

_RE_NOMBRE = re.compile(r"^\s*[A-Z](?:_\{?\w{1,3}\}?)?(?:\(\s*[a-z](?:\s*[,;]\s*[a-z])*\s*\))?\s*=\s*")
_RE_NO_ADMITIDO = (
    (re.compile(r"\\begin\{cases\}|\\left\\\{.*\\\\"), "es un sistema de ecuaciones"),
    (re.compile(r"\\equiv"), "es una identidad con parámetros (≡)"),
    (re.compile(r"\\langle|\\rangle|\\cup|\\cap|\\in\b|\\infty"), "usa intervalos o conjuntos"),
    (re.compile(r"[;]|,\s*[a-zA-Z]"), "trae condiciones o varias expresiones"),
    (re.compile(r"\\Delta|\\sqrt\[|x_\{?\d"), "usa notación que el verificador no admite (Δ, raíces n-ésimas, raíces x₁)"),
)
_RE_FACTORIZA = re.compile(r"factori", re.I)


def separar_letras(t: str) -> str:
    """«2ab» → «2a b»: el verificador rechaza letras pegadas (¿ab o a·b?)."""
    partes = re.split(r"(\\[A-Za-z]+)", t)
    return "".join(p if p.startswith("\\") else re.sub(r"(?<=[a-z])(?=[a-z])", " ", p) for p in partes)


def preparar(katex: str) -> str:
    t = SI.normalizar((katex or "").strip())
    if SI.es_sistema(t):
        # Cada ecuación se prepara aparte («\\begin{cases}» no es un producto de letras).
        try:
            return SI.a_katex([preparar(f) for f in SI.filas(t)])
        except ErrorVerificacion as e:
            raise NoAlgebraico(e.motivo) from e
    for patron, motivo in _RE_NO_ADMITIDO:
        if patron.search(t):
            raise NoAlgebraico(motivo)
    sin = _RE_NOMBRE.sub("", t, count=1)
    if "=" not in sin and "<" not in sin and ">" not in sin and "\\le" not in sin and "\\ge" not in sin:
        t = sin  # «E = (x+3)^2 - x(x+6)»: «E» es el nombre
    t = t.replace("\\left", "").replace("\\right", "")
    t = t.replace("[", "(").replace("]", ")")  # «x − [5x + 2]»: agrupación
    t = re.sub(r"\\[,;:! ]", " ", t)
    t = re.sub(r"\^\{\s*1\s*\}|\^1(?![\d.])", "", t)  # «7x^1» es «7x» (exponente 1 que no se escribe)
    t = re.sub(r"\\geqslant|\\geq", r"\\ge", re.sub(r"\\leqslant|\\leq", r"\\le", t))
    return re.sub(r"\s+", " ", separar_letras(t)).strip()


def _letras(t: str) -> set[str]:
    sin_comandos = re.sub(r"\\[A-Za-z]+", " ", t)
    return set(re.findall(r"(?<![A-Za-z])[a-z](?![A-Za-z])", sin_comandos))


def _renombrar(t: str, vieja: str, nueva: str) -> str:
    partes = re.split(r"(\\[A-Za-z]+)", t)
    return "".join(p if p.startswith("\\") else re.sub(rf"(?<![A-Za-z]){vieja}(?![A-Za-z])", nueva, p) for p in partes)


# ── Ítem ─────────────────────────────────────────────────────────────────────

@dataclass
class Item:
    katex: str          # enunciado para la pizarra (y para el verificador)
    tipo: str           # "expresion" | "ecuacion" | "inecuacion" | "sistema" | "vieta" | "condicionado" | "intervalo"
    accion: str         # "reducir" | "factorizar" | "resolver" | "calcular" (raíces)
    valor: object       # sp.Expr (expresión), sp.Set (relación) o par (x, y) (sistema)
    respuesta: str      # KaTeX que el verificador acepta
    expr: object = None  # sp.Expr del enunciado (expresión) o Relacion
    grado: int = 1
    letras: set[str] = field(default_factory=set)
    contexto: str | None = None  # frase previa para la voz («Si los términos son semejantes…»)
    metodo: str = "reduccion"    # sistema: «reduccion» | «sustitucion» | «igualacion»

    @property
    def racional(self) -> bool:
        return isinstance(self.valor, sp.FiniteSet) and all(v.is_rational for v in self.valor)

    @property
    def literal(self) -> bool:
        """Ecuación con parámetros: la solución es una expresión en letras."""
        return isinstance(self.valor, sp.FiniteSet) and any(v.free_symbols for v in self.valor)

    @property
    def entera(self) -> bool:
        return isinstance(self.valor, sp.FiniteSet) and all(v.is_integer for v in self.valor)


def _verificado(enunciado: str, respuesta: str) -> bool:
    return verificar_ejercicio({"enunciado": enunciado, "respuesta": respuesta}).ok


def formatear_conjunto(sol: sp.Set) -> str:
    if isinstance(sol, sp.FiniteSet) and len(sol) >= 1:
        valores = sorted(sol, key=lambda v: float(v))
        if len(valores) == 1:
            return sp.latex(valores[0])
        return "\\{" + ", ".join(sp.latex(v) for v in valores) + "\\}"
    if isinstance(sol, sp.Interval):
        a, b = sol.start, sol.end
        menor_izq = "<" if sol.left_open else "\\le"
        menor_der = "<" if sol.right_open else "\\le"
        if a == -sp.oo and b != sp.oo:
            return f"x {menor_der} {sp.latex(b)}"
        if b == sp.oo and a != -sp.oo:
            return f"x {'>' if sol.left_open else '\\ge'} {sp.latex(a)}"
        if a != -sp.oo and b != sp.oo:
            return f"{sp.latex(a)} {menor_izq} x {menor_der} {sp.latex(b)}"
    raise NoAlgebraico("la solución no es un conjunto finito ni un intervalo")


def _una_fraccion(e: sp.Expr) -> str:
    """«2r/5 − q/5» → «\\frac{2 r - q}{5}»; sin denominador, el polinomio ordenado."""
    numerador, denominador = sp.together(e).as_numer_denom()
    numerador, denominador = sp.expand(numerador), sp.expand(denominador)
    if denominador == 1:
        return latex_ordenado(numerador)
    if denominador.could_extract_minus_sign():
        numerador, denominador = -numerador, -denominador
    signo = ""
    if numerador.could_extract_minus_sign() and not numerador.is_Add:
        signo, numerador = "- ", -numerador
    return f"{signo}\\frac{{{latex_ordenado(numerador)}}}{{{latex_ordenado(denominador)}}}"


def _grado(e: sp.Expr) -> int:
    try:
        return int(sp.Poly(e, *sorted(e.free_symbols, key=str)).total_degree()) if e.free_symbols else 0
    except (sp.PolynomialError, sp.GeneratorsNeeded):
        return 3


def _analizar_sistema(t: str) -> Item:
    """Sistema 2×2 lineal en x, y con solución única; la respuesta es el par «(4; 2)»."""
    try:
        sistema = analizar_sistema(t, _LIM)
    except ErrorVerificacion as e:
        raise NoAlgebraico(e.motivo) from e
    except Exception as e:
        raise NoAlgebraico("no se pudo leer el sistema") from e
    item = Item(t, "sistema", "resolver", tuple(sistema.solucion), formatear_par(sistema.solucion), sistema, 1, {"x", "y"})
    if not _verificado(item.katex, item.respuesta):
        raise NoAlgebraico("el verificador no acepta la respuesta calculada")
    return item


def _analizar_vieta(t: str) -> Item:
    """Suma, producto… de las raíces de una cuadrática, o el parámetro que cumple una condición."""
    try:
        v = VV.analizar_vieta(t, _LIM)
    except ErrorVerificacion as e:
        raise NoAlgebraico(e.motivo) from e
    except Exception as e:
        raise NoAlgebraico("no se pudo leer la ecuación y lo que se pregunta") from e
    if v.valor is not None and v.valor.free_symbols:
        raise NoAlgebraico("lo que se pregunta depende de letras sin condición que las fije")
    valor = v.valor if v.valor is not None else tuple(v.soluciones)
    letras = {"x"} | ({str(v.parametro)} if v.parametro is not None else set())
    item = Item(t, "vieta", "calcular", valor, VV.formatear(v), v, 2, letras)
    if not _verificado(item.katex, item.respuesta):
        raise NoAlgebraico("el verificador no acepta la respuesta calculada")
    return item


def _analizar_condicionado(t: str) -> Item:
    """«a + b = 3; ab = 2; M = a² + b²»: el valor pedido con las condiciones."""
    try:
        try:
            c = VC.analizar_condicionado(t, _LIM)
        except ErrorVerificacion as e:
            if "único valor" not in e.motivo or len(t.split(";\\ ")) != 3:
                raise
            # Dos valores (±6): se añade «a > b > 0», como hace el libro en otro ejercicio.
            letras = sorted(_letras(re.sub(r"^\s*[A-Z]\s*=\s*", "", t.split(";\\ ")[2])))
            if len(letras) != 2:
                raise
            t = f"{t};\\ {letras[0]} > {letras[1]} > 0"
            c = VC.analizar_condicionado(t, _LIM)
    except ErrorVerificacion as e:
        raise NoAlgebraico(e.motivo) from e
    except Exception as e:
        raise NoAlgebraico("no se pudieron leer las condiciones") from e
    letras = {str(v) for v in c.incognitas} | {str(v) for v in c.parametros}
    item = Item(t, "condicionado", "calcular", c.valor, VC.formatear(c), c, 2, letras)
    if not _verificado(item.katex, item.respuesta):
        raise NoAlgebraico("el verificador no acepta la respuesta calculada")
    return item


def _analizar_intervalo(t: str) -> Item:
    """Intervalos: una desigualdad, operaciones de conjuntos, valores de una expresión, máximos y mínimos."""
    try:
        c = VN.analizar_intervalo(t, _LIM)
    except ErrorVerificacion as e:
        raise NoAlgebraico(e.motivo) from e
    except Exception as e:
        raise NoAlgebraico("no se pudo leer el intervalo") from e
    if c.valor in (sp.S.EmptySet, sp.S.Reals):
        raise NoAlgebraico("el resultado es vacío o todos los reales: no hay nada que practicar")
    letras = ({str(c.variable)} if c.variable is not None else set()) | {str(l) for l in c.letras}
    item = Item(t, "intervalo", "calcular", c.valor, VN.formatear(c), c, 1, letras)
    if not _verificado(item.katex, item.respuesta):
        raise NoAlgebraico("el verificador no acepta la respuesta calculada")
    return item


def analizar(katex: str, instruccion: str | None = None) -> Item:
    intervalo = IN.armar(katex, instruccion)
    if intervalo is not None:
        return _analizar_intervalo(intervalo)
    if IN.es_tema(katex, instruccion):
        raise NoAlgebraico(IN.motivo_rechazo(katex, instruccion))
    vieta = VI.armar(katex, instruccion, preparar)
    if vieta is not None:
        return _analizar_vieta(vieta)
    condicionado = CO.armar(katex, separar_letras)
    if condicionado is not None:
        return _analizar_condicionado(condicionado)
    if VV.tiene_raices(katex or ""):
        raise NoAlgebraico("pregunta sobre las raíces x₁, x₂ que no se pudo leer (falta la ecuación o lo que se pide)")
    t = preparar(katex)
    if SI.es_sistema(t):
        return _analizar_sistema(t)
    try:
        s = analizar_enunciado(t, _LIM)
    except ErrorVerificacion as e:
        raise NoAlgebraico(e.motivo) from e
    except Exception as e:  # el analizador falla cerrado
        raise NoAlgebraico("no se pudo leer la fórmula") from e
    if isinstance(s, Relacion):
        libres = s.izquierda.free_symbols | s.derecha.free_symbols
        if s.op == "=" and X in libres and len(libres) > 1 and not any(str(v) in "yz" for v in libres - {X}):
            # Ecuación literal («Resuelve en x: 3x + m + 1 = 2x + 2m»): las otras
            # letras son parámetros; la solución es una expresión en ellas.
            try:
                sol = resolver_literal(s, X)
            except ErrorVerificacion as e:
                raise NoAlgebraico(e.motivo) from e
            # «a/5 + 2b/5» se escribe como en el libro: una sola fracción.
            respuesta = _una_fraccion(sol)
            item = Item(t, "ecuacion", "resolver", sp.FiniteSet(sol), respuesta, s, 1, {str(v) for v in libres})
            if not _verificado(item.katex, item.respuesta):
                raise NoAlgebraico("el verificador no acepta la respuesta calculada")
            return item
        if len(libres) != 1:
            raise NoAlgebraico("no es una ecuación de una incógnita" if libres else "no tiene incógnita")
        letra = str(next(iter(libres)))
        if letra != "x":
            if "x" in _letras(t):
                raise NoAlgebraico("no es una ecuación de una incógnita")
            t = _renombrar(t, letra, "x")
            s = analizar_enunciado(t, _LIM)
        try:
            sol = resolver_relacion(s, X)
        except ErrorVerificacion as e:
            raise NoAlgebraico(e.motivo) from e
        if sol in (sp.S.EmptySet, sp.S.Reals):
            raise NoAlgebraico("no tiene una solución que practicar (ninguna o todas)")
        if isinstance(sol, sp.FiniteSet) and not all(v.is_real for v in sol):
            raise NoAlgebraico("no tiene soluciones reales")
        respuesta = formatear_conjunto(sol)
        item = Item(t, "ecuacion" if s.op == "=" else "inecuacion", "resolver", sol, respuesta, s,
                    _grado(sp.expand(s.izquierda - s.derecha)), {"x"})
    else:
        if not s.free_symbols:
            raise NoAlgebraico("no tiene letras (es aritmética)")
        accion = "factorizar" if instruccion and _RE_FACTORIZA.search(instruccion) else "reducir"
        letras = {str(v) for v in s.free_symbols}
        if accion == "factorizar":
            valor = sp.factor(s)
            if not isinstance(valor, (sp.Mul, sp.Pow)) or sp.expand(valor) != sp.expand(s):
                raise NoAlgebraico("no se factoriza con coeficientes enteros")
            respuesta = latex_factorizado(s)
        else:
            valor = sp.expand(s)
            # Con x y otras letras, el orden del libro: «x² + bx + ax + ab».
            respuesta = sp.latex(valor, order="rev-lex") if "x" in letras and len(letras) > 1 else sp.latex(valor)
        if _compacto(respuesta) == _compacto(t):
            raise NoAlgebraico("no hay nada que reducir")
        item = Item(t, "expresion", accion, valor, respuesta, s, _grado(sp.expand(s)),
                    {str(v) for v in s.free_symbols})
    if not _verificado(item.katex, item.respuesta):
        raise NoAlgebraico("el verificador no acepta la respuesta calculada")
    return item


def _compacto(t: str) -> str:
    return re.sub(r"\s+|\\cdot|\{|\}", "", t)


def _puntaje_sistema(item: Item) -> int:
    """Básico: una incógnita se elimina sumando o restando tal cual. Intermedio:
    hay que multiplicar. Avanzado: filas desordenadas o solución con fracciones."""
    extra = min(len(item.katex) // 30, 4)
    if not all(v.is_integer for v in item.valor) or not SI.en_forma_ordenada(item.katex):
        return 26 + extra
    (a1, b1, _), (a2, b2, _) = SI.coeficientes(item.katex)[:2]
    return (6 if abs(a1) == abs(a2) or abs(b1) == abs(b2) else 16) + extra


def _puntaje_vieta(item: Item) -> int:
    """Básico: suma o producto con la ecuación ya ordenada. Intermedio: hay que
    ordenarla, o se halla un parámetro. Avanzado: expresiones como x₁² + x₂²
    o condiciones con dos valores del parámetro."""
    v = item.expr
    extra = 0 if VI.en_general(v) else 6
    simple = VI.que_pregunta(v) in ("la suma de sus raíces", "el producto de sus raíces")
    if v.es_condicion:
        return 14 + extra + (12 if len(v.soluciones) > 1 or not VI.condicion_simple(v) else 0)
    return 4 + extra + (0 if simple else 10)


def puntaje(item: Item) -> int:
    if item.tipo == "sistema":
        return _puntaje_sistema(item)
    if item.tipo == "vieta":
        return _puntaje_vieta(item)
    if item.tipo == "condicionado":
        return CO.puntaje(item.expr, item.katex)
    if item.tipo == "intervalo":
        return IN.puntaje(item.expr, item.katex)
    base = item.expr if item.tipo == "expresion" else (item.expr.izquierda - item.expr.derecha)
    return int(sp.count_ops(base)) + 4 * item.grado + len(item.katex) // 12


def dificultad(item: Item) -> str:
    p = puntaje(item)
    return "Básico" if p <= 12 else "Intermedio" if p <= 24 else "Avanzado"


# ── Voz ──────────────────────────────────────────────────────────────────────

_NOMBRE_LETRA = {"x": "equis", "y": "ye", "z": "zeta", "a": "a", "b": "be", "c": "ce", "m": "eme", "n": "ene",
                 "p": "pe", "q": "cu", "r": "erre", "s": "ese", "t": "te", "k": "ka", "w": "doble ve",
                 "h": "hache", "g": "ge", "d": "de", "f": "efe", "j": "jota", "l": "ele", "u": "u", "v": "ve"}


def _voz_potencia(base: str, n: sp.Expr) -> str:
    if n == 2:
        return f"{base} al cuadrado"
    if n == 3:
        return f"{base} al cubo"
    return f"{base} a la {A.numero_en_voz(int(n))}" if n.is_integer and n > 0 else f"{base} elevado a {voz(n)}"


def _voz_factor(f: sp.Expr) -> str:
    if f.is_Symbol:
        return _NOMBRE_LETRA.get(str(f), str(f))
    if f.is_Pow and f.exp.is_Integer and f.exp > 0:
        base = _voz_factor(f.base) if (f.base.is_Symbol) else f"el paréntesis {voz(f.base)}"
        return _voz_potencia(base, f.exp)
    if f.is_Add:
        return f"el paréntesis {voz(f)}"
    if f.is_Pow or f.is_Mul:
        return voz_katex(sp.latex(f))  # «1/(a + b)», potencias con exponente no natural
    return voz(f)


def voz(e: object) -> str:
    """Lectura en español, sin LaTeX: «tres equis al cuadrado más cinco»."""
    if isinstance(e, tuple):  # solución de un sistema
        return f"equis igual a {voz(e[0])} y ye igual a {voz(e[1])}"
    if isinstance(e, sp.Set):
        if isinstance(e, sp.FiniteSet):
            valores = list(e) if any(v.free_symbols for v in e) else sorted(e, key=float)
            return " o ".join(f"equis igual a {voz(v)}" for v in valores)
        return formatear_conjunto(e).replace("\\le", "menor o igual que").replace("\\ge", "mayor o igual que") \
            .replace("<", "menor que").replace(">", "mayor que").replace("x", "equis")
    e = sp.sympify(e)
    if e.free_symbols and sp.denom(sp.together(e)).free_symbols:
        return voz_katex(sp.latex(e))  # «−ab/(a + b)»: se lee como está escrita
    if e.is_Rational:
        return A.numero_en_voz(A.Fraction(int(e.p), int(e.q)))
    if e.is_Pow and e.exp == sp.Rational(1, 2):
        return f"raíz cuadrada de {voz(e.base)}"
    if e.is_Add:
        partes = []
        for k, termino in enumerate(sp.Add.make_args(e) if False else e.as_ordered_terms()):
            negativo = termino.could_extract_minus_sign()
            texto = voz(-termino if negativo else termino)
            partes.append(("menos " if negativo else "") + texto if k == 0 else ("menos " if negativo else "más ") + texto)
        return " ".join(partes)
    if e.is_Mul:
        coef, resto = e.as_coeff_Mul()
        if coef == -1:
            return "menos " + voz(resto)
        if coef < 0:
            return "menos " + voz(-e)
        factores = [_voz_factor(f) for f in sp.Mul.make_args(resto)]
        cabeza = "" if coef == 1 else voz(coef) + " "
        if any(f.startswith("el paréntesis") for f in factores):
            return cabeza + " por ".join(factores)
        return cabeza + " ".join(factores)
    return _voz_factor(e)


def _grupo(t: str, i: int) -> tuple[str, int]:
    """Contenido de «{…}» que empieza en t[i] y la posición siguiente."""
    if i >= len(t):
        return "", i
    if t[i] != "{":
        return t[i], i + 1
    nivel = 0
    for j in range(i, len(t)):
        if t[j] == "{":
            nivel += 1
        elif t[j] == "}":
            nivel -= 1
            if nivel == 0:
                return t[i + 1:j], j + 1
    return t[i + 1:], len(t)


_SIGNOS_VOZ = {"+": "más", "-": "menos", "=": "igual a", "<": "menor que", ">": "mayor que", "(": "abre paréntesis",
               ")": "cierra paréntesis", "[": "abre corchete", "]": "cierra corchete", "/": "entre"}
_COMANDOS_VOZ = {"\\cdot": "por", "\\times": "por", "\\div": "entre", "\\le": "menor o igual que",
                 "\\ge": "mayor o igual que", "\\{": "abre llave", "\\}": "cierra llave"}


def voz_katex(t: str) -> str:
    """Lectura del enunciado TAL COMO ESTÁ (sin simplificar): «tres equis más cinco equis»."""
    if SI.es_sistema(t):
        try:
            return "el sistema formado por " + ", y ".join(voz_katex(f).rstrip(", ") for f in SI.filas(t))
        except ErrorVerificacion:
            pass
    salida: list[str] = []
    i = 0
    while i < len(t):
        c = t[i]
        if c.isspace():
            i += 1
            continue
        if c == "\\":
            m = re.match(r"\\[A-Za-z]+|\\.", t[i:])
            cmd = m.group()
            i += len(cmd)
            if cmd == "\\frac":
                num, i = _grupo(t, i)
                den, i = _grupo(t, i)
                n, d = voz_katex(num), voz_katex(den)
                salida.append(f"la fracción {n}, entre {d}," if " " in n or " " in d else f"{n} entre {d}")
            elif cmd == "\\sqrt":
                rad, i = _grupo(t, i)
                salida.append(f"raíz cuadrada de {voz_katex(rad)}")
            elif cmd in _COMANDOS_VOZ:
                salida.append(_COMANDOS_VOZ[cmd])
            continue
        if c == "^":
            exp, i = _grupo(t, i + 1)
            e = exp.strip()
            salida.append("al cuadrado" if e == "2" else "al cubo" if e == "3" else
                          f"a la {A.numero_en_voz(int(e))}" if e.isdigit() else f"elevado a {voz_katex(e)}")
            continue
        if c.isdigit():
            m = re.match(r"\d+", t[i:])
            salida.append(A.numero_en_voz(int(m.group())))
            i += len(m.group())
            continue
        if c.isalpha():
            sub = re.match(r"x_\{?([12])\}?", t[i:])
            if sub:  # raíces x₁, x₂ («x_1 x_2» se lee «equis uno por equis dos»)
                if salida and salida[-1] in ("equis uno", "equis dos"):
                    salida.append("por")
                salida.append("equis " + ("uno" if sub.group(1) == "1" else "dos"))
                i += len(sub.group())
                continue
            salida.append(_NOMBRE_LETRA.get(c, c))
            i += 1
            continue
        if c in _SIGNOS_VOZ:
            salida.append(_SIGNOS_VOZ[c])
        i += 1
    return " ".join(salida)


def voz_item(item: Item) -> str:
    return voz_katex(item.katex)


def locucion(item: Item) -> str:
    if item.tipo == "vieta":
        return VI.locucion(item.expr, voz_katex)
    if item.tipo == "condicionado":
        return CO.locucion(item.expr, item.katex, voz_katex)
    if item.tipo == "intervalo":
        return IN.locucion(item.expr, item.katex, voz_katex)
    verbo = {"reducir": "Reduce", "factorizar": "Factoriza", "resolver": "Resuelve"}[item.accion]
    texto = voz_item(item)
    previo = f"{item.contexto} " if item.contexto else ""
    if len(texto) > 220:
        return previo + (f"{verbo} la expresión de la pizarra." if item.tipo == "expresion" else f"{verbo} la de la pizarra.")
    return f"{previo}{verbo}: {texto}."


def pistas(item: Item) -> list[str]:
    if item.tipo == "sistema":
        return SI.pistas(item.metodo)
    if item.tipo == "vieta":
        return VI.pistas(item.expr)
    if item.tipo == "condicionado":
        return CO.pistas(item.expr)
    if item.tipo == "intervalo":
        return IN.pistas(item.expr)
    if item.accion == "factorizar":
        return ["Busca primero un factor común a todos los términos y sácalo.",
                "Si no hay factor común, prueba una identidad: diferencia de cuadrados, trinomio cuadrado "
                "perfecto o el aspa simple.",
                "Comprueba multiplicando los factores: debes volver a la expresión de la pizarra."]
    if item.tipo == "expresion":
        return ["Quita los paréntesis: multiplica término a término o usa el producto notable que corresponda.",
                "Recuerda que al multiplicar potencias de la misma base se suman los exponentes.",
                "Junta los términos semejantes sumando sus coeficientes y ordena de mayor a menor grado."]
    if item.tipo == "inecuacion":
        return ["Resuélvela como una ecuación: quita paréntesis y denominadores.",
                "Si multiplicas o divides entre un número negativo, el sentido de la desigualdad cambia.",
                "Escribe la solución como una desigualdad con equis sola."]
    if item.grado >= 2:
        return ["Pasa todo a un lado para que quede igualado a cero y ordénalo.",
                "Factoriza con el aspa simple o usa la fórmula general.",
                "Iguala cada factor a cero: cada uno te da una solución."]
    return ["Quita los paréntesis y, si hay fracciones, multiplica todo por el mínimo común múltiplo.",
            "Pasa los términos con equis a un lado y los números al otro.",
            "Divide entre el número que acompaña a equis y comprueba reemplazando."]


def _terminos_superiores(t: str) -> int:
    nivel, n = 0, 1
    for k, c in enumerate(t):
        if c in "([{":
            nivel += 1
        elif c in ")]}":
            nivel -= 1
        elif c in "+-" and nivel == 0 and k > 0 and t[:k].strip():
            n += 1
    return n


def _titulo_factorizar(e: sp.Expr) -> str:
    """Por la estructura (forma desarrollada y factores), no por cómo se escribió."""
    d = sp.expand(e)
    terminos = sp.Add.make_args(d)
    comun = sp.gcd_list(list(terminos)) if len(terminos) > 1 else 1
    if comun not in (1, -1):
        return "Factorizar por factor común"
    _c, factores = sp.factor_list(d)
    if len(terminos) == 2 and terminos[0].could_extract_minus_sign() != terminos[1].could_extract_minus_sign():
        return "Factorizar una diferencia de cuadrados"
    if len(terminos) == 3:
        if any(m == 2 for _f, m in factores):
            return "Factorizar un trinomio cuadrado perfecto"
        return "Factorizar un trinomio por aspa simple"
    if len(terminos) == 4:
        return "Factorizar por agrupación de términos"
    return "Factorizar"


def titulo(item: Item) -> str:
    """Título por la FORMA del enunciado (el texto, no la versión simplificada)."""
    t = item.katex.replace(" ", "")
    if item.tipo == "sistema":
        return SI.titulo(item.metodo)
    if item.tipo == "vieta":
        return VI.titulo(item.expr)
    if item.tipo == "condicionado":
        return CO.titulo(item.expr)
    if item.tipo == "intervalo":
        return IN.titulo(item.expr)
    if item.accion == "factorizar":
        return _titulo_factorizar(item.expr)
    if item.tipo == "inecuacion":
        return "Resolver una inecuación de primer grado"
    if item.tipo == "ecuacion":
        if item.grado == 2:
            return "Resolver una ecuación cuadrática"
        return "Resolver una ecuación con fracciones" if "\\frac" in t else "Resolver una ecuación de primer grado"
    if re.search(r"\)\^\{?2\}?", t):
        return "Desarrollar un binomio al cuadrado"
    if re.search(r"\)\(", t) and re.search(r"\([^()]*[+-][^()]*\)\(", t):
        return "Multiplicar polinomios"
    if re.search(r"[\w}]\(|\)[a-z\d]", t) and re.search(r"\([^()]*[a-z\d}][+-][^()]*\)", t):
        return "Multiplicar un monomio por un polinomio"
    if _terminos_superiores(t) > 1:
        return "Reducir términos semejantes"
    return "Multiplicar monomios"


# ── Plantillas y variantes (anti-plagio) ─────────────────────────────────────

def _es_coeficiente(t: str, pos: int, largo: int) -> bool:
    """«3x», «2(x+1)», «\\frac{x}{5}»: el número no puede pasar a valer 1."""
    despues = t[pos + largo:].lstrip()
    antes = t[:pos].rstrip()
    return bool(despues[:1] and (despues[0].isalpha() or despues[0] in "(\\")) or (antes.endswith("}{") and despues.startswith("}"))


def _literales(t: str) -> list[tuple[int, int, int]]:
    """(posición, largo, valor) de los enteros que no son exponentes ni subíndices."""
    salida: list[tuple[int, int, int]] = []
    pila: list[bool] = []
    exponente = False
    i = 0
    while i < len(t):
        c = t[i]
        if c == "\\":
            m = re.match(r"\\[A-Za-z]+", t[i:])
            i += len(m.group()) if m else 2
            continue
        if c in "^_":
            exponente = True
            i += 1
            continue
        if c == "{":
            pila.append(exponente or (pila[-1] if pila else False))
            exponente = False
            i += 1
            continue
        if c == "}":
            if pila:
                pila.pop()
            i += 1
            continue
        if c.isdigit():
            m = re.match(r"\d+(?:\.\d+)?", t[i:])
            lit = m.group()
            if exponente:
                lit = lit[0]
            dentro = exponente or (pila[-1] if pila else False)
            if not dentro and "." not in lit:
                salida.append((i, len(lit), int(lit)))
            exponente = False
            i += len(lit)
            continue
        if not c.isspace():
            exponente = False
        i += 1
    return salida


def _valores(v: int, minimo: int = 1) -> list[int]:
    return sorted([w for w in (v + 1, v + 2, v - 1, v + 3, v - 2) if w >= minimo and w != v][:3])


def _valores_de(t: str, literal: tuple[int, int, int], paso: int = 1) -> list[int]:
    pos, largo, v = literal
    if _es_coeficiente(t, pos, largo):
        return _valores(v, 2)
    if paso > 1:
        # Ecuación «2x − 3 = 9»: las constantes se mueven de 2 en 2, así la
        # solución sigue siendo entera en todas las combinaciones.
        return sorted([w for w in (v + paso, v + 2 * paso, v - paso, v + 3 * paso) if w >= 1][:3])
    return _valores(v, 1)


def _paso_lineal(item: Item) -> int:
    if item.tipo in ("expresion", "intervalo") or item.grado != 1:
        return 1
    a = sp.expand(item.expr.izquierda - item.expr.derecha).coeff(X, 1)
    return abs(int(a)) if a.is_Integer and abs(a) > 1 else 1


def _con_huecos(t: str, elegidos: list[tuple[int, int, int]], nombres: list[str]) -> str:
    texto = t
    for (pos, largo, _v), nombre in sorted(zip(elegidos, nombres), key=lambda z: -z[0][0]):
        texto = texto[:pos] + "{" + nombre + "}" + texto[pos + largo:]
    return texto


def _rellenar(t: str, valores: dict[str, int]) -> str:
    for nombre, v in valores.items():
        t = t.replace("{" + nombre + "}", str(v))
    return t


def _literales_utiles(item: Item) -> list[tuple[int, int, int]]:
    """Los números que se pueden cambiar: en una pregunta de valor sobre raíces,
    sólo los de la ecuación (lo que se pregunta se conserva); en una condición,
    también el número de la condición («x₁ + x₂ = 3» → «= 2»)."""
    literales = [l for l in _literales(item.katex) if l[2] >= 1]
    if item.tipo == "vieta" and not item.expr.es_condicion:
        fin = item.katex.index(";")
        literales = [l for l in literales if l[0] < fin]
    if item.tipo == "condicionado":  # sólo los datos de las condiciones (lo pedido se conserva)
        fin = item.katex.index(";\\ ", item.katex.index(";\\ ") + 1)
        literales = [l for l in literales if l[0] < fin]
    return literales


@dataclass(frozen=True)
class Plantilla:
    enunciado: str
    variables: dict
    formula: str


def _nombres_huecos(item: Item) -> list[str]:
    for opcion in (["a", "b", "c"], ["m", "n", "p"], ["k", "q", "r"]):
        if not set(opcion) & item.letras:
            return opcion
    return [n for n in "kqrstuvw" if n not in item.letras][:3]


def _comodines(item: Item, usados: list[str]) -> list[str]:
    reservados = item.letras | set(usados) | {"x", "e", "i", "o"}
    return [n for n in "zwvutsrqkhgfdjl" if n not in reservados][:3]


def _formula(item: Item, plantilla_texto: str, nombres: list[str]) -> str | None:
    comodines = _comodines(item, nombres)
    texto = plantilla_texto
    for n, c in zip(nombres, comodines):
        texto = texto.replace("{" + n + "}", f"{c}")
    if item.tipo == "condicionado":
        formula = CO.formula_simbolica(texto, separar_letras)
        if formula is None:
            return None
        for n, c in zip(nombres, comodines):
            formula = re.sub(rf"(?<![A-Za-z\\]){c}(?![A-Za-z])", "{" + n + "}", formula)
        return formula
    if item.tipo == "vieta":
        formula = VI.formula_simbolica(item.expr, texto)
        if formula is None:
            return None
        for n, c in zip(nombres, comodines):
            formula = re.sub(rf"(?<![A-Za-z\\]){c}(?![A-Za-z])", "{" + n + "}", formula)
        return formula
    try:
        s = analizar_enunciado(separar_letras(texto), _LIM)
    except Exception:
        return None
    if item.tipo == "expresion":
        if item.accion != "reducir" or isinstance(s, Relacion):
            return None
        valor = sp.expand(s)
        letras = sorted((sp.Symbol(l) for l in item.letras), key=str)
        formula = sp.latex(sp.collect(valor, [v for v in valor.free_symbols if str(v) in item.letras]) if letras else valor)
    else:
        if not isinstance(s, Relacion):
            return None
        diferencia = sp.expand(s.izquierda - s.derecha)
        if item.tipo == "inecuacion":
            if sp.degree(diferencia, X) != 1:
                return None
            coef = diferencia.coeff(X, 1)
            if coef.free_symbols or coef == 0:
                return None
            borde = sp.simplify(-(diferencia - coef * X) / coef)
            op = s.op if coef > 0 else {"<": ">", ">": "<", "<=": ">=", ">=": "<="}[s.op]
            formula = f"x {op.replace('<=', '\\le').replace('>=', '\\ge')} {sp.latex(borde)}"
        else:
            soluciones = sp.solve(diferencia, X)
            if not soluciones or len(soluciones) > 2:
                return None
            soluciones = [sp.simplify(v) for v in soluciones]
            if len(soluciones) == 1:
                formula = sp.latex(soluciones[0])
            else:
                formula = "\\{" + ", ".join(sp.latex(v) for v in soluciones) + "\\}"
    for n, c in zip(nombres, comodines):
        formula = re.sub(rf"(?<![A-Za-z\\]){c}(?![A-Za-z])", "{" + n + "}", formula)
    return formula


def _aceptable(item: Item, otro: Item) -> bool:
    """Una instancia sirve si es del mismo tipo y tan «limpia» como el molde."""
    if otro.tipo != item.tipo or otro.accion != item.accion or not _fracciones_reducidas(otro.katex):
        return False
    if item.accion == "factorizar":
        return titulo(item) == titulo(otro) and _forma_factorizada(item.expr) == _forma_factorizada(otro.expr)
    if item.tipo == "ecuacion":
        if item.entera and not otro.entera:
            return False
        if item.racional and not otro.racional:
            return False
        if len(otro.valor) != len(item.valor) or otro.literal != item.literal:
            return False
        if item.literal:  # la solución sigue siendo un polinomio en los parámetros si lo era
            return all(sp.denom(sp.together(v)) == 1 for v in otro.valor) or not all(
                sp.denom(sp.together(v)) == 1 for v in item.valor)
        return all(abs(float(v)) <= 99 for v in otro.valor)
    if item.tipo == "vieta":
        return VI.aceptable(item.expr, otro.expr)
    if item.tipo == "condicionado":
        return CO.aceptable(item.expr, otro.expr, item.katex, otro.katex)
    if item.tipo == "intervalo":
        return IN.aceptable(item.expr, otro.expr)
    if item.tipo == "inecuacion":
        mismo_sentido = isinstance(item.valor, sp.Interval) and isinstance(otro.valor, sp.Interval) and (
            (item.valor.start == -sp.oo) == (otro.valor.start == -sp.oo) and (item.valor.end == sp.oo) == (otro.valor.end == sp.oo))
        return mismo_sentido and all(
            (v in (sp.oo, -sp.oo)) or (v.is_rational and sp.Rational(v).q <= 12) for v in (otro.valor.start, otro.valor.end))
    return True


def _forma_factorizada(e: sp.Expr) -> tuple:
    """(¿contenido numérico 1?, grados y multiplicidades de los factores)."""
    coef, factores = sp.factor_list(e)
    return (abs(coef) == 1, tuple(sorted((int(sp.Poly(f).total_degree()), m) for f, m in factores)))


def _entre_llaves(texto: str, i: int) -> tuple[str, int]:
    """El grupo «{...}» que empieza en `i` (llaves anidadas): (contenido, fin)."""
    profundidad = 0
    for j in range(i, len(texto)):
        if texto[j] == "{":
            profundidad += 1
        elif texto[j] == "}":
            profundidad -= 1
            if profundidad == 0:
                return texto[i + 1:j], j + 1
    raise ValueError("llave sin cerrar")


def formula_plana(formula: str) -> str:
    """La fórmula en la notación que evalúa la app (`lib/docente/validador.ts`):
    «\\frac{A}{B}» → «(A)/(B)», «\\left( … \\right)» → «( … )». Los huecos
    «{a}» y los exponentes «x^{2}» quedan igual: la app los lee."""
    salida, i = "", 0
    while i < len(formula):
        if formula.startswith("\\frac", i):
            a, j = _entre_llaves(formula, i + 5)
            b, k = _entre_llaves(formula, j)
            salida += f"({formula_plana(a)})/({formula_plana(b)})"
            i = k
        elif formula.startswith("\\left", i):
            i += 5
        elif formula.startswith("\\right", i):
            i += 6
        elif formula.startswith("\\cdot", i):
            salida += "*"
            i += 5
        else:
            salida += formula[i]
            i += 1
    return re.sub(r"\s+", " ", salida).strip()


def apta_para_la_app(formula: str) -> bool:
    """La app guarda como respuesta la fórmula evaluada: no sabe de conjuntos
    de soluciones, intervalos ni desigualdades, y deja «sqrt(9)» sin simplificar
    dentro de un producto. Esas plantillas pasan a variantes concretas."""
    return not re.search(r"\\|[<>=]|sqrt", formula)


_PRIMOS_DISJUNTOS = ([2, 3, 5], [7, 11, 13], [17, 19, 23])


def _plantilla_factorizar(item: Item) -> Plantilla | None:
    """Sólo las formas que admiten huecos sin romper la factorización:
    · factor común: coeficientes de primos distintos por hueco (contenido 1);
    · diferencia de cuadrados: los huecos toman cuadrados perfectos."""
    forma = titulo(item)
    nombres = _nombres_huecos(item)
    coeficientes = [l for l in _literales(item.katex) if _es_coeficiente(item.katex, l[0], l[1]) and l[2] >= 2]
    if forma == "Factorizar por factor común" and 2 <= len(coeficientes) <= 3:
        terminos = sp.Add.make_args(sp.expand(item.expr))
        comun = sp.gcd_list(list(terminos))
        variable = comun / comun.as_coeff_Mul()[0]
        if variable == 1:
            return None
        variables = {}
        for n, (_p, _l, v), primos in zip(nombres, coeficientes, _PRIMOS_DISJUNTOS):
            variables[n] = [q for q in primos if q != v][:3]
        texto = _con_huecos(item.katex, coeficientes, nombres[:len(coeficientes)])
        comodines = _comodines(item, nombres)
        crudo = texto
        for n, c in zip(nombres, comodines):
            crudo = crudo.replace("{" + n + "}", c)
        try:
            e = analizar_enunciado(separar_letras(crudo), _LIM)
        except Exception:
            return None
        resto = sp.expand(e / variable)
        formula = f"{sp.latex(variable)}\\left({sp.latex(resto)}\\right)"
        for n, c in zip(nombres, comodines):
            formula = re.sub(rf"(?<![A-Za-z\\]){c}(?![A-Za-z])", "{" + n + "}", formula)
    elif forma == "Factorizar una diferencia de cuadrados" and len(coeficientes) + len(
            [l for l in _literales(item.katex) if not _es_coeficiente(item.katex, l[0], l[1])]) >= 1:
        e = sp.expand(item.expr)
        a, b = sorted(sp.Add.make_args(e), key=lambda t: t.could_extract_minus_sign())
        if not b.could_extract_minus_sign():
            return None
        partes = []
        for termino in (a, -b):
            c, resto = termino.as_coeff_Mul()
            r = sp.sqrt(c)
            potencias = resto.as_powers_dict() if resto != 1 else {}
            if not r.is_Integer or any(e != 2 for e in potencias.values()):
                return None  # sólo grado 2: «x⁴ − 81» se seguiría factorizando
            raiz_resto = sp.Mul(*[b ** (e // 2) for b, e in potencias.items()])
            partes.append((int(r), raiz_resto))
        literales = [l for l in _literales(item.katex) if l[2] in (partes[0][0] ** 2, partes[1][0] ** 2) and l[2] >= 2]
        if not literales:
            return None
        variables, raices = {}, {}
        for n, (_p, _l, v), primos in zip(nombres, literales, _PRIMOS_DISJUNTOS):
            r0 = int(sp.sqrt(v))
            # Raíces de primos distintos por hueco: «16m² − 4n²» escondería un factor 4.
            variables[n] = [k * k for k in primos if k != r0][:3]
            raices[v] = n
        texto = _con_huecos(item.katex, literales, nombres[:len(literales)])
        def lado(r, resto):
            n = raices.get(r * r)
            coef = f"\\sqrt{{{{{n}}}}}" if n else (str(r) if r != 1 else "")
            cuerpo = "" if resto == 1 else sp.latex(resto)
            return (coef + (" " if coef and cuerpo else "") + cuerpo) or "1"
        p1, p2 = lado(*partes[0]), lado(*partes[1])
        formula = f"\\left({p1} - {p2}\\right)\\left({p1} + {p2}\\right)"
    else:
        return None
    formula = formula_plana(formula)
    if not apta_para_la_app(formula):
        return None
    r = verificar_ejercicio({"es_plantilla": True, "enunciado": texto, "formula_respuesta": formula,
                             "variables": variables})
    return Plantilla(texto, variables, formula) if r.ok else None


def _todas_aceptables(item: Item, texto: str, variables: dict) -> bool:
    for combinacion in itertools.product(*variables.values()):
        try:
            otro = analizar(_rellenar(texto, dict(zip(variables, combinacion))))
        except NoAlgebraico:
            return False
        if not _aceptable(item, otro):
            return False
    return True


def _rangos_posibles(item: Item, elegidos, nombres: list[str], variables: dict):
    """Los valores de los huecos; en «x + y = {a}; xy = {b}» también con la suma
    más grande, para que todas las combinaciones tengan solución real
    (a² ≥ 4b: con «x + y = 3; xy = 4» no existen x, y reales)."""
    yield variables
    if item.tipo != "condicionado":
        return
    piezas, inicio = [], 0
    for p in item.katex.split(";\\ "):
        piezas.append((inicio, inicio + len(p), p))
        inicio += len(p) + 3
    suma = [n for n, (pos, _l, _v) in zip(nombres, elegidos)
            if any(a <= pos < b and re.match(r"\s*[a-z]\s*\+\s*[a-z]\s*=", p) for a, b, p in piezas)]
    if not suma:
        return
    for extra in range(2, 17, 2):
        yield {n: [w + extra for w in vs] if n in suma else vs for n, vs in variables.items()}


def _analizar_si_se_puede(texto: str) -> Item | None:
    try:
        return analizar(texto)
    except NoAlgebraico:
        return None


def plantilla(item: Item, max_huecos: int = 3) -> Plantilla | None:
    """Hasta 3 huecos en los números del molde; ningún valor es el del libro.
    La fórmula de la respuesta la calcula SymPy y el verificador del contrato
    comprueba TODAS las combinaciones."""
    if item.tipo == "sistema":
        return None  # la app no guarda un par como respuesta de plantilla
    if item.accion == "factorizar":
        return _plantilla_factorizar(item)
    if item.tipo == "vieta" and item.expr.es_condicion:
        return None  # la respuesta (el parámetro) no se escribe como una fórmula sencilla
    if item.tipo == "condicionado" and (item.expr.parametros or len(item.katex.split(";\\ ")) != 3):
        return None  # con parámetro o con la condición del signo, sólo variantes concretas
    if item.tipo == "intervalo" and (item.expr.tipo != "numero" or item.expr.letras or item.expr.nombres):
        return None  # la app guarda la fórmula de un número: sólo máximos y mínimos
    if item.tipo == "intervalo" and item.letras & {"a", "b", "c"} and "x" not in item.letras:
        otro = _analizar_si_se_puede(_renombrar(item.katex, str(item.expr.variable), "x"))
        return plantilla(otro, max_huecos) if otro is not None and otro.valor == item.valor else None
    if item.tipo == "condicionado" and item.letras & {"a", "b", "c"} and not item.letras & {"x", "y"}:
        # «a + b = 3; ab = 2»: en la plantilla las incógnitas pasan a x, y y los
        # huecos pueden llamarse {a}, {b}, {c} (la marca de la pantalla los pide).
        texto = item.katex
        for vieja, nueva in zip(sorted(map(str, item.expr.incognitas)), ("x", "y")):
            texto = _renombrar(texto, vieja, nueva)
        try:
            otro = analizar(texto)
        except NoAlgebraico:
            otro = None
        if otro is not None and otro.tipo == "condicionado" and otro.valor == item.valor:
            return plantilla(otro, max_huecos)
    literales = _literales_utiles(item)
    if not literales:
        return None
    nombres = _nombres_huecos(item)
    preferidos = sorted(literales, key=lambda l: (l[2] < 2, l[0]))
    for k in range(min(max_huecos, len(preferidos)), 0, -1):
        for elegidos in itertools.islice(itertools.combinations(preferidos, k), 12):
            elegidos = sorted(elegidos)
            texto = _con_huecos(item.katex, elegidos, nombres[:k])
            if set(re.findall(r"(?<!\{)\{([a-z])\}", texto)) - set(nombres[:k]):
                return None  # «\frac{{n}}{b}»: la app leería la letra «{b}» como un hueco
            paso = _paso_lineal(item)
            variables = {n: _valores_de(item.katex, l, paso) for n, l in zip(nombres, elegidos)}
            formula = (IN.ajustar_formula(texto, variables, _rellenar) if item.tipo == "intervalo"
                       else _formula(item, texto, nombres[:k]))
            if formula is None:
                continue
            formula = formula_plana(formula)
            if not apta_para_la_app(formula):
                return None
            if "{" not in formula:
                continue  # la respuesta no depende de los huecos («2x² + {a}x + 4»: producto 2)
            for variables in _rangos_posibles(item, elegidos, nombres[:k], variables):
                if _todas_aceptables(item, texto, variables):
                    break
            else:
                continue
            r = verificar_ejercicio({"es_plantilla": True, "enunciado": texto, "formula_respuesta": formula,
                                     "variables": variables})
            if r.ok:
                return Plantilla(texto, variables, formula)
    return None


def latex_ordenado(e: sp.Expr) -> str:
    """Como `sp.latex`, pero empieza por un término positivo si lo hay:
    «128m² − 32a²» y no «− 32a² + 128m²»."""
    terminos = e.as_ordered_terms() if e.is_Add else [e]
    if len(terminos) > 1 and terminos[0].could_extract_minus_sign():
        k = next((i for i, t in enumerate(terminos) if not t.could_extract_minus_sign()), None)
        if k is not None:
            terminos = [terminos[k]] + terminos[:k] + terminos[k + 1:]
    texto = ""
    for i, t in enumerate(terminos):
        negativo = t.could_extract_minus_sign()
        cuerpo = sp.latex(-t if negativo else t)
        texto += ("- " if negativo else "") + cuerpo if i == 0 else (" - " if negativo else " + ") + cuerpo
    return texto


def latex_factorizado(e: sp.Expr) -> str:
    """«x(2m + 3n − 4p)», «(3x + 2)(2y − 5)»: signo fuera sólo si hace falta y
    cada factor empezando por su término positivo de mayor grado."""
    coef, factores = sp.factor_list(sp.expand(e))
    factores = list(factores)
    if coef < 0:
        # Se cambia el signo de un factor de varios términos con multiplicidad impar.
        k = next((i for i, (f, m) in enumerate(factores) if m % 2 == 1 and f.is_Add), None)
        if k is not None:
            factores[k] = (sp.expand(-factores[k][0]), factores[k][1])
            coef = -coef
    monomios = [(f, m) for f, m in factores if not f.is_Add]
    binomios = [(f, m) for f, m in factores if f.is_Add]
    texto = "" if coef == 1 else "-" if coef == -1 else sp.latex(coef) + " "
    texto += " ".join(sp.latex(f ** m) for f, m in monomios)
    for f, m in binomios:
        texto += f"\\left({latex_ordenado(f)}\\right)" + (f"^{{{m}}}" if m > 1 else "")
    return texto.strip()


def _fracciones_reducidas(t: str) -> bool:
    from math import gcd
    return all(gcd(int(a), int(b)) == 1 and int(b) != 1
               for a, b in re.findall(r"\\frac\{(\d+)\}\{(\d+)\}", t))


def _variantes_factorizadas(item: Item):
    """Para factorizar: se cambian los números DENTRO de los factores (el mismo
    cambio en todos), así una diferencia de cuadrados sigue siéndolo:
    (2m − 3n)(2m + 3n) → (3m − 4n)(3m + 4n) = 9m² − 16n²."""
    coef, factores = sp.factor_list(item.expr)
    polis = [(sp.Poly(f, *sorted(f.free_symbols, key=str)), m) for f, m in factores]
    enteros = sorted({abs(int(c)) for p, _m in polis for c in p.coeffs() if abs(c) >= 2})
    if not enteros:
        # Sólo letras («xy(x + y)»): el último término de cada factor lleva
        # un coeficiente, así se conserva la forma: «xy(x + 2y)».
        for d in (1, 2, 3):
            producto = coef
            for p, m in polis:
                f = p.as_expr()
                if f.is_Add:
                    terminos = f.as_ordered_terms()
                    f = sp.Add(*terminos[:-1]) + (1 + d) * terminos[-1]
                producto *= f ** m
            yield separar_letras(latex_ordenado(sp.expand(producto)))
        return
    for d in (1, 2, 3, -1, 4, 5, -2, 6, 7):
        if any(v + d < 2 for v in enteros):
            continue
        mapa = {v: v + d for v in enteros}
        producto = coef
        for p, m in polis:
            nuevo = sum((sp.sign(c) * mapa.get(abs(int(c)), abs(int(c)))) * sp.Mul(*[g ** e for g, e in zip(p.gens, mon)])
                        for mon, c in zip(p.monoms(), p.coeffs()))
            producto *= nuevo ** m
        yield separar_letras(latex_ordenado(sp.expand(producto)))


def variante(item: Item, desplazamiento: int = 1, instruccion: str | None = None) -> Item | None:
    """Otro ejercicio de la misma forma con otros números (nunca los del libro)."""
    if item.tipo == "sistema":
        vistos = {_compacto(item.katex)}
        encontrados = 0
        for d in range(1, 12):
            texto = SI.nuevo_par(item.katex, d)
            if texto is None or _compacto(texto) in vistos:
                continue
            vistos.add(_compacto(texto))
            try:
                otro = analizar(texto)
            except NoAlgebraico:
                continue
            encontrados += 1
            if encontrados >= desplazamiento:
                otro.metodo = item.metodo
                return otro
        return None
    if item.accion == "factorizar":
        encontrados = 0
        for texto in _variantes_factorizadas(item):
            try:
                otro = analizar(texto, "Factoriza")
            except NoAlgebraico:
                continue
            if otro.accion != "factorizar" or not _aceptable(item, otro) or _compacto(otro.katex) == _compacto(item.katex):
                continue
            encontrados += 1
            if encontrados >= desplazamiento:
                return otro
        return None
    literales = _literales_utiles(item)
    if item.tipo == "condicionado" and item.expr.parametros:
        return _instancia_condicionada(item, desplazamiento)
    if not literales:
        return _instancia_numerica(item, desplazamiento, instruccion)
    nombres = [f"h{k}" for k in range(len(literales))]
    texto = _con_huecos(item.katex, literales, nombres)
    listas = [_valores_de(item.katex, l) for l in literales]
    encontrados = 0
    for combinacion in itertools.islice(itertools.product(*listas), 400):
        candidato = _rellenar(texto, dict(zip(nombres, combinacion)))
        try:
            otro = analizar(candidato, instruccion if item.accion == "factorizar" else None)
        except NoAlgebraico:
            continue
        if item.accion == "factorizar" and otro.accion != "factorizar":
            continue
        if not _aceptable(item, otro) or _compacto(otro.katex) == _compacto(item.katex):
            continue
        encontrados += 1
        if encontrados >= desplazamiento:
            return otro
    return None


def _instancia_condicionada(item: Item, desplazamiento: int) -> Item | None:
    """Condiciones con un parámetro («a − b = n; ab = n²»): se practica con un
    caso numérico (n = 2, 3, 4…), que el verificador resuelve de nuevo."""
    letra = str(next(iter(item.expr.parametros)))
    encontrados = 0
    for n in (2, 3, 4, 5, 6):
        libre = rf"(?<![A-Za-z\\]){letra}(?![A-Za-z])"
        # «12n» → 24 (el producto, no «1·22»); «3n²» → «3 \cdot 2^{2}»; «n» → 2.
        texto = re.sub(rf"(?<![\d.])(\d+)\s*{libre}(?!\s*\^)", lambda m: str(int(m.group(1)) * n), item.katex)
        texto = re.sub(rf"(?<![\d.])(\d+)\s*{libre}", rf"\1 \\cdot {n}", texto)
        texto = re.sub(libre, str(n), texto)
        try:
            otro = analizar(texto)
        except NoAlgebraico:
            continue
        if otro.tipo != "condicionado" or not otro.valor.is_rational or not all(
                v.is_real for sol in otro.expr.soluciones for v in sol.values()):
            continue  # con soluciones complejas («x + y = 3, xy = 4») no es buena práctica
        encontrados += 1
        if encontrados >= desplazamiento:
            return otro
    return None


def _instancia_numerica(item: Item, desplazamiento: int, instruccion: str | None) -> Item | None:
    """Regla sólo con letras («(a+b)²»): se practica con un caso numérico,
    la primera letra pasa a ser x y las demás números: «(x + 3)²»."""
    letras = sorted(item.letras - {"x"})
    if not letras or item.tipo != "expresion":
        return None
    numeros = [(3, 2), (5, 4), (2, 7), (4, 3)][(desplazamiento - 1) % 4]
    texto = item.katex
    if "x" not in item.letras:
        texto = _renombrar(texto, letras[0], "x")
        letras = letras[1:]
    for letra, n in zip(letras, itertools.cycle(numeros)):
        texto = _renombrar(texto, letra, str(n))
    texto = re.sub(r"(\d)\s+(\d)", r"\1 \\cdot \2", texto)
    texto = re.sub(r"(\d)\s*\(", r"\1(", texto)
    try:
        otro = analizar(texto, instruccion)
    except NoAlgebraico:
        return None
    return otro if otro.letras == {"x"} else None


# ── Cadenas (ejemplos resueltos: el procedimiento sí se copia) ───────────────

@dataclass
class Cadena:
    item: Item
    pasos: list[tuple[str, str | None]]   # (formula_katex del paso, explicación del libro)
    motivos: list[str]

    def __len__(self) -> int:
        return len(self.pasos) + 1

    @property
    def enunciado(self) -> str:
        return self.item.katex


def _expresion(t: str) -> sp.Expr | None:
    try:
        s = analizar_enunciado(preparar(t), _LIM)
    except Exception:
        return None
    return None if isinstance(s, Relacion) else s


def _relacion(t: str, letra: str | None) -> Relacion | None:
    try:
        texto = preparar(t)
        if letra and letra != "x":
            texto = _renombrar(texto, letra, "x")
        s = analizar_enunciado(texto, _LIM)
    except Exception:
        return None
    return s if isinstance(s, Relacion) else None


def _katex_relacion(t: str, letra: str | None) -> str:
    texto = preparar(t)
    return _renombrar(texto, letra, "x") if letra and letra != "x" else texto


def cadena(piezas: list[tuple[str, str | None]], instruccion: str | None = None) -> Cadena | None:
    """Enunciado + pasos del libro, comprobados con SymPy; se recorta donde no
    cuadra y el resultado final lo escribe el sistema."""
    if not piezas:
        return None
    try:
        item = analizar(piezas[0][0], instruccion)
    except NoAlgebraico:
        return None
    if item.tipo == "vieta":
        return _cadena_vieta(item, piezas[1:])
    if item.tipo == "condicionado":
        return _cadena_condicionada(item, piezas[1:])
    if item.tipo == "intervalo":
        return _cadena_intervalo(item, piezas[1:])
    if item.tipo == "sistema":
        # Los pasos del libro sueltan el sistema («19x = 38», «x = 2») y no se
        # pueden comprobar uno a uno: el sistema escribe la reducción completa.
        item.metodo, pasos_sistema = SI.escribir(item.katex, SI.metodo_de(instruccion))
        if not pasos_sistema:
            return None
        nombre = {"reduccion": "reducción", "sustitucion": "sustitución", "igualacion": "igualación"}[item.metodo]
        return Cadena(item, pasos_sistema, [f"Pasos escritos por el sistema con el método de {nombre} (los del libro "
                                            "no conservan las dos ecuaciones y no se pueden comprobar): revisa los pasos."])
    letra = None
    if item.tipo != "expresion":
        crudo = preparar(piezas[0][0])
        letras = _letras(crudo)
        letra = next(iter(letras)) if len(letras) == 1 else "x"
    pasos: list[tuple[str, str | None]] = []
    motivos: list[str] = []
    anterior = item.katex
    for k, (texto, explicacion) in enumerate(piezas[1:], start=2):
        texto = re.sub(r"^\s*=\s*", "", texto or "").strip()
        if not texto:
            continue
        if item.tipo == "expresion":
            e = _expresion(texto)
            if e is None:
                if k == len(piezas):
                    break  # la última línea suele ser «C.S.» o texto: la escribe el sistema
                motivos.append(f"El paso {k} del libro no se pudo leer; el ejemplo se recortó ahí.")
                break
            if sp.expand(e - item.expr) != 0:
                motivos.append(f"El paso {k} del libro no cuadraba (posible signo mal leído); "
                               "el ejemplo se recortó ahí y el resultado lo calculó el sistema.")
                break
            actual = preparar(texto)
            if _compacto(actual) == _compacto(anterior):
                continue
            pasos.append((f"{anterior} = {actual}", explicacion))
            anterior = actual
        else:
            rel = _relacion(texto, letra)
            if rel is None:
                if k == len(piezas):
                    break
                motivos.append(f"El paso {k} del libro no se pudo leer; el ejemplo se recortó ahí.")
                break
            try:
                igual = resolver_relacion(rel, X) == item.valor
            except Exception:
                igual = False
            if not igual:
                motivos.append(f"El paso {k} del libro no cuadraba (posible signo mal leído); "
                               "el ejemplo se recortó ahí y el resultado lo calculó el sistema.")
                break
            actual = _katex_relacion(texto, letra)
            if _compacto(actual) == _compacto(anterior):
                continue
            pasos.append((actual, explicacion))
            anterior = actual
    final = _paso_final(item, anterior)
    if final is not None:
        pasos.append((final, "Se obtiene el resultado."))
    if not pasos:
        return None
    formula = " \\implies ".join([item.katex] + [p for p, _ in pasos]) if item.tipo != "expresion" else None
    if formula is not None and not verificar_cadena(formula).ok:
        return None
    if item.tipo == "expresion":
        for p, _ in pasos:
            if not verificar_cadena(p).ok:
                return None
    return Cadena(item, pasos, motivos)


def _limpiar_paso_vieta(t: str) -> str:
    t = VI.normalizar(t)
    t = t.replace("\\left", "").replace("\\right", "").replace("[", "(").replace("]", ")")
    t = re.sub(r"\\[,;:! ]", " ", t)
    return re.sub(r"\s+", " ", separar_letras(t)).strip()


def _cadena_vieta(item: Item, piezas_libro: list[tuple[str, str | None]]) -> Cadena | None:
    """Los pasos del libro si TODOS se comprueban y llegan a la respuesta; si no,
    los escribe el sistema (suma = −b/a, producto = c/a)."""
    v = item.expr
    pasos = [(_limpiar_paso_vieta(t), e) for t, e in piezas_libro if (t or "").strip()]
    if pasos:
        try:
            for formula, _ in pasos:
                VV.comprobar_paso(v, formula, _LIM)
            bien = VV.concluye(v, pasos[-1][0], _LIM) and verificar_cadena(
                " \\implies ".join([item.katex] + [f for f, _ in pasos])).ok
        except ErrorVerificacion:
            bien = False
        if bien:
            return Cadena(item, [(f, VI.explicacion(e)) for f, e in pasos], [])
    generados = VI.escribir(v)
    if not generados:
        return None
    motivo = ("Pasos escritos por el sistema con las fórmulas de la suma y el producto de raíces"
              + (" (los del libro no se pudieron comprobar uno a uno)" if pasos else "") + ": revisa los pasos.")
    return Cadena(item, generados, [motivo])


def _cadena_condicionada(item: Item, piezas_libro: list[tuple[str, str | None]]) -> Cadena | None:
    """Pasos del libro si TODOS se cumplen con las condiciones y llegan al valor;
    si no, los escribe el sistema con el producto notable que corresponde."""
    c = item.expr
    pasos = [(CO.limpiar(t, separar_letras), e) for t, e in piezas_libro if (t or "").strip()]
    if pasos:
        try:
            for formula, _ in pasos:
                VC.comprobar_paso(c, formula, _LIM)
            bien = VC.concluye(c, pasos[-1][0], _LIM) and verificar_cadena(
                " \\implies ".join([item.katex] + [f for f, _ in pasos])).ok
        except ErrorVerificacion:
            bien = False
        if bien:
            return Cadena(item, [(f, VI.explicacion(e)) for f, e in pasos], [])
    generados = CO.escribir(c, item.katex)
    if not generados:
        return None
    motivo = ("Pasos escritos por el sistema con el producto notable que relaciona los datos"
              + (" (los del libro no se pudieron comprobar uno a uno)" if pasos else "") + ": revisa los pasos.")
    return Cadena(item, generados, [motivo])


def _cadena_intervalo(item: Item, piezas_libro: list[tuple[str, str | None]]) -> Cadena | None:
    """Pasos del libro si TODOS se cumplen y llegan al resultado; si no, los escribe el sistema."""
    c = item.expr
    pasos = []
    for t, e in piezas_libro:
        if (t or "").strip():
            try:
                pasos.append((IN.canonico(t), e))
            except Exception:
                pasos.append((t, e))
    if pasos:
        try:
            for formula, _ in pasos:
                if not validar_latex(formula).ok:
                    raise ErrorVerificacion("paso con notación no admitida")
                VN.comprobar_paso(c, formula, _LIM)
            bien = VN.concluye(c, pasos[-1][0], _LIM) and verificar_cadena(
                " \\implies ".join([item.katex] + [f for f, _ in pasos])).ok
        except ErrorVerificacion:
            bien = False
        except Exception:
            bien = False
        if bien:
            return Cadena(item, [(f, VI.explicacion(e)) for f, e in pasos], [])
    generados = IN.escribir(c, item.katex)
    if not generados:
        return None
    motivo = ("Pasos escritos por el sistema en la recta numérica"
              + (" (los del libro no se pudieron comprobar uno a uno)" if pasos else "") + ": revisa los pasos.")
    return Cadena(item, generados, [motivo])


def _paso_final(item: Item, anterior: str) -> str | None:
    if item.tipo == "expresion":
        if _compacto(anterior) == _compacto(item.respuesta):
            return None
        return f"{anterior} = {item.respuesta}"
    if isinstance(item.valor, sp.FiniteSet):
        if len(item.valor) == 1:
            objetivo = f"x = {item.respuesta}"
            return None if _compacto(anterior) == _compacto(objetivo) else objetivo
        # Dos soluciones: el último paso es el producto igualado a cero o,
        # si las raíces no son racionales, el cuadrado completo «(x − 4)² = 15».
        diferencia = sp.expand(item.expr.izquierda - item.expr.derecha)
        factorizada = sp.factor(diferencia)
        if factorizada.is_Mul and any(f.has(X) for f in sp.Mul.make_args(factorizada)) and len(
                [f for f in sp.Mul.make_args(factorizada) if f.has(X)]) >= 2:
            final = f"{latex_factorizado(diferencia)} = 0"
        else:
            a, b, c = (diferencia.coeff(X, 2), diferencia.coeff(X, 1), diferencia.coeff(X, 0))
            if a == 0:
                return None
            h, k = b / (2 * a), (b ** 2 - 4 * a * c) / (4 * a ** 2)
            final = f"\\left({sp.latex(X + h)}\\right)^{{2}} = {sp.latex(k)}"
        return None if _compacto(anterior) == _compacto(final) else final
    objetivo = item.respuesta
    return None if _compacto(anterior) == _compacto(objetivo) else objetivo


def es_identidad(katex: str) -> bool:
    """«(a+b)^2 = a^2 + 2ab + b^2»: una regla general que se cumple siempre."""
    try:
        t = preparar(katex)
    except NoAlgebraico:
        return False
    if t.count("=") != 1 or not _letras(t):
        return False
    izq, der = t.split("=")
    a, b = _expresion(izq), _expresion(der)
    if a is None or b is None or sp.expand(a - b) != 0:
        return False
    return verificar_cadena(t).ok


# ── Métodos: igualdades de la regla y de sus ejemplos ───────────────────────

_RE_SEPARA_EJEMPLOS = re.compile(r";|\\quad|\\qquad")
_RE_IMPLICA = re.compile(r"\\implies|\\Rightarrow|\\Longrightarrow|⇒")


def dividir_igualdades(t: str) -> list[str]:
    """Partes separadas por «=» fuera de llaves y paréntesis."""
    partes, nivel, actual = [], 0, ""
    for c in t:
        if c in "{([":
            nivel += 1
        elif c in "})]":
            nivel -= 1
        if c == "=" and nivel == 0:
            partes.append(actual)
            actual = ""
        else:
            actual += c
    partes.append(actual)
    return [p.strip() for p in partes if p.strip()]


def piezas(katex: str) -> list[str]:
    """Enunciado de un ejemplo como lista de pasos: «a = b = c» (expresiones
    equivalentes) se parte; una ecuación queda entera; «⇒» separa pasos."""
    salida: list[str] = []
    for trozo in _RE_IMPLICA.split(katex or ""):
        trozo = trozo.strip()
        if not trozo:
            continue
        partes = dividir_igualdades(_RE_NOMBRE.sub("", trozo, count=1))
        exprs = [_expresion(p) for p in partes]
        if len(partes) >= 2 and all(e is not None for e in exprs) and all(sp.expand(e - exprs[0]) == 0 for e in exprs[1:]):
            salida.extend(partes)
        else:
            salida.append(trozo)
    return salida


def igualdad(katex: str) -> tuple[str, str, None] | None:
    """(fórmula verificada, frase para la voz, None) de un ejemplo algebraico."""
    condicionado = CO.armar(katex or "", separar_letras)
    if condicionado is not None:
        try:
            item = analizar(condicionado)
        except NoAlgebraico:
            return None
        c = item.expr
        formula = f"{item.katex} \\implies {c.nombre or c.pedido_texto} = {item.respuesta}"
        if not verificar_cadena(formula).ok:
            return None
        return formula, f"{CO.locucion(c, item.katex, voz_katex).rstrip('.').replace('calcula', 'entonces')}, " \
                        f"vale {voz_katex(item.respuesta)}", None
    if SI.es_sistema(SI.normalizar((katex or "").strip())):
        try:
            return implicacion_sistema(analizar(katex))
        except NoAlgebraico:
            return None
    partes = piezas(katex)
    if not partes:
        return None
    exprs = [_expresion(p) for p in partes]
    if len(partes) >= 2 and all(e is not None for e in exprs):
        if not any(e.free_symbols for e in exprs):
            return None  # aritmética: la lee el ensamblador numérico
        primero, ultimo = preparar(partes[0]), preparar(partes[-1])
        if _compacto(primero) == _compacto(ultimo):
            return None  # «(a+b)(a-b) = (a+b)(a-b)»: no enseña nada
        formula = f"{primero} = {ultimo}"
        if not verificar_cadena(formula).ok:
            return None
        return formula, f"{voz_katex(primero)} es igual a {voz_katex(ultimo)}", None
    try:
        item = analizar(partes[0])
    except NoAlgebraico:
        return None
    if re.fullmatch(r"x\s*(=|<|>|\\le|\\ge)\s*-?[\d\\{}a-z ]+", item.katex.strip()):
        return None  # «x = −2»: ya es la respuesta, no enseña el método
    if item.tipo == "ecuacion" and len(item.valor) == 2:
        final = _paso_final(item, item.katex)
        if final is None:
            return None
        formula = f"{item.katex} \\implies {final}"
        if not verificar_cadena(formula).ok:
            return None
        return formula, f"si {voz_katex(item.katex)}, entonces {voz(item.valor)}", None
    if item.tipo == "inecuacion":
        formula = f"{item.katex} \\implies {item.respuesta}"
        if not verificar_cadena(formula).ok:
            return None
        return formula, f"si {voz_katex(item.katex)}, entonces {voz(item.valor)}", None
    if item.tipo != "ecuacion" or len(item.valor) != 1:
        return None
    formula = f"{item.katex} \\implies x = {item.respuesta}"
    if not verificar_cadena(formula).ok:
        return None
    condicion = ""
    if item.literal:
        coeficiente = sp.Poly(sp.expand(item.expr.izquierda - item.expr.derecha), X).all_coeffs()[0]
        if coeficiente.free_symbols:  # «(m − 2)x = m² − 4»: vale si m − 2 no es cero
            condicion = f", siempre que {voz(coeficiente)} no sea cero"
    return formula, f"si {voz_katex(item.katex)}, entonces equis vale {voz(next(iter(item.valor)))}{condicion}", None


def implicacion_sistema(item: Item) -> tuple[str, str, None] | None:
    """«sistema ⇒ {x = 4, y = 2}», comprobado por el verificador."""
    x0, y0 = item.valor
    formula = f"{item.katex} \\implies {SI.a_katex([f'x = {sp.latex(x0)}', f'y = {sp.latex(y0)}'])}"
    if not verificar_cadena(formula).ok:
        return None
    return formula, f"si tenemos {voz_katex(item.katex)}, la solución es {voz(item.valor)}", None


def igualdades_de_regla(katex: str) -> list[tuple[str, str, None]]:
    salida = []
    for trozo in _RE_SEPARA_EJEMPLOS.split(katex or ""):
        try:
            r = igualdad(trozo)
        except NoAlgebraico:
            r = None
        if r is not None:
            salida.append(r)
    return salida


# ── Términos semejantes: los exponentes de la misma letra son iguales ───────

_RE_ETIQUETA = re.compile(r"[A-Z](?:_\{?\w{1,3}\}?)?\s*=")
_RE_POTENCIA_LETRA = re.compile(r"([a-z])\^\{([^{}]+)\}|([a-z])\^(\d)")


def _exponentes(termino: str) -> dict[str, str]:
    salida: dict[str, str] = {}
    for m in _RE_POTENCIA_LETRA.finditer(termino):
        letra, exp = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        salida[letra] = exp.strip()
    return salida


def exponentes_iguales(katex: str) -> list[str]:
    """«T₁ = 4x^{2m-1}; T₂ = ⅓x^{m+6}» o «6x^{n+1} + 3x^{4} ≡ 9x^{4}» →
    [«2m - 1 = m + 6»]: ecuaciones de UN parámetro en los exponentes."""
    t = _RE_ETIQUETA.sub(" ", katex or "")
    trozos = [p for p in re.split(r";|\\equiv|,|\\quad|\by\b", t) if p.strip()]
    terminos: list[dict[str, str]] = []
    for trozo in trozos:
        nivel, actual = 0, ""
        for c in trozo + "+":
            if c in "{(":
                nivel += 1
            elif c in "})":
                nivel -= 1
            if c in "+-" and nivel == 0 and actual.strip():
                terminos.append(_exponentes(actual))
                actual = ""
            actual += c
    ecuaciones: list[str] = []
    for a, b in itertools.combinations(terminos, 2):
        for letra in sorted(set(a) & set(b)):
            ea, eb = a[letra], b[letra]
            parametros = (_letras(ea) | _letras(eb))
            if ea == eb or len(parametros) != 1 or letra in parametros:
                continue
            ecuacion = f"{ea} = {eb}"
            if ecuacion not in ecuaciones:
                ecuaciones.append(ecuacion)
    return ecuaciones


CONTEXTO_SEMEJANTES = "Si los términos son semejantes, los exponentes de cada letra son iguales."

# Igualdades de exponentes escritas por el sistema (números propios, no del
# libro): «5x^{n+3} y 2x^{7} son semejantes» → n + 3 = 7. Tres por nivel.
_EXPONENTES_PROPIOS = {
    "Básico": ["x + 3 = 7", "x + 5 = 11", "x - 2 = 6"],
    "Intermedio": ["2x - 1 = 9", "3x + 2 = 14", "2x + 5 = 13"],
    # «2x + 3 = x + 4 + 6» (x^{n+4}·x^{6}): da la plantilla con {a}, {b} y {c}.
    "Avanzado": ["3x - 2 = x + 8", "4x - 5 = 2x + 7", "2x + 3 = x + 4 + 6"],
}


def ejercicios_de_definicion() -> list[tuple[str, "Item"]]:
    """Capítulo de teoría con pocos ejercicios (decisión del cliente): el
    sistema genera los suyos desde la definición de términos semejantes
    (mismos exponentes). Cada uno verificado; (nivel, ítem)."""
    salida = []
    for nivel, ecuaciones in _EXPONENTES_PROPIOS.items():
        for ecuacion in ecuaciones:
            item = analizar(ecuacion)
            item.contexto = CONTEXTO_SEMEJANTES
            salida.append((nivel, item))
    return salida


# ── Capítulos de teoría: lo que se deriva de las definiciones ───────────────

def descomponer_termino(katex: str) -> tuple[str, str, None] | None:
    """«5x^{7}y^{4}» → («5x^{7}y^{4} = 5 \\cdot x^{7}y^{4}», voz, None): el
    coeficiente por la parte variable (definición de término algebraico)."""
    try:
        t = preparar(katex)
    except NoAlgebraico:
        return None
    m = re.fullmatch(r"(-?\d+)\s*((?:[a-z](?:\^\{?\d+\}?)?\s*)+)", t)
    if not m:
        return None
    coef, literal = m.group(1), m.group(2).strip()
    formula = f"{t} = {coef} \\cdot {literal}"
    if not verificar_cadena(formula).ok:
        return None
    voz_frase = (f"en {voz_katex(t)}, el coeficiente es {voz_katex(coef)} y la parte variable es {voz_katex(literal)}")
    return formula, voz_frase, None


def otro_termino(katex: str, desplazamiento: int = 1) -> str | None:
    """El mismo término con otros números (coeficiente y exponentes)."""
    try:
        t = preparar(katex)
    except NoAlgebraico:
        return None
    nuevo = re.sub(r"\d+", lambda m: str(int(m.group()) + desplazamiento), t)
    return nuevo if nuevo != t else None


def pasos_generados(item: Item) -> list[tuple[str, str]]:
    """Pasos que escribe el sistema (capítulos sin ejemplos resueltos):
    ecuación o inecuación de primer grado, o reducir una expresión."""
    if item.tipo == "sistema":
        return SI.pasos(item.katex, item.metodo)
    if item.tipo == "vieta":
        return VI.escribir(item.expr)
    if item.tipo == "condicionado":
        return CO.escribir(item.expr, item.katex)
    if item.tipo == "intervalo":
        return IN.escribir(item.expr, item.katex)
    if item.tipo == "expresion":
        return [(f"{item.katex} = {item.respuesta}", "Quitamos paréntesis y juntamos los términos semejantes.")]
    rel = item.expr
    diferencia = sp.expand(rel.izquierda - rel.derecha)
    if sp.degree(diferencia, X) != 1:
        return []
    a = diferencia.coeff(X, 1)
    c = -(diferencia - a * X)
    op = {"=": "=", "<": "<", ">": ">", "<=": "\\le", ">=": "\\ge"}[rel.op]
    pasos = [(f"{sp.latex(a * X)} {op} {sp.latex(c)}",
              "Pasamos los términos con equis a un lado y los números al otro.")]
    if a != 1:
        if item.tipo == "ecuacion":
            pasos.append((f"x = {item.respuesta}", "Dividimos entre el número que acompaña a equis."))
        else:
            pasos.append((item.respuesta, "Dividimos entre el número que acompaña a equis"
                          + (" y, como es negativo, cambia el sentido de la desigualdad." if a < 0 else ".")))
    salida = []
    anterior = item.katex
    for formula, explicacion in pasos:
        if _compacto(formula) != _compacto(anterior):
            salida.append((formula, explicacion))
            anterior = formula
    cadena_completa = " \\implies ".join([item.katex] + [f for f, _ in salida])
    return salida if item.tipo == "expresion" or verificar_cadena(cadena_completa).ok else []
