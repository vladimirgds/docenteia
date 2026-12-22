"""Sistemas de ecuaciones lineales 2×2 en «Subir libro» (T29).

El sistema del libro sólo sirve de molde (anti-plagio, T26): la variante
conserva los primeros miembros y cambia la solución por otro par entero; los
números de la derecha se recalculan. Los pasos los escribe el sistema con el
método que nombra el libro (reducción, sustitución o igualación), y CADA paso
es un sistema completo, para que el verificador compruebe «sistema anterior ⇒
sistema siguiente»:

    {3x + 2y = 16, 5x − 3y = −5} ⇒ {9x + 6y = 48, 10x − 6y = −10}
      ⇒ {19x = 38, 3x + 2y = 16} ⇒ {x = 2, 3x + 2y = 16}
      ⇒ {x = 2, 3(2) + 2y = 16} ⇒ {x = 2, y = 5}

Las plantillas no se generan: la app no puede guardar un par como respuesta
de una plantilla.
"""
from __future__ import annotations

import math
import re

import sympy as sp

from verificador.base import ErrorVerificacion
from verificador.sistemas import analizar_sistema, es_sistema, filas, formatear_par
from verificador.verificar import verificar_cadena

X, Y = sp.Symbol("x"), sp.Symbol("y")
_LIM = None

__all__ = ["es_sistema", "a_katex", "coeficientes", "nuevo_par", "pasos", "escribir", "metodo_de", "titulo", "pistas",
           "normalizar", "en_forma_ordenada", "METODOS"]

PISTAS = [
    "Elige la incógnita que vas a eliminar y multiplica las ecuaciones para que sus coeficientes sean opuestos.",
    "Suma las ecuaciones: te queda una ecuación con una sola incógnita; despéjala.",
    "Reemplaza ese valor en una de las ecuaciones, halla la otra incógnita y escribe el par (x; y).",
]


def a_katex(lineas: list[str]) -> str:
    return "\\begin{cases} " + " \\\\ ".join(lineas) + " \\end{cases}"


def coeficientes(katex: str) -> list[tuple[sp.Expr, sp.Expr, sp.Expr]]:
    """(a, b, c) de cada fila escrita como a·x + b·y = c."""
    salida = []
    for rel in analizar_sistema(katex).ecuaciones:
        d = sp.expand(rel.izquierda - rel.derecha)
        a, b = d.coeff(X), d.coeff(Y)
        salida.append((a, b, -(d - a * X - b * Y)))
    return salida


def _termino(coef: sp.Expr, letra: str, primero: bool) -> str:
    if coef == 0:
        return ""
    signo = "-" if coef < 0 else "+"
    valor = abs(coef)
    cuerpo = letra if valor == 1 else f"{sp.latex(valor)}{letra}"
    if primero:
        return f"-{cuerpo}" if signo == "-" else cuerpo
    return f" {signo} {cuerpo}"


def _lineal(a: sp.Expr, b: sp.Expr, c: sp.Expr) -> str:
    izquierda = _termino(a, "x", True)
    izquierda += _termino(b, "y", not izquierda)
    return f"{izquierda} = {sp.latex(c)}"


def _par_entero(v: sp.Expr) -> int:
    return int(round(float(v)))


def nuevo_par(katex: str, desplazamiento: int) -> str | None:
    """El mismo sistema (primeros miembros iguales) con otra solución entera."""
    try:
        sistema = analizar_sistema(katex)
    except ErrorVerificacion:
        return None
    x0, y0 = (_par_entero(v) for v in sistema.solucion)
    candidatos = [(x0 + desplazamiento, y0 + 1), (x0 + 1, y0 + desplazamiento), (x0 - 1, y0 + desplazamiento),
                  (x0 + desplazamiento, y0 - 1), (x0 + desplazamiento + 1, y0 + desplazamiento)]
    for px, py in candidatos:
        if (px, py) == tuple(sistema.solucion) or not (-9 <= px <= 15 and -9 <= py <= 15) or (px, py) == (0, 0):
            continue
        lineas = []
        for fila, rel in zip(filas(katex), sistema.ecuaciones):
            k = (rel.izquierda - rel.derecha).subs({X: px, Y: py})
            if not k.is_integer:
                break
            k = int(k)
            if "=" not in fila:
                break
            izquierda, derecha = fila.split("=", 1)
            final = re.search(r"([+-])\s*(\d+)\s*$", derecha)
            if re.fullmatch(r"\s*-?\d+\s*", derecha):
                derecha = f" {int(derecha) + k}"
            elif final and not re.search(r"[\^({]\s*$", derecha[:final.start()]):
                # «3y − 7» con k = −2 → «3y − 9» (no «3y − 7 − 2»)
                total = (int(final.group(2)) if final.group(1) == "+" else -int(final.group(2))) + k
                cabeza = derecha[:final.start()].rstrip()
                derecha = cabeza if total == 0 else f"{cabeza} {'+' if total > 0 else '-'} {abs(total)}"
            elif k:
                derecha = f"{derecha.rstrip()} {'+' if k > 0 else '-'} {abs(k)}"
            lineas.append(f"{izquierda.strip()} = {derecha.strip()}")
        else:
            texto = a_katex(lineas)
            try:
                if tuple(analizar_sistema(texto).solucion) == (px, py):
                    return texto
            except ErrorVerificacion:
                continue
    return None


METODOS = ("reduccion", "sustitucion", "igualacion")
_TITULOS = {"reduccion": "Resolver un sistema por reducción", "sustitucion": "Resolver un sistema por sustitución",
            "igualacion": "Resolver un sistema por igualación"}
_PISTAS = {
    "reduccion": PISTAS,
    "sustitucion": ["Despeja una incógnita en la ecuación donde sea más fácil (la que tiene coeficiente uno).",
                    "Sustituye esa expresión en la otra ecuación: te queda una ecuación con una sola incógnita.",
                    "Resuélvela, reemplaza el valor en la expresión despejada y escribe el par (x; y)."],
    "igualacion": ["Despeja la misma incógnita en las dos ecuaciones.",
                   "Iguala las dos expresiones: te queda una ecuación con una sola incógnita; resuélvela.",
                   "Reemplaza el valor en una de las expresiones despejadas y escribe el par (x; y)."],
}


def metodo_de(texto: str | None) -> str:
    """El método que nombra el libro («Resuelve por sustitución»); por defecto, reducción."""
    t = (texto or "").lower()
    if re.search(r"sustituci[oó]n", t):
        return "sustitucion"
    if re.search(r"igualaci[oó]n", t):
        return "igualacion"
    return "reduccion"


def titulo(metodo: str = "reduccion") -> str:
    return _TITULOS.get(metodo, _TITULOS["reduccion"])


def pistas(metodo: str = "reduccion") -> list[str]:
    return list(_PISTAS.get(metodo, PISTAS))


def _ordenar(katex: str, salida: list[tuple[str, str]]) -> tuple:
    (a1, b1, c1), (a2, b2, c2) = coeficientes(katex)[:2]
    estandar = [_lineal(a1, b1, c1), _lineal(a2, b2, c2)]
    if [re.sub(r"\s", "", f) for f in filas(katex)] != [re.sub(r"\s", "", f) for f in estandar]:
        salida.append((a_katex(estandar), "Ordenamos cada ecuación: las incógnitas a la izquierda y el número a la "
                                          "derecha."))
    return (a1, b1, c1), (a2, b2, c2)


def _verificados(katex: str, salida: list[tuple[str, str]]) -> list[tuple[str, str]]:
    cadena = " \\implies ".join([katex] + [p for p, _ in salida])
    return salida if salida and verificar_cadena(cadena).ok else []


def escribir(katex: str, metodo: str = "reduccion") -> tuple[str, list[tuple[str, str]]]:
    """(método usado, pasos); cada paso es un sistema completo y la cadena entera
    pasa el verificador. Si el método pedido no cuadra, se usa reducción."""
    try:
        analizar_sistema(katex)
    except ErrorVerificacion:
        return metodo, []
    escritores = {"reduccion": _reduccion, "sustitucion": _sustitucion, "igualacion": _igualacion}
    for usado in dict.fromkeys([metodo if metodo in escritores else "reduccion", "reduccion"]):
        try:
            salida = _verificados(katex, escritores[usado](katex))
        except (ErrorVerificacion, ValueError, ZeroDivisionError, IndexError):
            salida = []
        if salida:
            return usado, salida
    return metodo, []


def pasos(katex: str, metodo: str = "reduccion") -> list[tuple[str, str]]:
    return escribir(katex, metodo)[1]


_LETRA_VOZ = {"x": "equis", "y": "ye"}
_ORDINAL = ("primera", "segunda")


def _incognita_a_despejar(coefs: list[tuple]) -> tuple[int, str]:
    """(fila, letra): la que tiene coeficiente ±1 (mejor ye); si no hay, ye en la primera."""
    for letra, k in (("y", 1), ("x", 0)):
        for i, fila in enumerate(coefs):
            if abs(fila[k]) == 1:
                return i, letra
    return 0, "y"


def _despeje(fila: tuple, letra: str) -> sp.Expr:
    a, b, c = fila
    return (c - a * X) / b if letra == "y" else (c - b * Y) / a


def _lineal_en(e: sp.Expr) -> str:
    """«4x − 10», y «13 − 3x» (como el libro) si la letra va restando."""
    e = sp.expand(e)
    letra = next((s for s in (X, Y) if e.has(s)), None)
    if letra is None:
        return sp.latex(e)
    k, m = e.coeff(letra), e - e.coeff(letra) * letra
    if m == 0:
        return _termino(k, str(letra), True)
    if k > 0:
        return f"{_termino(k, str(letra), True)} {'-' if m < 0 else '+'} {sp.latex(abs(m))}"
    return f"{sp.latex(m)}{_termino(k, str(letra), False)}"


def _latex_despeje(e: sp.Expr) -> str:
    e = sp.together(sp.expand(e))
    numerador, denominador = e.as_numer_denom()
    if denominador == 1:
        return _lineal_en(numerador)
    if denominador.could_extract_minus_sign():
        numerador, denominador = -numerador, -denominador
    return f"\\frac{{{_lineal_en(numerador)}}}{{{sp.latex(denominador)}}}"


def _sustituido(fila: tuple, letra: str, expresion: str) -> str:
    """«3x + 2(x + 1) = 12»: la otra fila con la letra cambiada por su expresión."""
    a, b, c = fila
    coef = b if letra == "y" else a
    signo = "-" if coef < 0 else "+"
    cuerpo = f"({expresion})" if abs(coef) == 1 else f"{sp.latex(abs(coef))}({expresion})"
    if letra == "y":
        otro = _termino(a, "x", True)
        texto = (otro + f" {signo} {cuerpo}") if otro else (("-" if coef < 0 else "") + cuerpo)
    else:
        otro = _termino(b, "y", False)
        texto = ("-" if coef < 0 else "") + cuerpo + otro
    return f"{texto} = {sp.latex(c)}"


def _sustitucion(katex: str) -> list[tuple[str, str]]:
    salida: list[tuple[str, str]] = []
    coefs = list(_ordenar(katex, salida))
    i, v = _incognita_a_despejar(coefs)
    u = "x" if v == "y" else "y"
    U = X if u == "x" else Y
    otra = coefs[1 - i]
    expr = _despeje(coefs[i], v)
    despejada = f"{v} = {_latex_despeje(expr)}"
    salida.append((a_katex([despejada, _lineal(*otra)]),
                   f"Despejamos {_LETRA_VOZ[v]} de la {_ORDINAL[i]} ecuación."))
    salida.append((a_katex([despejada, _sustituido(otra, v, _latex_despeje(expr))]),
                   f"Sustituimos esa expresión en la {_ORDINAL[1 - i]} ecuación."))
    a, b, c = otra
    una = sp.expand((a * X + b * Y - c).subs(sp.Symbol(v), expr))  # k·u − m = 0
    k, m = una.coeff(U), -(una - una.coeff(U) * U)
    if k == 0:
        return []
    u0 = sp.nsimplify(m / k)
    v0 = sp.nsimplify(expr.subs(U, u0))
    if k.is_integer and m.is_integer and k != 1:
        salida.append((a_katex([despejada, f"{_termino(k, u, True)} = {sp.latex(m)}"]),
                       "Quitamos el paréntesis y juntamos los términos semejantes."))
        salida.append((a_katex([despejada, f"{u} = {sp.latex(u0)}"]), f"Despejamos {_LETRA_VOZ[u]}."))
    else:
        salida.append((a_katex([despejada, f"{u} = {sp.latex(u0)}"]),
                       f"Quitamos el paréntesis, juntamos los términos semejantes y despejamos {_LETRA_VOZ[u]}."))
    par = (u0, v0) if u == "x" else (v0, u0)
    salida.append((a_katex([f"x = {sp.latex(par[0])}", f"y = {sp.latex(par[1])}"]),
                   f"Reemplazamos {_LETRA_VOZ[u]} en la expresión de {_LETRA_VOZ[v]}."))
    return salida


def _igualacion(katex: str) -> list[tuple[str, str]]:
    salida: list[tuple[str, str]] = []
    coefs = list(_ordenar(katex, salida))
    v = "y" if all(f[1] != 0 for f in coefs) else "x"
    u = "x" if v == "y" else "y"
    U = X if u == "x" else Y
    if any((f[1] if v == "y" else f[0]) == 0 for f in coefs):
        return []
    e1, e2 = (_despeje(f, v) for f in coefs)
    l1, l2 = _latex_despeje(e1), _latex_despeje(e2)
    salida.append((a_katex([f"{v} = {l1}", f"{v} = {l2}"]),
                   f"Despejamos {_LETRA_VOZ[v]} en las dos ecuaciones."))
    salida.append((a_katex([f"{l1} = {l2}", f"{v} = {l1}"]), f"Igualamos las dos expresiones de {_LETRA_VOZ[v]}."))
    u0 = sp.nsimplify(sp.solve(sp.Eq(e1, e2), U)[0])
    v0 = sp.nsimplify(e1.subs(U, u0))
    salida.append((a_katex([f"{u} = {sp.latex(u0)}", f"{v} = {l1}"]),
                   f"Resolvemos esa ecuación de una incógnita: {_LETRA_VOZ[u]} vale {sp.latex(u0)}."))
    par = (u0, v0) if u == "x" else (v0, u0)
    salida.append((a_katex([f"x = {sp.latex(par[0])}", f"y = {sp.latex(par[1])}"]),
                   f"Reemplazamos {_LETRA_VOZ[u]} en la primera expresión."))
    return salida


def _reduccion(katex: str) -> list[tuple[str, str]]:
    """Reducción: se elimina ye multiplicando y sumando las ecuaciones."""
    sistema = analizar_sistema(katex)
    x0, y0 = sistema.solucion
    salida: list[tuple[str, str]] = []
    (a1, b1, c1), (a2, b2, c2) = _ordenar(katex, salida)
    primera = _lineal(a1, b1, c1)
    if b1 == 0 or b2 == 0:
        return []  # una fila ya no tiene ye: no es el caso de la reducción
    g = math.gcd(int(abs(b1)), int(abs(b2))) if b1.is_integer and b2.is_integer else 1
    m1, m2 = b2 / g, -b1 / g
    if m1 < 0:
        m1, m2 = -m1, -m2
    if m1 == 1 and abs(m2) == 1:
        explicacion = ("Sumamos las dos ecuaciones: se elimina ye." if m2 == 1 else
                       "Restamos la segunda ecuación de la primera: se elimina ye.")
    else:
        if m1 == 1:
            que = "cambiamos los signos de la segunda" if m2 == -1 else f"multiplicamos la segunda por {sp.latex(m2)}"
            frase = que[0].upper() + que[1:]
        else:
            segunda = ("cambiamos los signos de la segunda" if m2 == -1 else
                       "dejamos la segunda igual" if m2 == 1 else f"la segunda por {sp.latex(m2)}")
            frase = f"Multiplicamos la primera por {sp.latex(m1)} y {segunda}"
        salida.append((a_katex([_lineal(m1 * a1, m1 * b1, m1 * c1), _lineal(m2 * a2, m2 * b2, m2 * c2)]),
                       f"{frase} para eliminar ye."))
        explicacion = "Sumamos las dos ecuaciones: se elimina ye."
    ax, cx = m1 * a1 + m2 * a2, m1 * c1 + m2 * c2
    if ax == 0:
        return []
    salida.append((a_katex([_lineal(ax, 0, cx), primera]), explicacion))
    if ax == -1:
        salida.append((a_katex([f"x = {sp.latex(x0)}", primera]), "Cambiamos los signos de los dos miembros."))
    elif ax != 1:
        salida.append((a_katex([f"x = {sp.latex(x0)}", primera]), f"Dividimos entre {sp.latex(ax)} y despejamos equis."))
    valor = sp.latex(x0) if (a1 == 1 and x0 >= 0 and x0.is_integer) else f"({sp.latex(x0)})"
    reemplazo = re.sub(r"^-?(\d*)x", lambda m: ("-" if m.group().startswith("-") else "") + m.group(1) + valor, primera)
    salida.append((a_katex([f"x = {sp.latex(x0)}", reemplazo]), "Reemplazamos equis en la primera ecuación."))
    salida.append((a_katex([f"x = {sp.latex(x0)}", f"y = {sp.latex(y0)}"]),
                   "Despejamos ye."))
    return salida


# ── Lectura de Gemini ────────────────────────────────────────────────────────

_RE_LLAVE_ARREGLO = re.compile(
    r"(?:\\left\s*)?\\\{\s*\\begin\{(?P<env>array|aligned|matrix|gathered)\}(?:\{[^{}]*\})?(?P<c>.*?)\\end\{(?P=env)\}"
    r"(?:\s*\\right\s*\.)?", re.S)
_RE_CASOS = re.compile(r"\\begin\{cases\}(?P<c>.*?)\\end\{cases\}", re.S)


def _filas_limpias(cuerpo: str) -> list[str]:
    return [re.sub(r"\s+", " ", f.replace("&", "")).strip() for f in re.split(r"\\\\", cuerpo) if f.strip()]


def normalizar(texto: str | None) -> str | None:
    """Gemini escribe el sistema de varias formas: «\\left\\{\\begin{array}{l} … \\end{array}\\right.»,
    con «&» de alineación o «\\begin{aligned}». Todas pasan a «\\begin{cases} … \\end{cases}»."""
    if not texto or "\\begin" not in texto:
        return texto
    t = _RE_LLAVE_ARREGLO.sub(lambda m: a_katex(_filas_limpias(m.group("c"))), texto)
    return _RE_CASOS.sub(lambda m: a_katex(_filas_limpias(m.group("c"))), t)


def en_forma_ordenada(katex: str) -> bool:
    """¿Cada fila está escrita como «a·x + b·y = c»?"""
    compacto = lambda s: re.sub(r"\s+", "", s)
    return all(compacto(f) == compacto(_lineal(a, b, c)) for f, (a, b, c) in zip(filas(katex), coeficientes(katex)))
