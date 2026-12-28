"""Intervalos en «Subir libro» (cap. «Intervalos»).

El enunciado canónico usa la notación del libro (`\\langle a; b]`) y junta datos
y lo pedido con «;\\ ». Lo que se pregunta suele estar en el texto («calcula el
máximo valor entero de x»): `armar` lo escribe con `\\max_{\\mathbb{Z}}(x)`.
«Grafica en la recta» se practica como «Expresa mediante intervalos» (la
respuesta se escribe, no se dibuja). Verdadero o falso no se admite.
"""
from __future__ import annotations

import itertools
import re

import sympy as sp

from verificador.base import ErrorVerificacion
from verificador.intervalo import (
    Intervalo,
    _a_intervalo,
    _proteger,
    _RE_OPT,
    analizar_intervalo,
    comprobar_paso,
    concluye,
    es_intervalo,
    formatear,
    limpiar,
    piezas,
    valores_de,
)
from verificador.verificar import verificar_cadena

def _tiene_in(t: str) -> bool:
    return re.search(r"\\in(?![a-z])", t) is not None


def _partir_in(t: str) -> list[str]:
    return re.split(r"\\in(?![a-z])", t, maxsplit=1)


_RE_VF = re.compile(r"verdadero\s+o\s+falso|\(\s*V\s*\)|\bV\s*o\s*F\b", re.I)
_RE_OTRO_PROBLEMA = re.compile(r"\b(anterior|previo)\b", re.I)


# ── Enunciado canónico ───────────────────────────────────────────────────────

def _extremo(e: str) -> str:
    s = e.strip().replace(" ", "")
    if s in ("\\infty", "+\\infty", "∞", "+∞"):
        return "+\\infty"
    if s in ("-\\infty", "-∞"):
        return "-\\infty"
    return e.strip()


def canonico(texto: str) -> str:
    """Notación del libro en LaTeX: `\\langle a; b]`, `\\in`, `\\cup`, `\\cap`; piezas con «;\\ »."""
    salida = []
    for p in piezas(texto):
        t, guardados = _proteger(p)

        def poner(m: re.Match) -> str:
            abre, a, b, cierra = guardados[int(m.group(1))]
            izq = "\\langle " if abre in "⟨](" else "["
            der = "\\rangle" if cierra in "⟩[)" else "]"
            return f"{izq}{_extremo(a)}; {_extremo(b)}{der}"
        t = re.sub(r"⟦(\d+)⟧", poner, t)
        t = (t.replace("∈", "\\in").replace("∪", "\\cup").replace("∩", "\\cap").replace("∅", "\\emptyset")
             .replace("ℝ", "\\mathbb{R}").replace("⟨", "\\langle ").replace("⟩", "\\rangle"))
        salida.append(re.sub(r"\s+", " ", t).strip())
    return ";\\ ".join(salida)


def _pedido_del_texto(instruccion: str, objetivo: str) -> str | None:
    """«calcula el máximo valor entero de x» → `\\max_{\\mathbb{Z}}(x)`; None si no pide un número."""
    t = (instruccion or "").lower()
    def op(palabra_max: bool, signo: str | None, entero: bool) -> str:
        dominio = "" if not entero else ("_{\\mathbb{Z}^{" + signo + "}}" if signo else "_{\\mathbb{Z}}")
        return f"\\{'max' if palabra_max else 'min'}{dominio}({objetivo})"
    terminos = []
    patron = (r"\b(m[aá]ximo|m[ií]nimo|mayor(?=\s+(?:valor|entero))|menor(?=\s+(?:valor|entero)))"
              r"(?:\s+valor)?(?:\s+(entero))?(?:\s+(negativo|positivo))?")
    for m in re.finditer(patron, t):
        maximo = m.group(1).startswith(("máx", "max", "mayor"))
        signo = {"negativo": "-", "positivo": "+"}.get(m.group(3) or "")
        terminos.append(op(maximo, signo, bool(m.group(2))))
    if not terminos:
        return None
    if len(terminos) == 2 and re.search(r"\bsuma\b", t):
        return f"{terminos[0]} + {terminos[1]}"
    if len(terminos) == 2 and re.search(r"\bdiferencia\b", t):
        return f"{terminos[0]} - {terminos[1]}"
    return terminos[0] if len(terminos) == 1 else None


def armar(katex: str | None, instruccion: str | None) -> str | None:
    """Enunciado canónico, o None si no es de intervalos (o no se admite)."""
    if not katex:
        return None
    if not es_intervalo(katex):
        # «a + 3 \ge 0; a + 5» con «calcula el mínimo valor entero»: lo pedido está en el texto.
        if not (re.search(r"<|>|\\le|\\ge", katex) and _pedido_del_texto(instruccion or "", "x")):
            return None
    if _RE_VF.search(instruccion or ""):
        return None
    texto = canonico(katex)
    partes = texto.split(";\\ ")
    ultima = partes[-1]
    es_condicion = (_tiene_in(ultima) or re.search(r"<|>|\\le|\\ge", ultima)) and "=" not in ultima
    es_definicion = re.match(r"^\s*[A-Z]\s*=", ultima)
    if not _RE_OPT.search(texto):
        if es_condicion or es_definicion:
            letra = _letra_condicion(partes)
            pedido = _pedido_del_texto(instruccion or "", letra) if letra else None
            if pedido:
                texto = f"{texto};\\ {pedido}"
        else:
            pedido = _pedido_del_texto(instruccion or "", ultima)
            if pedido:
                texto = ";\\ ".join(partes[:-1] + [pedido])
    try:
        analizar_intervalo(texto)
    except ErrorVerificacion:
        return None
    except Exception:
        return None
    return texto


def _letra_condicion(partes: list[str]) -> str | None:
    for p in partes:
        if re.match(r"^\s*[A-Z]\s*=", p):
            continue
        letras = set(re.findall(r"(?<![\\A-Za-z])([a-z])(?![A-Za-z])", re.sub(r"\\[A-Za-z]+", " ", p)))
        if len(letras) == 1:
            return next(iter(letras))
    return None


def es_tema(katex: str | None, instruccion: str | None) -> bool:
    return bool(katex) and es_intervalo(katex)


def motivo_rechazo(katex: str | None, instruccion: str | None) -> str:
    if _RE_VF.search(instruccion or ""):
        return "verdadero o falso: el banco sólo usa ejercicios de respuesta verificable"
    partes = (katex or "").split(";")
    if any(re.fullmatch(r"\s*\(?\s*[A-Z]\s*(?:\\cup|\\cap|-)", p.strip()[:8] or "") for p in partes) and \
            not re.search(r"[A-Z]\s*=", katex or ""):
        return "usa los conjuntos de otro problema (no vienen en el enunciado)"
    return "no se pudo leer el intervalo y lo que se pide"


# ── Clase de ejercicio ───────────────────────────────────────────────────────

def clase(c: Intervalo) -> str:
    """«desigualdad», «operacion», «valores», «extremo», «letras»."""
    if c.letras:
        return "letras"
    if c.tipo == "numero":
        return "extremo"
    if c.nombres:
        return "operacion"
    if c.expresion is not None:
        return "valores"
    return "desigualdad"


def _operaciones(texto: str) -> list[str]:
    ultima = texto.split(";\\ ")[-1]
    return [o for o in re.findall(r"\\cup|\\cap|-", ultima)]


def titulo(c: Intervalo) -> str:
    k = clase(c)
    if k == "desigualdad":
        return "Expresar una desigualdad como intervalo"
    if k == "operacion":
        ops = _operaciones(c.texto)
        if len(ops) == 1:
            return {"\\cup": "Hallar la unión de intervalos", "\\cap": "Hallar la intersección de intervalos",
                    "-": "Hallar la diferencia de intervalos"}[ops[0]]
        return "Operar con intervalos"
    if k == "valores":
        return "Hallar el intervalo de una expresión"
    if k == "letras":
        return "Identificar los extremos de un intervalo"
    pedido = c.pedido or ""
    if "mathbb" in pedido:
        return "Hallar valores enteros en un intervalo"
    return "Hallar el máximo o el mínimo en un intervalo"


def pistas(c: Intervalo) -> list[str]:
    k = clase(c)
    if k == "desigualdad":
        return ["Ubica los extremos en la recta numérica.",
                "Con menor que o mayor que, el extremo queda abierto; con menor o igual, queda cerrado.",
                "Escribe el intervalo de izquierda a derecha, del extremo menor al mayor."]
    if k == "operacion":
        return ["Dibuja cada intervalo en la misma recta numérica.",
                "La unión toma lo cubierto por alguno; la intersección, lo común; la diferencia quita lo del segundo.",
                "Revisa cada extremo: está incluido sólo si pertenece al resultado."]
    if k == "valores":
        return ["Escribe el intervalo como una desigualdad doble.",
                "Haz la misma operación en los tres miembros; si multiplicas por un negativo, la desigualdad cambia de sentido.",
                "Cuando llegues a la expresión del medio, escribe el intervalo."]
    if k == "letras":
        return ["Escribe la desigualdad como intervalo.",
                "Compara los extremos con las letras del intervalo dado.",
                "Reemplaza los valores de las letras en lo que te piden."]
    return ["Escribe el intervalo de los valores en la recta numérica.",
            "Si el extremo está abierto, no se toma: busca el entero más cercano que sí esté dentro.",
            "Si te piden enteros positivos o negativos, mira sólo esa parte de la recta."]


# ── Voz ──────────────────────────────────────────────────────────────────────

def _voz_numero(v: sp.Expr, voz_katex) -> str:
    if v == sp.oo:
        return "más infinito"
    if v == -sp.oo:
        return "menos infinito"
    return voz_katex(sp.latex(v))


def voz_conjunto(s: sp.Set, voz_katex) -> str:
    if s == sp.S.EmptySet:
        return "el conjunto vacío"
    if s == sp.S.Reals:
        return "todos los números reales"
    if isinstance(s, sp.Union):
        return " unido con ".join(voz_conjunto(a, voz_katex) for a in sorted(s.args, key=lambda a: a.inf))
    if isinstance(s, sp.FiniteSet):
        return "el conjunto formado por " + " y ".join(_voz_numero(v, voz_katex) for v in sorted(s.args))
    a, b = _voz_numero(s.start, voz_katex), _voz_numero(s.end, voz_katex)
    if s.start == -sp.oo or s.end == sp.oo:
        incluido = (s.end if s.start == -sp.oo else s.start)
        abierto = s.right_open if s.start == -sp.oo else s.left_open
        borde = b if s.start == -sp.oo else a
        estado = "sin incluirlo" if abierto else "incluido"
        return (f"el intervalo de menos infinito hasta {borde}, {estado}" if s.start == -sp.oo
                else f"el intervalo desde {borde}, {estado}, hasta más infinito")
    if s.left_open and s.right_open:
        return f"el intervalo abierto de {a} a {b}"
    if not s.left_open and not s.right_open:
        return f"el intervalo cerrado de {a} a {b}"
    return f"el intervalo de {a} a {b}, " + ("abierto en " + a + " y cerrado en " + b if s.left_open
                                              else "cerrado en " + a + " y abierto en " + b)


def _voz_pedido(pedido: str, voz_katex) -> str:
    salida, i = [], 0
    for m in _RE_OPT.finditer(pedido):
        j = m.end()
        if j < len(pedido) and pedido[j] == "(":
            nivel, k = 0, j
            while k < len(pedido):
                nivel += {"(": 1, ")": -1}.get(pedido[k], 0)
                if nivel == 0:
                    break
                k += 1
            interior, fin = pedido[j + 1:k], k + 1
        else:
            interior, fin = pedido[j:].strip()[:1], len(pedido)
        antes = pedido[i:m.start()].strip()
        if antes:
            salida.append({"+": "más", "-": "menos"}.get(antes, voz_katex(antes)))
        palabra = "el máximo valor" if m.group(1) == "max" else "el mínimo valor"
        if "mathbb" in m.group(0):
            palabra += " entero" + {"+": " positivo", "-": " negativo"}.get(m.group(2) or "", "")
        salida.append(f"{palabra} de {voz_katex(interior)}")
        i = fin
    resto = pedido[i:].strip()
    if resto:
        salida.append(voz_katex(resto))
    return " ".join(salida)


def locucion(c: Intervalo, texto: str, voz_katex) -> str:
    partes = texto.split(";\\ ")
    k = clase(c)
    if k == "desigualdad":
        return f"Expresa mediante intervalos los valores que cumplen {voz_katex(partes[0])}."
    if k == "operacion":
        datos = ", ".join(f"{n}, {voz_conjunto(s, voz_katex)}" for n, s in c.nombres.items())
        que = (partes[-1].replace("\\cup", " unión ").replace("\\cap", " intersección ").replace("-", " menos ")
               .replace("(", " ").replace(")", " "))
        return f"Dados los intervalos {datos}, halla {re.sub(r'\s+', ' ', que).strip()}."
    condicion = _voz_condicion(c, partes, voz_katex)
    if k == "valores":
        return f"Si {condicion}, ¿a qué intervalo pertenece {voz_katex(partes[-1]).rstrip(', ')}?"
    if k == "letras":
        return f"Si {condicion}, calcula {voz_katex(partes[-1])}."
    return f"Si {condicion}, calcula {_voz_pedido(partes[-1], voz_katex)}."


def _voz_condicion(c: Intervalo, partes: list[str], voz_katex) -> str:
    frases = []
    for p in partes[:-1]:
        if _tiene_in(p):
            izq, der = _partir_in(p)
            letras = re.search(r"\\langle\s*[a-z]\s*;|\[\s*[a-z]\s*;", der)
            if letras:
                frases.append(f"al escribirlo como intervalo se obtiene {voz_katex(izq.strip())} en un intervalo de "
                              f"extremos {', '.join(re.findall(r'(?<![A-Za-z\\])[a-z](?![A-Za-z])', der))}")
                continue
            try:
                s = _conjunto_pieza(der, c)
                frases.append(f"{voz_katex(_sin_par(izq))} pertenece a {voz_conjunto(s, voz_katex)}".replace(" a el ", " al "))
            except ErrorVerificacion:
                frases.append(voz_katex(p))
        else:
            frases.append(voz_katex(p))
    return " y ".join(frases)


def _sin_par(t: str) -> str:
    from verificador.intervalo import _sin_parentesis
    return _sin_parentesis(t.strip())


def _conjunto_pieza(texto: str, c: Intervalo) -> sp.Set:
    from verificador.intervalo import _Conjuntos
    from verificador.base import Limites
    return _Conjuntos(limpiar(texto), c.nombres, Limites()).leer()


def puntaje(c: Intervalo, texto: str) -> int:
    """Básico: una desigualdad, una sola operación, un máximo o mínimo directo.
    Intermedio: varias operaciones, diferencia, valores de una expresión lineal,
    extremos de una expresión. Avanzado: expresiones no lineales, combinaciones
    de máximos y mínimos, extremos con letras."""
    k = clase(c)
    puntos = 2 + min(len(texto) // 40, 2)
    if k == "operacion":
        ops = _operaciones(texto)
        puntos += 4 + 6 * (len(ops) - 1) + (3 if "-" in ops else 0) + 2 * (len(c.nombres) - 2)
    elif k == "valores":
        e = c.expresion
        lineal = e is not None and e.is_polynomial(c.variable) and sp.degree(e, c.variable) == 1
        puntos += 10 if lineal else 22
    elif k == "extremo":
        n = len(_RE_OPT.findall(c.pedido or ""))
        objetivo_simple = re.fullmatch(r"\\(?:max|min)[^(]*\(\s*[a-z]\s*\)", (c.pedido or "").strip()) is not None
        directa = all(re.fullmatch(r"\s*[a-z]\s*", _partir_in(p)[0]) for p in texto.split(";\\ ")[:-1] if _tiene_in(p))
        puntos += 3 + (0 if objetivo_simple and directa else 8) + (14 if n > 1 else 0)
    elif k == "letras":
        puntos += 22
    return puntos


# ── Pasos que escribe el sistema ─────────────────────────────────────────────

def _desigualdad(s: sp.Interval, centro: str) -> str | None:
    """⟨-2; 7] → «-2 < x \\le 7»; [3; +∞⟩ → «x \\ge 3»."""
    if not isinstance(s, sp.Interval):
        return None
    if s.start == -sp.oo and s.end == sp.oo:
        return None
    if s.start == -sp.oo:
        return f"{centro} {'<' if s.right_open else '\\le'} {sp.latex(s.end)}"
    if s.end == sp.oo:
        return f"{centro} {'>' if s.left_open else '\\ge'} {sp.latex(s.start)}"
    return (f"{sp.latex(s.start)} {'<' if s.left_open else '\\le'} {centro} "
            f"{'<' if s.right_open else '\\le'} {sp.latex(s.end)}")


def _pasos_valores(c: Intervalo, e: sp.Expr) -> list[tuple[str, str]] | None:
    """Del intervalo de x al de la expresión: operaciones en los tres miembros."""
    x, dom = c.variable, c.dominio
    if e == x:
        return []
    if not isinstance(dom, sp.Interval):
        return None
    pasos = []
    inicio = _desigualdad(dom, sp.latex(x))
    if inicio is None:
        return None
    acotado = dom.start != -sp.oo and dom.end != sp.oo
    miembros = "los tres miembros" if acotado else "los dos miembros"
    pasos.append((inicio, "Escribimos el intervalo como una desigualdad." if acotado
                  else f"Despejamos {sp.latex(x)} en la condición."))
    if e.is_polynomial(x) and sp.degree(e, x) == 1:
        p, q = sp.Poly(e, x).all_coeffs()
        actual = x
        if p != 1:
            actual = p * x
            texto = _desigualdad(valores_de(actual, dom, x), sp.latex(actual))
            pasos.append((texto, f"Multiplicamos {miembros} por {sp.latex(p)}"
                          + (" y la desigualdad cambia de sentido." if p < 0 else ".")))
        if q != 0:
            texto = _desigualdad(valores_de(e, dom, x), _latex_ordenado(e, x))
            pasos.append((texto, f"{'Sumamos' if q > 0 else 'Restamos'} {sp.latex(abs(q))} en {miembros}."))
        return pasos
    # No lineal: monótona en el intervalo → se evalúa en los extremos.
    try:
        creciente = sp.is_increasing(e, dom, x)
        decreciente = sp.is_decreasing(e, dom, x)
    except Exception:
        return None
    if not (creciente or decreciente):
        return None
    for borde in (dom.start, dom.end):
        if borde in (sp.oo, -sp.oo):
            return None
        texto_e = sp.latex(e)
        sustituido = re.sub(rf"(?<![A-Za-z\\]){sp.latex(x)}(?![A-Za-z])",
                            f"({sp.latex(borde)})" if borde < 0 else sp.latex(borde), texto_e)
        pasos.append((f"{sustituido} = {sp.latex(sp.simplify(e.subs(x, borde)))}",
                      "La expresión es " + ("creciente" if creciente else "decreciente")
                      + " en el intervalo: la evaluamos en los extremos."))
    return pasos


def _latex_ordenado(e: sp.Expr, x: sp.Symbol) -> str:
    p, q = sp.Poly(e, x).all_coeffs()
    termino = sp.latex(p * x)
    return f"{termino} {'+' if q > 0 else '-'} {sp.latex(abs(q))}" if q != 0 else termino


def _subexpresiones(t: str) -> list[str]:
    """Paréntesis interiores de una operación: «(A \\cup B) - (A \\cap B)» → las dos."""
    return [m.group(1) for m in re.finditer(r"\(([^()]*\\(?:cup|cap)[^()]*|[^()]*-[^()]*)\)", t)]


def escribir(c: Intervalo, texto: str) -> list[tuple[str, str]]:
    """Pasos comprobados uno a uno; vacío si alguno no cuadra."""
    k = clase(c)
    partes = texto.split(";\\ ")
    pasos: list[tuple[str, str]] = []
    x = sp.latex(c.variable) if c.variable is not None else "x"
    if k == "desigualdad":
        e = c.expresion
        cond = partes[0]
        if not re.fullmatch(r".*[<>].*", cond.replace("\\le", "<").replace("\\ge", ">")):
            return []
        # «2 < 2x + 1 < 5»: se despeja x en los tres miembros.
        izq_centro = re.split(r"<|>|\\le|\\ge", cond)
        if len(izq_centro) == 3 and re.sub(r"\s", "", izq_centro[1]) != x:
            from verificador.normalizar import analizar_expresion
            centro = analizar_expresion(izq_centro[1])
            if centro.is_polynomial(c.variable) and sp.degree(centro, c.variable) == 1:
                p, q = sp.Poly(centro, c.variable).all_coeffs()
                if q != 0:
                    s = valores_de(p * c.variable, c.dominio, c.variable)
                    pasos.append((_desigualdad(s, sp.latex(p * c.variable)),
                                  f"{'Restamos' if q > 0 else 'Sumamos'} {sp.latex(abs(q))} en los tres miembros."))
                if p != 1:
                    pasos.append((_desigualdad(c.dominio, x), f"Dividimos los tres miembros entre {sp.latex(p)}"
                                  + (" y la desigualdad cambia de sentido." if p < 0 else ".")))
        pasos.append((f"{x} \\in {formatear(c.valor)}",
                      "En la recta: con menor que el extremo queda abierto y con menor o igual, cerrado."))
    elif k == "operacion":
        ultima = partes[-1]
        for sub in _subexpresiones(ultima):
            valor = _conjunto_pieza(sub, c)
            pasos.append((f"{sub.strip()} = {formatear(valor)}", _explicar_operacion(sub)))
        pasos.append((f"{ultima} = {formatear(c.valor)}", _explicar_operacion(ultima)))
    elif k == "valores":
        intermedios = _pasos_valores(c, c.expresion)
        if intermedios is None:
            return []
        pasos.extend(intermedios)
        pasos.append((f"{partes[-1]} \\in {formatear(c.valor)}", "Escribimos el resultado como intervalo."))
    elif k == "letras":
        pasos.append((f"{x} \\in {formatear(c.dominio)}", "Escribimos la desigualdad como intervalo."))
        pasos.append((";\\ ".join(f"{sp.latex(l)} = {sp.latex(v)}" for l, v in sorted(c.letras.items(), key=str)),
                      "Comparamos los extremos con las letras."))
        pedido = partes[-1]
        sustituido = pedido
        for l, v in c.letras.items():
            sustituido = re.sub(rf"(?<![A-Za-z\\]){sp.latex(l)}(?![A-Za-z])", f"({sp.latex(v)})" if v < 0 else sp.latex(v),
                                sustituido)
        pasos.append((f"{sustituido} = {sp.latex(c.valor)}", "Reemplazamos y calculamos."))
    else:  # extremo
        pedido = partes[-1]
        sobre_expresion = any(_tiene_in(p_) and not re.fullmatch(r"\s*\(?\s*[a-z]\s*\)?\s*", _partir_in(p_)[0])
                              for p_ in partes[:-1])
        if sobre_expresion and isinstance(c.dominio, sp.Interval) and _desigualdad(c.dominio, x):
            pasos.append((_desigualdad(c.dominio, x), f"Despejamos {x} en la condición."))
        terminos = list(_RE_OPT.finditer(pedido))
        valores = []
        for m in terminos:
            j = m.end()
            nivel, kk = 0, j
            while kk < len(pedido):
                nivel += {"(": 1, ")": -1}.get(pedido[kk], 0)
                if nivel == 0:
                    break
                kk += 1
            interior = pedido[j + 1:kk]
            from verificador.normalizar import analizar_expresion
            e = analizar_expresion(interior)
            if e != c.variable:
                intermedios = _pasos_valores(c, e)
                if intermedios is None:
                    return []
                pasos.extend(intermedios[1:] if pasos else intermedios)
                pasos.append((f"{interior} \\in {formatear(valores_de(e, c.dominio, c.variable))}",
                              "Escribimos el intervalo de la expresión."))
            termino = pedido[m.start():kk + 1]
            from verificador.intervalo import _evaluar_pedido
            from verificador.base import Limites
            v = _evaluar_pedido(termino, c, Limites())
            valores.append(v)
            pasos.append((f"{termino} = {sp.latex(v)}", _explicar_extremo(m)))
        if len(terminos) > 1:
            resto = pedido
            for m, v in sorted(zip(terminos, valores), key=lambda z: -z[0].start()):
                j = m.end()
                nivel, kk = 0, j
                while kk < len(resto):
                    nivel += {"(": 1, ")": -1}.get(resto[kk], 0)
                    if nivel == 0:
                        break
                    kk += 1
                resto = resto[:m.start()] + (f"({sp.latex(v)})" if v < 0 and m.start() > 0 else sp.latex(v)) + resto[kk + 1:]
            pasos.append((f"{resto} = {sp.latex(c.valor)}", "Operamos con los valores hallados."))
    salida, anterior = [], None
    for f, e in pasos:
        if f and f != anterior:
            salida.append((f, e))
            anterior = f
    if not salida:
        return []
    try:
        for f, _ in salida:
            comprobar_paso(c, f)
    except ErrorVerificacion:
        return []
    if not concluye(c, salida[-1][0]):
        return []
    return salida if verificar_cadena(" \\implies ".join([texto] + [f for f, _ in salida])).ok else []


def _explicar_operacion(t: str) -> str:
    if "\\cup" in t and "\\cap" not in t and "-" not in t:
        return "La unión junta lo que está en alguno de los intervalos."
    if "\\cap" in t and "\\cup" not in t and "-" not in t:
        return "La intersección toma sólo lo que es común a los intervalos."
    if "-" in t and "\\cup" not in t and "\\cap" not in t:
        return "La diferencia quita del primero lo que está en el segundo."
    return "Con lo anterior, operamos en la recta numérica."


def _explicar_extremo(m: re.Match) -> str:
    maximo = m.group(1) == "max"
    if "mathbb" not in m.group(0):
        return ("El mayor valor es el extremo derecho, porque está incluido." if maximo
                else "El menor valor es el extremo izquierdo, porque está incluido.")
    que = {"+": " positivo", "-": " negativo"}.get(m.group(2) or "", "")
    return (f"El mayor entero{que} del intervalo: si el extremo está abierto, no se toma." if maximo
            else f"El menor entero{que} del intervalo: si el extremo está abierto, no se toma.")


# ── Para el banco ────────────────────────────────────────────────────────────

def aceptable(c: Intervalo, d: Intervalo) -> bool:
    """Misma clase y forma de resultado (un intervalo sigue siendo un intervalo),
    no vacío, extremos enteros si los del libro lo son."""
    if clase(c) != clase(d) or c.tipo != d.tipo:
        return False
    if c.tipo == "numero":
        return d.valor.is_rational and (not c.valor.is_integer or d.valor.is_integer) and abs(d.valor) <= 400
    if d.valor == sp.S.EmptySet or type(c.valor) is not type(d.valor):
        return False
    if isinstance(c.valor, sp.Union) and len(c.valor.args) != len(d.valor.args):
        return False
    def extremos(s):
        partes = s.args if isinstance(s, sp.Union) else (s,)
        return [v for p in partes if isinstance(p, sp.Interval) for v in (p.start, p.end) if v not in (sp.oo, -sp.oo)]
    if all(v.is_integer for v in extremos(c.valor)) and not all(v.is_integer for v in extremos(d.valor)):
        return False
    return all(abs(v) <= 400 for v in extremos(d.valor))


def ajustar_formula(texto: str, variables: dict, rellenar) -> str | None:
    """Fórmula de una plantilla numérica: c₀ + Σ cᵢ·hueco que reproduce TODAS las
    combinaciones (la respuesta de estos ejercicios es lineal en los extremos)."""
    nombres = list(variables)
    combinaciones = list(itertools.product(*variables.values()))
    if len(combinaciones) < len(nombres) + 1:
        return None
    valores = []
    for comb in combinaciones:
        try:
            c = analizar_intervalo(rellenar(texto, dict(zip(nombres, comb))))
        except ErrorVerificacion:
            return None
        if c.tipo != "numero":
            return None
        valores.append(c.valor)
    simbolos = sp.symbols(f"k0:{len(nombres) + 1}")
    ecuaciones = [simbolos[0] + sum(s * v for s, v in zip(simbolos[1:], comb)) - val
                  for comb, val in zip(combinaciones, valores)]
    sol = sp.solve(ecuaciones, simbolos, dict=True)
    if len(sol) != 1 or len(sol[0]) != len(simbolos):
        return None
    k = [sol[0][s] for s in simbolos]
    if not all(v.is_rational for v in k):
        return None
    terminos = []
    for coef, n in zip(k[1:], nombres):
        if coef == 0:
            continue
        cuerpo = "{" + n + "}"
        terminos.append((coef, cuerpo))
    if not terminos:
        return None
    formula = ""
    terminos.sort(key=lambda t: bool(t[0] < 0))  # «{c} - {a}», no «- {a} + {c}»
    for coef, cuerpo in terminos:
        signo = "-" if coef < 0 else "+"
        mag = abs(coef)
        parte = cuerpo if mag == 1 else f"{sp.latex(mag)} {cuerpo}"
        formula += (f"{'- ' if signo == '-' else ''}{parte}" if not formula else f" {signo} {parte}")
    if k[0] != 0:
        formula += f" {'+' if k[0] > 0 else '-'} {sp.latex(abs(k[0]))}"
    return formula


def voz_paso(formula: str, c: Intervalo, voz_katex) -> str:
    """Un paso dicho en palabras: «equis pertenece al intervalo…», «A unión B es…»."""
    frases = []
    for p in formula.split(";\\ "):
        if _tiene_in(p):
            izq, der = _partir_in(p)
            try:
                s = _conjunto_pieza(der, c)
                frases.append(f"{voz_katex(_sin_par(izq))} pertenece a {voz_conjunto(s, voz_katex)}".replace(" a el ", " al "))
                continue
            except ErrorVerificacion:
                pass
        miembros = re.split(r"(?<![<>\\])=", p)
        if len(miembros) >= 2 and re.search(r"\\cup|\\cap|\\langle|\\rangle|\[|\]|[A-Z]", miembros[0] + miembros[-1]):
            try:
                s = _conjunto_pieza(miembros[-1], c)
                izq = (miembros[0].replace("\\cup", " unión ").replace("\\cap", " intersección ")
                       .replace("-", " menos ").replace("(", " ").replace(")", " "))
                frases.append(f"{re.sub(r'\s+', ' ', izq).strip()} es {voz_conjunto(s, voz_katex)}")
                continue
            except ErrorVerificacion:
                pass
        if _RE_OPT.search(p):
            miembros = re.split(r"(?<![<>\\])=", p)
            frases.append(f"{_voz_pedido(miembros[0].strip(), voz_katex)} es {voz_katex(miembros[-1].strip())}")
            continue
        frases.append(voz_katex(p).rstrip(", "))
    return " y ".join(frases)


def voz_resultado(c: Intervalo, voz_katex) -> str:
    return voz_conjunto(c.valor, voz_katex) if isinstance(c.valor, sp.Set) else voz_katex(sp.latex(c.valor))


def que_se_hace(c: Intervalo) -> str:
    return {"desigualdad": "expresar esta desigualdad como intervalo", "operacion": "operar con estos intervalos",
            "valores": "hallar el intervalo de la expresión", "letras": "identificar los extremos y calcular",
            "extremo": "hallar el valor que se pide"}[clase(c)]


# ── Métodos: la definición de cada tipo de intervalo ─────────────────────────

def regla_de_definicion(katex: str | None) -> str | None:
    """«\\langle a; b \\rangle = \\{x \\in \\mathbb{R} / a < x < b\\}» → «a < x < b \\implies x \\in \\langle a; b\\rangle»."""
    if not katex:
        return None
    katex = re.sub(r"\\lbrace\s*", "\\{", re.sub(r"\s*\\rbrace", "\\}", katex))
    katex = re.sub(r"\\(?:left|right)\s*(?=\\[{}])", "", katex)
    if "\\{" not in katex:
        return None
    m = re.match(r"^(.*?)=\s*\\\{\s*x\s*\\in\s*\\mathbb\{R\}\s*(?:/|\\mid|\|)\s*(.*?)\s*\\\}\s*$", katex.strip())
    if not m:
        return None
    intervalo = canonico(m.group(1))
    condicion = m.group(2).strip()
    if _tiene_in(intervalo) or not re.search(r"<|>|\\le|\\ge", condicion):
        return None
    return f"{condicion} \\implies x \\in {intervalo}"


def forma_de_regla(regla: str) -> tuple:
    intervalo = _partir_in(regla)[1]
    izq = "abierto" if intervalo.strip().startswith("\\langle") else "cerrado"
    der = "abierto" if intervalo.strip().endswith("\\rangle") else "cerrado"
    return ("-inf" in intervalo.replace("\\infty", "inf").replace(" ", ""), "+inf" in intervalo.replace("\\infty", "inf").replace(" ", ""), izq, der)


def forma_de_conjunto(s) -> tuple | None:
    if not isinstance(s, sp.Interval):
        return None
    return (s.start == -sp.oo, s.end == sp.oo, "abierto" if s.left_open else "cerrado",
            "abierto" if s.right_open else "cerrado")


def ejemplo_de_forma(forma: tuple) -> str | None:
    """Un ejemplo con números del sistema para un tipo de intervalo sin ejercicio en el capítulo."""
    menos, mas, izq, der = forma
    op_izq = "<" if izq == "abierto" else "\\le"
    op_der = "<" if der == "abierto" else "\\le"
    if menos and mas:
        return None
    if menos:
        return f"x {op_der} 4"
    if mas:
        return f"x {'>' if izq == 'abierto' else '\\ge'} -1"
    return f"-3 {op_izq} x {op_der} 2"


class _Ejemplo:
    """Ejemplo de un método: la desigualdad y su intervalo (sin pasar por el banco)."""
    def __init__(self, katex: str, c: Intervalo):
        self.katex, self.valor, self.respuesta = katex, c.valor, formatear(c.valor)


def item_desigualdad(katex: str) -> _Ejemplo:
    return _Ejemplo(katex, analizar_intervalo(katex))
