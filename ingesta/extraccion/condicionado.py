"""Valor numérico con condiciones (cap. «Productos notables III»).

El libro da dos condiciones y pide un valor: «a + b = 3, ab = 2, M = a² + b²».
Aquí se arma el enunciado que lee el verificador (`verificador/condicionado.py`),
con las piezas separadas por «;»: `a + b = 3;\\ a b = 2;\\ M = a^2 + b^2`.

Los pasos (procedimiento) los escribe el sistema con el producto notable que
relaciona los datos con lo pedido (S = x + y, D = x − y, P = xy, Q = x² + y²):

    binomio al cuadrado           S² = Q + 2P
    cuadrado de una diferencia    D² = Q − 2P
    identidades de Legendre       S² − D² = 4P,  S² + D² = 2Q
"""
from __future__ import annotations

import re

import sympy as sp

from verificador.base import ErrorVerificacion
from verificador.condicionado import (Condicionado, analizar_condicionado, comprobar_paso, concluye,
                                      es_condicionado, piezas)
from verificador.verificar import verificar_cadena

_S, _D, _P, _Q = sp.symbols("S D P Q")
_IDENTIDADES = (  # (nombre, izquierda, derecha, cómo se escribe)
    ("el binomio al cuadrado", _S**2, _Q + 2 * _P, "{S}^2 = {Q} + 2{P}"),
    ("el cuadrado de una diferencia", _D**2, _Q - 2 * _P, "{D}^2 = {Q} - 2{P}"),
    ("la identidad de Legendre", _S**2 - _D**2, 4 * _P, "{S}^2 - {D}^2 = 4{P}"),
    ("la identidad de Legendre", _S**2 + _D**2, 2 * _Q, "{S}^2 + {D}^2 = 2{Q}"),
)


def limpiar(t: str, separar_letras) -> str:
    """Notación del libro o del modelo: `\\left`, `[ ]`, `\\{ \\}` de agrupación, letras pegadas."""
    t = re.sub(r"\\[dt]frac", r"\\frac", t or "")
    t = t.replace("\\left", "").replace("\\right", "").replace("\\{", "(").replace("\\}", ")")
    t = t.replace("[", "(").replace("]", ")")
    t = re.sub(r"\\[,;:! ]|\\ ", " ", t)
    t = re.sub(r"\\geq?|\\geqslant", ">", re.sub(r"\\leq?|\\leqslant", "<", t))
    return re.sub(r"\s+", " ", separar_letras(t)).strip()


def armar(katex: str, separar_letras) -> str | None:
    """El enunciado con las piezas separadas por «;», o None si no es de este tipo."""
    t = limpiar(katex, separar_letras)
    if not es_condicionado(t):
        return None
    partes = [re.sub(r"^\((.*)\)$", r"\1", p).strip() for p in piezas(t)]
    return ";\\ ".join(partes)


# ── Qué es cada dato ─────────────────────────────────────────────────────────


def _clase(e: sp.Expr, c: Condicionado) -> sp.Symbol | None:
    """¿La expresión es S, D, P o Q de las dos incógnitas (o −D)?"""
    u, v = c.incognitas
    e = sp.expand(e)
    for simbolo, forma in ((_S, u + v), (_D, u - v), (_P, u * v), (_Q, u**2 + v**2)):
        if sp.expand(e - forma) == 0:
            return simbolo
    return None


def _datos(c: Condicionado) -> dict | None:
    """{S: 3, P: 2}: el valor de cada dato, si cada condición es «dato = valor»."""
    datos = {}
    for rel in c.condiciones:
        clase = _clase(rel.izquierda, c)
        if clase is None or rel.derecha.free_symbols & set(c.incognitas):
            return None
        datos[clase] = rel.derecha
    return datos if len(datos) == 2 else None


def _pedido(c: Condicionado) -> tuple[sp.Symbol | None, bool]:
    """(clase de lo pedido, ¿hay que reducirlo antes?)."""
    clase = _clase(c.pedido, c)
    if clase is not None:
        return clase, False
    return _clase(sp.expand(c.pedido), c), True


def _identidad(datos: dict, pedido: sp.Symbol):
    for nombre, izq, der, forma in _IDENTIDADES:
        usados = (izq - der).free_symbols
        if pedido in usados and set(datos) <= usados and len(usados) == 3:
            return nombre, izq, der, forma
    return None


def titulo(c: Condicionado) -> str:
    datos, (pedido, _r) = _datos(c), _pedido(c)
    ident = _identidad(datos, pedido) if datos and pedido is not None else None
    return f"Hallar un valor con {ident[0]}" if ident else "Hallar un valor numérico con condiciones"


def pistas(c: Condicionado) -> list[str]:
    """En palabras (el avatar las lee)."""
    return ["Fíjate qué datos tienes: la suma, la diferencia, el producto o la suma de los cuadrados.",
            "Elige el producto notable que los relaciona, por ejemplo el binomio al cuadrado.",
            "Reemplaza los datos y despeja lo que te piden; si sale un cuadrado, usa la condición del signo."]


def _para_voz(t: str) -> str:
    """«a b» → «a · b» y «4(3)» → «4 · 3»: así se lee «a por be», «4 por 3»."""
    t = re.sub(r"(?<=[a-z])\s+(?=[a-z])", r" \\cdot ", t)
    t = re.sub(r"\((\d+)\)\s*\((\d+)\)", r"\1 \\cdot \2", t)
    return re.sub(r"(\d)\s*\((\d+)\)", r"\1 \\cdot \2", t)


def locucion(c: Condicionado, texto: str, voz_katex) -> str:
    partes = [_para_voz(p.strip()) for p in texto.split(";\\ ")]
    condiciones = " y ".join(voz_katex(p) for p in partes[:2])
    pide = c.nombre if c.nombre else voz_katex(_para_voz(c.pedido_texto))
    extra = ""
    if len(partes) == 4:
        extra = f", sabiendo que {voz_katex(partes[3])}"
    que = f"{c.nombre}, que es {voz_katex(_para_voz(c.pedido_texto))}" if c.nombre else pide
    return f"Si {condiciones}, calcula {que}{extra}."


def puntaje(c: Condicionado, texto: str) -> int:
    """Básico: la suma de cuadrados con la suma (o diferencia) y el producto.
    Intermedio: hallar el producto, la suma o la diferencia, reducir antes lo
    pedido o usar la condición del signo. Avanzado: con un parámetro."""
    pedido, reducir = _pedido(c)
    puntos = 4 + min(len(texto) // 40, 2)
    if pedido != _Q:
        puntos += 8
    if reducir:
        puntos += 10
    if len(texto.split(";\\ ")) == 4:
        puntos += 4
    if c.parametros:
        puntos += 14
    return puntos


# ── Pasos que escribe el sistema ─────────────────────────────────────────────


def _texto_dato(simbolo: sp.Symbol, c: Condicionado) -> str:
    u, v = (sp.latex(s) for s in c.incognitas)
    return {_S: f"({u} + {v})", _D: f"({u} - {v})", _P: f"{u} {v}", _Q: f"{u}^2 + {v}^2"}[simbolo]


def _escribir(forma: str, textos: dict) -> str:
    """«{S}^2 = {Q} + 2{P}» con cada dato escrito: «(6)^2 = N + 2(-2)»."""
    def poner(m: re.Match) -> str:
        texto = textos[{"S": _S, "D": _D, "P": _P, "Q": _Q}[m.group(2)]]
        coeficiente = m.group(1) or ""
        envolver = (coeficiente or m.group(3)) and not texto.startswith("(") and re.search(r"[+-]", texto)
        return coeficiente + (f"({texto})" if envolver else texto) + (m.group(3) or "")
    return re.sub(r"(\d)?\{([SDPQ])\}(\^2)?", poner, forma)


def escribir(c: Condicionado, texto: str) -> list[tuple[str, str]]:
    """Pasos del procedimiento; vacío si no hay un producto notable que sirva o si
    algún paso no se comprueba."""
    datos = _datos(c)
    pedido, reducir = _pedido(c)
    if datos is None or pedido is None or pedido in datos:
        return []
    ident = _identidad(datos, pedido)
    if ident is None:
        return []
    nombre_ident, izq, der, forma = ident
    nombre = c.nombre or f"({c.pedido_texto})"
    pasos: list[tuple[str, str]] = []
    if reducir:
        pasos.append((f"{nombre} = {_texto_dato(pedido, c).strip('()')}", "Reducimos la expresión que nos piden."))
    letras = {s: _texto_dato(s, c) for s in (_S, _D, _P, _Q)}
    pasos.append((_escribir(forma, letras), f"Usamos {nombre_ident}."))
    reemplazos = {s: f"({sp.latex(v)})" for s, v in datos.items()}
    reemplazos[pedido] = c.nombre or f"({c.pedido_texto})"
    cuadrado = pedido in (_S, _D)
    pasos.append((_escribir(forma, reemplazos), "Reemplazamos los datos."))
    # Despejar lo pedido.
    if cuadrado:  # lo pedido es x + y o x − y: primero sale su cuadrado
        w = sp.Symbol("W")
        despeje = sp.solve((izq - der).subs(datos).subs(pedido**2, w), w)
        if len(despeje) != 1 or despeje[0].free_symbols:
            return []
        pasos.append((f"{nombre}^2 = {sp.latex(sp.simplify(despeje[0]))}", "Despejamos el cuadrado."))
        pasos.append((f"{nombre} = {sp.latex(c.valor)}",
                      "Por la condición, tomamos el valor que corresponde." if len(texto.split(";\\ ")) == 4
                      else "Sacamos la raíz cuadrada."))
    else:
        pasos.append((f"{c.nombre or c.pedido_texto} = {sp.latex(c.valor)}", "Despejamos."))
    salida, anterior = [], None
    for formula, explicacion in pasos:
        if formula != anterior:
            salida.append((formula, explicacion))
            anterior = formula
    try:
        for formula, _ in salida:
            comprobar_paso(c, formula)
    except ErrorVerificacion:
        return []
    if not concluye(c, salida[-1][0]):
        return []
    cadena = " \\implies ".join([texto] + [f for f, _ in salida])
    return salida if verificar_cadena(cadena).ok else []


# ── Para el banco: plantillas y variantes ────────────────────────────────────


def formula_simbolica(texto: str, separar_letras) -> str | None:
    """Plantilla: el valor con las letras comodín de los huecos («a² − 2b»)."""
    from verificador.normalizar import Relacion, analizar_enunciado, analizar_expresion

    try:
        partes = [p.strip() for p in texto.split(";\\ ")]
        if len(partes) != 3:
            return None
        pedido = re.sub(r"^\s*[A-Z]\s*=\s*", "", partes[2])
        e = analizar_expresion(separar_letras(pedido))
        incognitas = sorted(e.free_symbols, key=str)
        condiciones = []
        for p in partes[:2]:
            rel = analizar_enunciado(separar_letras(p))
            if not isinstance(rel, Relacion):
                return None
            condiciones.append(sp.expand(rel.izquierda - rel.derecha))
        soluciones = sp.solve(condiciones, incognitas, dict=True)
        valores = []
        for s in soluciones:
            v = sp.simplify(e.subs(s))
            if not any(sp.simplify(v - w) == 0 for w in valores):
                valores.append(v)
        if len(valores) != 1 or any(p.exp.is_Rational and not p.exp.is_integer for p in valores[0].atoms(sp.Pow)):
            return None
        return sp.latex(sp.expand(valores[0]))
    except (ErrorVerificacion, ValueError, NotImplementedError, sp.PolynomialError):
        return None


def aceptable(c: Condicionado, d: Condicionado, texto_c: str, texto_d: str) -> bool:
    """Misma forma (lo pedido, la desigualdad) y respuesta igual de «limpia», con
    soluciones reales (no x² + y² negativo)."""
    if (c.nombre, c.pedido_texto) != (d.nombre, d.pedido_texto) or len(texto_c.split(";\\ ")) != len(texto_d.split(";\\ ")):
        return False
    if _datos(c) is not None and (_datos(d) is None or set(_datos(c)) != set(_datos(d))):
        return False
    if not all(all(v.is_real for v in s.values()) for s in d.soluciones):
        return False
    if d.parametros:
        return True
    if not d.valor.is_rational or abs(d.valor) > 400:
        return False
    return not (c.valor.is_integer and not d.valor.is_integer)
