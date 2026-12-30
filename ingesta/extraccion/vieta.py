"""Suma y producto de raíces de una ecuación cuadrática (cap. «Ecuación cuadrática III»).

El libro escribe la ecuación en la fórmula y la pregunta en el texto
(«Calcula la suma de sus raíces.», «Encuentra el valor de a si el producto de
las raíces de la ecuación es tres.»). Aquí se juntan en el enunciado que lee
el verificador (`verificador/vieta.py`): `2x^2 - 3x + 7 = 0;\\ x_1 + x_2`.

Los pasos (procedimiento) los escribe el sistema con las fórmulas estándar:
suma = −b/a y producto = c/a; cada paso se comprueba con SymPy.
"""
from __future__ import annotations

import re
import unicodedata

import sympy as sp

from verificador.base import ErrorVerificacion
from verificador.vieta import (Vieta, _a_suma_producto, _letras_raiz, _S, _P, _X, comprobar_paso, con_letras,
                               concluye, es_vieta, tiene_raices)
from verificador.verificar import verificar_cadena

SUMA = "x_1 + x_2"
PRODUCTO = "x_1 \\cdot x_2"

_NUMEROS = {"cero": 0, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
            "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
            "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veinticinco": 25,
            "treinta": 30}
_NUMERO = r"(?:menos\s+|-\s*)?(?:\d+(?:/\d+)?|" + "|".join(sorted(_NUMEROS, key=len, reverse=True)) + r")\b"


def _sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()


def _numero(t: str) -> str:
    t = t.strip()
    signo = "-" if t.startswith(("menos", "-")) else ""
    t = re.sub(r"^(menos\s+|-\s*)", "", t)
    if "/" in t:
        a, b = t.split("/")
        return f"{signo}\\frac{{{a}}}{{{b}}}"
    return signo + (str(_NUMEROS[t]) if t in _NUMEROS else t)


_RAICES = r"(?:sus|las|ambas)?\s*(?:dos\s+)?raices(?:\s+de\s+(?:la|esta)\s+ecuacion)?(?:\s+dada)?"
_VERBO = r"\s+(?:es|sea|sean|son|vale|valga|resulta|igual\s+a|es\s+igual\s+a|sea\s+igual\s+a)\s+"


def pregunta(instruccion: str | None) -> str | None:
    """Lo que pide el texto, en notación de raíces; None si no habla de raíces."""
    t = _sin_tildes(instruccion or "")
    if "raic" not in t:
        return None
    if re.search(r"suma\s+de\s+" + _RAICES + r".{0,30}?igual\s+al\s+producto", t):
        return f"{SUMA} = {PRODUCTO}"
    if re.search(r"producto\s+de\s+" + _RAICES + r".{0,30}?igual\s+a\s+la\s+suma", t):
        return f"{PRODUCTO} = {SUMA}"
    for nombre, forma in (("suma", SUMA), ("producto", PRODUCTO)):
        m = re.search(nombre + r"\s+de\s+" + _RAICES + _VERBO + f"({_NUMERO})", t)
        if m:
            return f"{forma} = {_numero(m.group(1))}"
    m = re.search(r"suma\s+de\s+(?:los\s+)?cuadrados\s+de\s+" + _RAICES + _VERBO + f"({_NUMERO})", t)
    if m:
        return f"x_1^2 + x_2^2 = {_numero(m.group(1))}"
    if re.search(r"suma\s+de\s+(?:los\s+)?cuadrados\s+de\s+" + _RAICES, t):
        return "x_1^2 + x_2^2"
    if re.search(r"suma\s+de\s+(?:las\s+)?inversas\s+de\s+" + _RAICES, t):
        return "\\frac{1}{x_1} + \\frac{1}{x_2}"
    suma = re.search(r"suma\s+de\s+" + _RAICES, t)
    producto = re.search(r"producto\s+de\s+" + _RAICES, t)
    if suma and not producto:
        return SUMA
    if producto and not suma:
        return PRODUCTO
    return None


def normalizar(t: str) -> str:
    """Notación de la lectura del modelo: «x_{1}» → «x_1», «\\dfrac» → «\\frac», espacios."""
    t = re.sub(r"x_\{\s*([12])\s*\}", r"x_\1", t or "")
    t = re.sub(r"\\[dt]frac", r"\\frac", t)
    return re.sub(r"\s+", " ", t).strip()


def armar(katex: str, instruccion: str | None, preparar) -> str | None:
    """El enunciado completo («ecuación; pregunta»), o None si no es de raíces.
    `preparar` es el de `extraccion.algebra` (separa letras, quita `\\left`…)."""
    t = normalizar(katex)
    if tiene_raices(t):
        piezas = [p.strip() for p in re.split(r";|\\qquad|\\quad", re.sub(r"\\[,;:! ]|\\ ", " ", t)) if p.strip()]
        if len(piezas) != 2 or tiene_raices(piezas[0]):
            return None
        ecuacion, que = piezas
    else:
        que = pregunta(instruccion)
        if que is None or "=" not in t or not re.search(r"x\s*\^\s*\{?\s*2", t):
            return None
        ecuacion = t
    try:
        ecuacion = preparar(ecuacion)
    except Exception:
        return None
    texto = f"{ecuacion};\\ {que}"
    return texto if es_vieta(texto) else None


# ── Lo que se dice y se muestra ──────────────────────────────────────────────


def _lado(v: Vieta) -> str:
    """Lo que se pregunta, sin el nombre («M = …» → «…»)."""
    lado = re.split(r";", v.ecuacion, maxsplit=1)[1].replace("\\ ", "").strip()
    return re.sub(r"^\s*[A-Z]\s*=\s*", "", lado) if v.nombre else lado


def lado(v: Vieta) -> str:
    return _lado(v)


def que_pregunta(v: Vieta) -> str:
    """«la suma de sus raíces», «el producto de sus raíces», …"""
    p = re.sub(r"\s+", "", _lado(v))
    if v.nombre:
        return f"el valor de {v.nombre}"
    return {"x_1+x_2": "la suma de sus raíces", "x_1\\cdotx_2": "el producto de sus raíces",
            "x_1x_2": "el producto de sus raíces"}.get(p, "el valor pedido")


def titulo(v: Vieta) -> str:
    if v.es_condicion:
        return "Hallar el parámetro con la suma o el producto de raíces"
    p = que_pregunta(v)
    if p == "la suma de sus raíces":
        return "Calcular la suma de raíces"
    if p == "el producto de sus raíces":
        return "Calcular el producto de raíces"
    return "Calcular una expresión con las raíces"


def pistas(v: Vieta) -> list[str]:
    """En palabras (el avatar las lee): nada de «x²» ni «=»."""
    if v.es_condicion:
        return ["Ordena la ecuación: ahora a, b y c dependen de la letra que buscas.",
                "Escribe la suma (menos b entre a) o el producto (c entre a) y úsalos en la condición.",
                "Resuelve la ecuación que queda para esa letra y comprueba que a no sea cero."]
    return ["Pasa todo al primer miembro y ordena: primero equis al cuadrado, luego equis y al final el número.",
            "Identifica a, b y c con su signo: a acompaña a equis al cuadrado, b a equis y c es el número solo.",
            "La suma de raíces es menos b entre a; el producto, c entre a."]


# ── Pasos que escribe el sistema ─────────────────────────────────────────────


def _escrito(e: sp.Expr) -> str:
    """«-(2a + 3)» mejor que «-2a - 3»: como lo escribe el libro."""
    e = sp.expand(e)
    if e.is_Add and e.could_extract_minus_sign():
        return f"-({sp.latex(-e)})"
    return sp.latex(e)


def _una_fraccion(e: sp.Expr) -> str:
    """«\\frac{2a + 3}{5}» (una sola fracción, signo delante si hace falta)."""
    from .algebra import latex_ordenado

    num, den = sp.fraction(sp.together(sp.cancel(sp.together(e))))
    num, den = sp.expand(num), sp.expand(den)
    if den.could_extract_minus_sign():
        num, den = -num, -den
    if den == 1:
        return latex_ordenado(num)  # «5 - m»: empieza por un término positivo
    if num.could_extract_minus_sign():
        return f"-\\frac{{{sp.latex(-num)}}}{{{sp.latex(den)}}}"
    return f"\\frac{{{sp.latex(num)}}}{{{sp.latex(den)}}}"


def _grupo(e: sp.Expr) -> str:
    t = _escrito(e)
    return f"({t})" if sp.expand(e).is_Add or t.startswith("-") else t


def _frac(n: sp.Expr, d: sp.Expr) -> str:
    """«\\frac{-3}{2}» tal cual (sin simplificar); con a = 1, sin fracción."""
    if sp.expand(d) == 1:
        return _escrito(n)
    return f"\\frac{{{_escrito(n)}}}{{{_escrito(d)}}}"


def _sin_espacios(t: str) -> str:
    return re.sub(r"\s+", "", t)


def _suma(a: sp.Expr, b: sp.Expr) -> str:
    return f"-{_grupo(b)}" if sp.expand(a) == 1 else f"-{_frac(b, a)}"


def _ordenada(v: Vieta) -> str:
    return f"{sp.latex(sp.collect(sp.expand(v.a * _X**2 + v.b * _X + v.c), _X), order='lex')} = 0"


def en_general(v: Vieta) -> bool:
    ecuacion = v.ecuacion.split(";")[0]
    return re.sub(r"\s+", "", ecuacion).endswith("=0")


def _sustituir_texto(reducida: sp.Expr, s: str, p: str) -> str:
    """La expresión en S y P con los valores escritos (sin calcular): «\\frac{3}{5} + \\frac{2}{5}»,
    «(m + 1)^2 - 2(6)»."""
    marca_s, marca_p = sp.Symbol("ZA"), sp.Symbol("ZB")  # «ZA» antes que «ZB»: la suma primero
    texto = sp.latex(reducida.subs({_S: marca_s, _P: marca_p}), order="lex")

    def poner(valor: str, m: re.Match) -> str:
        compuesto = valor.startswith("-") or re.search(r"[+-]", valor[1:]) is not None
        if not valor.startswith("(") and (m.group(1) or m.group(2) or compuesto):
            valor = f"\\left({valor}\\right)"
        return (m.group(1) or "") + valor + (m.group(2) or "")

    for marca, valor in (("ZA", s), ("ZB", p)):
        texto = re.sub(rf"(\d\s*)?{marca}(\^)?", lambda m, valor=valor: poner(valor, m), texto)
    return texto


def escribir(v: Vieta) -> list[tuple[str, str]]:
    """Pasos del procedimiento; vacío si alguno no se comprueba."""
    pasos: list[tuple[str, str]] = []
    if not en_general(v):
        pasos.append((_ordenada(v), "Pasamos todo al primer miembro y ordenamos la ecuación."))
    try:
        from verificador.normalizar import analizar_expresion, analizar_proposicion
        from verificador.vieta import con_letras
        lado = _lado(v)
        if v.es_condicion:
            prop = analizar_proposicion(con_letras(lado, v.raices))
            izquierda, derecha = prop.terminos
            reducida = _a_suma_producto(izquierda, v.raices) - _a_suma_producto(derecha, v.raices)
        else:
            pregunta_sp = analizar_expresion(con_letras(lado, v.raices))
            reducida = _a_suma_producto(pregunta_sp, v.raices)
    except ErrorVerificacion:
        return []
    usa_s, usa_p = reducida.has(_S), reducida.has(_P)
    a, b, c = v.a, v.b, v.c
    if usa_s:
        pasos.append((f"{SUMA} = {_suma(a, b)}", "Aplicamos la suma de raíces: menos b entre a."))
        s = _una_fraccion(-b / a) if v.parametro is not None else sp.latex(sp.simplify(-b / a))
        if _sin_espacios(_suma(a, b)) != _sin_espacios(s):
            pasos.append((f"{SUMA} = {s}", "Simplificamos."))
    if usa_p:
        pasos.append((f"{PRODUCTO} = {_frac(c, a)}", "Aplicamos el producto de raíces: c entre a."))
        p = _una_fraccion(c / a) if v.parametro is not None else sp.latex(sp.simplify(c / a))
        if _sin_espacios(_frac(c, a)) != _sin_espacios(p):
            pasos.append((f"{PRODUCTO} = {p}", "Simplificamos."))
    if v.parametro is None:
        s_txt = sp.latex(sp.simplify(-b / a))
        p_txt = sp.latex(sp.simplify(c / a))
        nombre = v.nombre or (lado if re.sub(r"\s+", "", lado) not in ("x_1+x_2", "x_1\\cdotx_2", "x_1x_2") else None)
        if nombre is not None:
            if not v.nombre:  # «x₁² + x₂² = (x₁ + x₂)² − 2x₁x₂»
                pasos.append((f"{nombre} = {_identidad(reducida)}", "Lo escribimos con la suma y el producto de raíces."))
            pasos.append((f"{nombre} = {_sustituir_texto(reducida, s_txt, p_txt)}",
                          f"Reemplazamos la suma y el producto en {v.nombre or 'la expresión'}."))
            pasos.append((f"{nombre} = {sp.latex(v.valor)}", "Calculamos y obtenemos el resultado."))
    else:
        k = v.parametro
        num, den = sp.fraction(sp.together(reducida.subs({_S: -b / a, _P: c / a})))
        ordenar = ("Quitamos los denominadores y ordenamos." if den.has(k) or den != 1 else "Desarrollamos y ordenamos.")
        for formula, explicacion in _condicion(lado, a, b, c, v):
            pasos.append((formula, explicacion))
        izquierda, derecha = _sin_denominadores(num)
        despeje = f"Despejamos {k}."
        if izquierda == k:
            despeje = f"Quitamos los denominadores y despejamos {k}." if den != 1 else despeje
        else:
            pasos.append((f"{sp.latex(izquierda)} = {sp.latex(derecha)}", ordenar))
        if len(v.soluciones) == 1:
            pasos.append((f"{k} = {sp.latex(v.soluciones[0])}", despeje))
        else:
            factorizado = sp.factor(sp.expand(izquierda - derecha))
            pasos.append((f"{sp.latex(factorizado)} = 0", f"Factorizamos: cada factor da un valor de {k}."))
    salida, anterior = [], None
    for formula, explicacion in pasos:
        if formula != anterior:
            salida.append((formula, explicacion))
            anterior = formula
    if not salida:
        return []
    for formula, _ in salida:
        try:
            comprobar_paso(v, formula)
        except ErrorVerificacion:
            return []
    if not concluye(v, salida[-1][0]):
        return []
    cadena = " \\implies ".join([v.ecuacion] + [f for f, _ in salida])
    return salida if verificar_cadena(cadena).ok else []


def _identidad(reducida: sp.Expr) -> str:
    return _sustituir_texto(reducida, f"({SUMA})", PRODUCTO).replace("\\left(", "").replace("\\right)", "")


def _condicion(lado: str, a: sp.Expr, b: sp.Expr, c: sp.Expr, v: Vieta) -> list[tuple[str, str]]:
    """La condición con la suma y el producto escritos con el parámetro:
    «-\\frac{-8}{a} = 2». Una expresión como x₁² + x₂² se reescribe antes con
    la suma y el producto: «(x₁ + x₂)² − 2x₁x₂ = 13»."""
    from verificador.normalizar import analizar_expresion

    izquierda, derecha = [p.strip() for p in lado.split("=", 1)]
    s_txt, p_txt = _una_fraccion(-b / a), _una_fraccion(c / a)
    salida: list[tuple[str, str]] = []
    def miembro(t: str, identidad: list[str]) -> str:
        compacto = re.sub(r"\s+", "", t)
        if compacto == "x_1+x_2":
            return s_txt  # ya simplificada en el paso anterior
        if compacto in ("x_1\\cdotx_2", "x_1x_2"):
            return p_txt
        if not tiene_raices(t):
            return t
        reducida = _a_suma_producto(analizar_expresion(con_letras(t, v.raices)), v.raices)
        identidad.append(_identidad(reducida))
        return _sustituir_texto(reducida, s_txt, p_txt)
    identidad: list[str] = []
    izq, der = miembro(izquierda, identidad), miembro(derecha, identidad)
    if identidad and len(identidad) == 1:
        con_raices = izquierda if tiene_raices(izquierda) and re.sub(r"\s+", "", izquierda) not in _COMPACTOS else derecha
        salida.append((f"{con_raices} = {identidad[0]}", "Lo escribimos con la suma y el producto de raíces."))
    salida.append((f"{izq} = {der}", "Reemplazamos en la condición del problema."))
    return salida


def _sin_denominadores(numerador: sp.Expr) -> tuple[sp.Expr, sp.Expr]:
    """numerador = 0 → «términos con la letra = números» (p. ej. «2a = 8»)."""
    e = sp.expand(numerador)
    libres = e.free_symbols
    constante = e.subs({s: 0 for s in libres})
    variable = sp.expand(e - constante)
    if variable.could_extract_minus_sign():
        variable, constante = -variable, -constante
    return variable, -constante


# ── Para el banco: voz, nivel, plantillas y variantes ────────────────────────

_COMPACTOS = {"x_1+x_2": "la suma de raíces", "x_1\\cdotx_2": "el producto de raíces", "x_1x_2": "el producto de raíces"}


def _miembro_hablado(t: str, voz_katex) -> str:
    return _COMPACTOS.get(re.sub(r"\s+", "", t)) or voz_katex(t)


def condicion_simple(v: Vieta) -> bool:
    """«suma = número», «producto = número» o «suma = producto»."""
    partes = [re.sub(r"\s+", "", p) for p in _lado(v).split("=", 1)]
    return all(p in _COMPACTOS or re.fullmatch(r"-?\d+|-?\\frac\{\d+\}\{\d+\}", p) for p in partes)


def locucion(v: Vieta, voz_katex) -> str:
    ecuacion = voz_katex(v.ecuacion.split(";")[0])
    lado = _lado(v)
    if v.es_condicion:
        izquierda, derecha = [p.strip() for p in lado.split("=", 1)]
        dicho = _miembro_hablado(derecha, voz_katex)
        verbo = "es" if re.fullmatch(r"-?[\d\\frac{} ]+", derecha) else "es igual a"
        if verbo == "es igual a" and dicho.startswith("el "):
            verbo, dicho = "es igual al", dicho[3:]
        return (f"En la ecuación {ecuacion}, halla {voz_katex(str(v.parametro))} si "
                f"{_miembro_hablado(izquierda, voz_katex)} {verbo} {dicho}.")
    if v.nombre:
        return f"En la ecuación {ecuacion}, calcula {v.nombre}, que es {voz_katex(lado)}."
    que = que_pregunta(v)
    return f"En la ecuación {ecuacion}, calcula {que if que != 'el valor pedido' else voz_katex(lado)}."


def explicacion(e: str | None) -> str:
    t = re.sub(r"\s+", " ", (e or "").strip())
    if not t:
        return "Seguimos con el cálculo."
    if len(t) > 90:
        t = t[:90].rsplit(" ", 1)[0].rstrip(",;:") + "."
    return t if t.endswith((".", "!", "?")) else t + "."


def formula_simbolica(v: Vieta, texto: str) -> str | None:
    """Plantilla: la respuesta con las letras comodín de los huecos (−b/a, c/a…)."""
    from verificador.normalizar import Relacion, analizar_enunciado, analizar_expresion

    from .algebra import separar_letras

    try:
        ecuacion, lado = [p.strip() for p in texto.replace("\\ ", " ").split(";", 1)]
        lado = re.sub(r"^\s*[A-Z]\s*=\s*", "", lado)
        rel = analizar_enunciado(separar_letras(ecuacion))
        if not isinstance(rel, Relacion):
            return None
        poli = sp.Poly(sp.expand(rel.izquierda - rel.derecha), _X)
        if poli.degree() != 2:
            return None
        a, b, c = poli.all_coeffs()
        raices = _letras_raiz(texto)
        reducida = _a_suma_producto(analizar_expresion(con_letras(lado, raices)), raices)
        return sp.latex(sp.simplify(reducida.subs({_S: -b / a, _P: c / a})))
    except (ErrorVerificacion, ValueError, sp.PolynomialError):
        return None


def _forma(v: Vieta) -> str:
    """Lo que se pregunta sin los números de la condición («x₁ + x₂ = N»)."""
    return re.sub(r"(?<![_^])\d+", "N", re.sub(r"\s+", "", _lado(v)))


def aceptable(v: Vieta, w: Vieta) -> bool:
    """Una variante sirve si pregunta lo mismo y su respuesta es tan «limpia» como la del molde."""
    if (v.es_condicion != w.es_condicion or que_pregunta(v) != que_pregunta(w) or en_general(v) != en_general(w)
            or _forma(v) != _forma(w)):
        return False
    antes = [v.valor] if v.valor is not None else list(v.soluciones)
    despues = [w.valor] if w.valor is not None else list(w.soluciones)
    if len(antes) != len(despues) or not all(d.is_rational and abs(d) <= 99 for d in despues):
        return False
    if w.es_condicion and any(d == 0 for d in despues):
        return False
    if all(a.is_integer for a in antes) and not all(d.is_integer for d in despues):
        return False
    return all(sp.Rational(d).q <= 12 for d in despues)
