"""Producto cartesiano y relaciones (cap. «Funciones I: Relaciones»).

Un enunciado junta los datos y lo que se pide, separados por «;» de nivel
superior (los «;» dentro de llaves o paréntesis separan elementos):

    A=\\{1;3;5\\};\\ B=\\{2;4\\};\\ n(A \\times B)                         → 6
    A=\\{x \\in \\mathbb{N} / 2<x<6\\};\\ B=\\{1;2\\};\\ n(A \\times B)          → 6
    A=\\{1;2;3\\};\\ B=\\{1;3\\};\\ R=\\{(x;y) \\in A \\times B / x+y \\le 4\\};\\ n(R) → 4
    n(A)=3;\\ n(B)=4;\\ n(A \\times B)                                    → 12
    (2x;\\ y-3)=(10;\\ 4);\\ x y                                          → 35
    A \\times B=\\{(2;6), (4;6), (8;a), (2;3), (4;b), (8;3)\\};\\ a b       → 18

Lo pedido es un cardinal («n(R)», «n(A × B)», «n(A)») o una expresión con las
letras desconocidas: en una igualdad de pares se resuelven las dos ecuaciones
(una sola solución); en un producto cartesiano escrito con letras, las letras
toman los únicos valores con los que la lista es exactamente A × B.

Los conjuntos son finitos y pequeños: por extensión (números o letras sueltas)
o por comprensión con números naturales o enteros acotados por los dos lados.

En una cadena (procedimiento), cada paso puede ser:
- un conjunto por extensión («A=\\{5;6;7\\}», «R=\\{(1;2), (3;2)\\}»,
  «A \\times B=\\{…\\}»), que debe coincidir con el calculado;
- un cardinal encadenado («n(A \\times B) = 3 \\cdot 2 = 6»);
- una igualdad con las letras desconocidas («a+b=9», «a=8», «a b = 8»), que
  debe cumplirse con la solución.
"""
from __future__ import annotations

import itertools
import re
from dataclasses import dataclass

import sympy as sp

from .base import ErrorMatematico, ErrorNoSoportado, ErrorSintaxis, ErrorVerificacion, Limites

MAX_ELEMENTOS = 40       # por conjunto
MAX_PARES = 400          # en un producto cartesiano
MAX_INCOGNITAS = 3
RANGO_COMPRENSION = 60   # |x| ≤ 60 al enumerar un conjunto por comprensión

_RE_ESPACIOS = re.compile(r"\\[,;:! ]|\\ |~")
_RE_CONJUNTO = re.compile(r"^([A-Z])(?:_\{?(\d)\}?)?\s*=\s*\\\{(.*)\\\}$")
_RE_PRODUCTO = re.compile(r"^([A-Z])\s*\\times\s*([A-Z])\s*=\s*\\\{(.*)\\\}$")
_RE_CARDINAL_DATO = re.compile(r"^n\s*\(\s*([A-Z])\s*\)\s*=\s*\(?\s*(\d+)\s*\)?$")
_RE_CARDINAL = re.compile(r"^n\s*\(\s*([A-Z](?:_\{?\d\}?)?)\s*(?:\\times\s*([A-Z]))?\s*\)")
_RE_COMPRENSION = re.compile(r"^([a-z])\s*\\in\s*\\mathbb\{([NZ])\}\s*(?:/|:)\s*(.+)$")
_RE_RELACION = re.compile(r"^\(\s*([a-z])\s*;\s*([a-z])\s*\)\s*\\in\s*([A-Z])\s*\\times\s*([A-Z])\s*(?:/|:)\s*(.+)$")
_RE_COMPARADOR = re.compile(r"\\leq|\\le|\\geq|\\ge|\\neq|\\ne|≤|≥|≠|<|>|=")
_RE_Y = re.compile(r"\\wedge|\\land|∧")
_COMANDOS = frozenset({"in", "times", "mathbb", "wedge", "land", "le", "leq", "ge", "geq", "ne", "neq", "cdot",
                       "frac", "dfrac", "sqrt", "left", "right", "implies"})


class ErrorPasoFalso(ErrorVerificacion):
    codigo = "enunciado_falso"


def _limpio(texto: str) -> str:
    t = _RE_ESPACIOS.sub(" ", texto).replace("\\lbrace", "\\{").replace("\\rbrace", "\\}")
    t = re.sub(r"\\left\s*|\\right\s*", "", t)
    return re.sub(r"\s+", " ", t).strip()


def partir(texto: str, separadores: str = ";") -> list[str]:
    """Separa por los caracteres dados SÓLO fuera de llaves (también `\\{ \\}`) y paréntesis."""
    salida: list[str] = []
    actual: list[str] = []
    nivel = 0
    i = 0
    while i < len(texto):
        if texto.startswith("\\{", i) or texto.startswith("\\}", i):
            nivel += 1 if texto[i + 1] == "{" else -1
            actual.append(texto[i:i + 2])
            i += 2
            continue
        c = texto[i]
        if c in "({[":
            nivel += 1
        elif c in ")}]":
            nivel -= 1
        if c in separadores and nivel == 0:
            salida.append("".join(actual))
            actual = []
        else:
            actual.append(c)
        i += 1
    salida.append("".join(actual))
    return [p.strip() for p in salida if p.strip()]


def _par(texto: str) -> tuple[str, str] | None:
    t = texto.strip()
    if not (t.startswith("(") and t.endswith(")")):
        return None
    interior = t[1:-1]
    nivel = 0
    for c in interior:  # el paréntesis de apertura debe cerrar al final
        nivel += 1 if c in "({[" else -1 if c in ")}]" else 0
        if nivel < 0:
            return None
    partes = partir(interior, ";,")
    return (partes[0], partes[1]) if len(partes) == 2 else None


def _igualdad_de_pares(texto: str) -> tuple[tuple[str, str], tuple[str, str]] | None:
    partes = partir(texto, "=")
    if len(partes) != 2:
        return None
    a, b = _par(partes[0]), _par(partes[1])
    return (a, b) if a and b else None


# ── Reconocimiento rápido (sin lanzar) ──────────────────────────────────────


def _clase(pieza: str) -> str | None:
    if _RE_CARDINAL_DATO.match(pieza):
        return "cardinal"
    if _RE_PRODUCTO.match(pieza):
        return "producto"
    m = _RE_CONJUNTO.match(pieza)
    if m:
        cuerpo = m.group(3).strip()
        if _RE_RELACION.match(cuerpo):
            return "relacion"
        return "pares" if cuerpo.startswith("(") else "conjunto"
    if "=" in pieza and _igualdad_de_pares(pieza):
        return "igualdad_pares"
    return None


def es_relacion(texto: object) -> bool:
    """¿Datos de conjuntos, relaciones o pares y, al final, lo que se pide?"""
    if not isinstance(texto, str) or "\\{" not in texto and "\\lbrace" not in texto and \
            not re.search(r"\)\s*=\s*\(", texto) and not re.match(r"\s*n\s*\(", texto):
        return False
    try:
        piezas = partir(_limpio(texto))
    except Exception:
        return False
    if len(piezas) < 2:
        return False
    clases = [_clase(p) for p in piezas[:-1]]
    if any(c is None for c in clases):
        return False
    pedido = piezas[-1]
    if _clase(pedido) is not None or _RE_COMPARADOR.search(re.sub(r"^n\s*\([^)]*\)", "", pedido)):
        return False
    if _RE_CARDINAL.match(pedido):
        return re.fullmatch(r"n\s*\(\s*[A-Z](?:_\{?\d\}?)?\s*(?:\\times\s*[A-Z])?\s*\)", pedido) is not None
    return any(c in ("igualdad_pares", "producto") for c in clases)


# ── Análisis ────────────────────────────────────────────────────────────────


def _expresion(texto: str, lim: Limites) -> sp.Expr:
    from .normalizar import analizar_expresion

    return analizar_expresion(texto.strip(), lim)


def _elemento(texto: str, lim: Limites) -> sp.Expr:
    t = texto.strip()
    if re.fullmatch(r"[A-Za-z]", t):
        return sp.Symbol(t)
    valor = _expresion(t, lim)
    if valor.free_symbols:
        raise ErrorNoSoportado("los elementos de un conjunto deben ser números o letras sueltas")
    return sp.nsimplify(valor)


def _comparaciones(condicion: str, lim: Limites) -> list[tuple[list[sp.Expr], list[str]]]:
    """«x+y \\le 4 \\wedge x \\ne 2» → [([x+y, 4], ['≤']), ([x, 2], ['≠'])]."""
    salida = []
    for parte in _RE_Y.split(condicion):
        parte = parte.strip()
        if not parte:
            raise ErrorSintaxis("falta una condición en la regla")
        ops = [_normalizar_op(o) for o in _RE_COMPARADOR.findall(parte)]
        lados = _RE_COMPARADOR.split(parte)
        if not ops or any(not l.strip() for l in lados):
            raise ErrorSintaxis("cada condición de la regla debe ser una comparación")
        salida.append(([_expresion(l, lim) for l in lados], ops))
    return salida


def _normalizar_op(op: str) -> str:
    return {"\\le": "≤", "\\leq": "≤", "\\ge": "≥", "\\geq": "≥", "\\ne": "≠", "\\neq": "≠"}.get(op, op)


def _cumple(comparaciones: list, valores: dict) -> bool:
    for lados, ops in comparaciones:
        numeros = [sp.nsimplify(l.subs(valores)) for l in lados]
        for (a, b), op in zip(zip(numeros, numeros[1:]), ops):
            if a.free_symbols or b.free_symbols or not (a.is_real and b.is_real):
                raise ErrorNoSoportado("la regla sólo se puede comprobar con elementos numéricos")
            bien = {"<": a < b, ">": a > b, "≤": a <= b, "≥": a >= b, "=": sp.Eq(a, b), "≠": sp.Ne(a, b)}[op]
            if not bool(bien):
                return False
    return True


def _conjunto(cuerpo: str, lim: Limites) -> tuple:
    cuerpo = cuerpo.strip()
    if not cuerpo:
        return ()
    m = _RE_COMPRENSION.match(cuerpo)
    if m:
        letra, dominio, condicion = m.groups()
        comparaciones = _comparaciones(condicion, lim)
        x = sp.Symbol(letra)
        libres = set().union(*(l.free_symbols for lados, _ in comparaciones for l in lados))
        if libres - {x}:
            raise ErrorNoSoportado("la condición del conjunto sólo puede usar su letra")
        inicio = 0 if dominio == "N" else -RANGO_COMPRENSION
        valores = tuple(sp.Integer(k) for k in range(inicio, RANGO_COMPRENSION + 1)
                        if _cumple(comparaciones, {x: sp.Integer(k)}))
        if valores and (valores[-1] == RANGO_COMPRENSION or (dominio == "Z" and valores[0] == -RANGO_COMPRENSION)):
            raise ErrorNoSoportado("el conjunto por comprensión debe estar acotado por los dos lados")
        if len(valores) > MAX_ELEMENTOS:
            raise ErrorNoSoportado("el conjunto tiene demasiados elementos")
        return valores
    elementos = [_elemento(e, lim) for e in partir(cuerpo, ";,")]
    if len(elementos) > MAX_ELEMENTOS:
        raise ErrorNoSoportado("el conjunto tiene demasiados elementos")
    salida: list[sp.Expr] = []
    for e in elementos:  # un conjunto no repite elementos
        if e not in salida:
            salida.append(e)
    return tuple(salida)


def _pares(cuerpo: str, lim: Limites, letras_permitidas: bool = False) -> list[tuple[sp.Expr, sp.Expr]]:
    salida = []
    for p in partir(cuerpo, ";,"):
        par = _par(p)
        if par is None:
            raise ErrorSintaxis("cada elemento debe ser un par ordenado (a; b)")
        componentes = []
        for c in par:
            c = c.strip()
            if re.fullmatch(r"[A-Za-z]", c):
                componentes.append(sp.Symbol(c))
                continue
            v = _expresion(c, lim)
            if v.free_symbols and not letras_permitidas:
                raise ErrorNoSoportado("los pares deben tener números o letras sueltas")
            componentes.append(sp.nsimplify(v) if not v.free_symbols else v)
        salida.append((componentes[0], componentes[1]))
    if len(salida) > MAX_PARES:
        raise ErrorNoSoportado("demasiados pares")
    return salida


def _producto(a: tuple, b: tuple) -> tuple:
    if len(a) * len(b) > MAX_PARES:
        raise ErrorNoSoportado("el producto cartesiano es demasiado grande")
    return tuple(itertools.product(a, b))


def _iguales(x: sp.Expr, y: sp.Expr) -> bool:
    if x == y:
        return True
    if x.free_symbols or y.free_symbols:
        return False
    return sp.simplify(x - y) == 0


def _mismo_conjunto(a, b) -> bool:
    def contiene(lista, e):
        return any((_iguales(e[0], f[0]) and _iguales(e[1], f[1])) if isinstance(e, tuple) else
                   (not isinstance(f, tuple) and _iguales(e, f)) for f in lista)
    return all(contiene(b, e) for e in a) and all(contiene(a, e) for e in b)


@dataclass(frozen=True)
class Relacional:
    texto: str
    conjuntos: dict            # nombre → tuple de elementos
    cardinales: dict           # nombre → int (también de los conjuntos explícitos)
    relaciones: dict           # nombre → tuple de pares
    productos: dict            # "A×B" → tuple de pares (explícitos)
    incognitas: tuple
    solucion: dict             # letra → valor (vacío si no hay incógnitas)
    pedido_texto: str
    pedido: sp.Expr | None     # la expresión pedida (None si es un cardinal)
    valor: sp.Expr


def _cardinal_de(nombre: str, segundo: str | None, ctx: dict) -> int:
    nombre = re.sub(r"\s+", "", nombre)
    if segundo:
        clave = f"{nombre}×{segundo}"
        if clave in ctx["productos"]:
            return len(ctx["productos"][clave])
        if nombre in ctx["cardinales"] and segundo in ctx["cardinales"]:
            return ctx["cardinales"][nombre] * ctx["cardinales"][segundo]
        raise ErrorSintaxis(f"faltan los datos de {nombre} y {segundo}")
    if nombre in ctx["relaciones"]:
        return len(ctx["relaciones"][nombre])
    if nombre in ctx["cardinales"]:
        return ctx["cardinales"][nombre]
    raise ErrorSintaxis(f"no se definió {nombre}")


def _resolver_producto_con_letras(pares: list, incognitas: list) -> list[dict]:
    """Valores de las letras con los que la lista es exactamente A × B (sin repetir pares)."""
    conocidos = sorted({c for p in pares for c in p if not c.free_symbols}, key=sp.default_sort_key)
    soluciones = []
    for valores in itertools.product(conocidos, repeat=len(incognitas)):
        sustitucion = dict(zip(incognitas, valores))
        lista = [(sp.nsimplify(a.subs(sustitucion)), sp.nsimplify(b.subs(sustitucion))) for a, b in pares]
        if len(set(lista)) != len(lista):
            continue
        primeras = {a for a, _ in lista}
        segundas = {b for _, b in lista}
        if len(primeras) * len(segundas) == len(lista) and set(lista) == set(itertools.product(primeras, segundas)):
            soluciones.append(sustitucion)
    return soluciones


def analizar_relacional(texto: str, limites: Limites | None = None) -> Relacional:
    lim = limites or Limites()
    if not es_relacion(texto):
        raise ErrorSintaxis("no es un ejercicio de producto cartesiano o relaciones")
    piezas = partir(_limpio(texto))
    ctx: dict = {"conjuntos": {}, "cardinales": {}, "relaciones": {}, "productos": {}}
    ecuaciones: list[sp.Expr] = []
    listas_con_letras: list[list] = []
    for pieza in piezas[:-1]:
        clase = _clase(pieza)
        if clase == "cardinal":
            m = _RE_CARDINAL_DATO.match(pieza)
            ctx["cardinales"][m.group(1)] = int(m.group(2))
        elif clase == "conjunto":
            m = _RE_CONJUNTO.match(pieza)
            elementos = _conjunto(m.group(3), lim)
            ctx["conjuntos"][m.group(1)] = elementos
            ctx["cardinales"][m.group(1)] = len(elementos)
        elif clase == "relacion":
            m = _RE_CONJUNTO.match(pieza)
            nombre = m.group(1) + (f"_{m.group(2)}" if m.group(2) else "")
            r = _RE_RELACION.match(m.group(3).strip())
            vx, vy, a, b, condicion = r.groups()
            if a not in ctx["conjuntos"] or b not in ctx["conjuntos"]:
                raise ErrorSintaxis(f"la relación usa {a} y {b}, que deben escribirse antes")
            comparaciones = _comparaciones(condicion, lim)
            libres = set().union(*(l.free_symbols for lados, _ in comparaciones for l in lados))
            if libres - {sp.Symbol(vx), sp.Symbol(vy)}:
                raise ErrorNoSoportado("la regla sólo puede usar las dos letras del par")
            ctx["relaciones"][nombre] = tuple(
                (p, q) for p, q in _producto(ctx["conjuntos"][a], ctx["conjuntos"][b])
                if _cumple(comparaciones, {sp.Symbol(vx): p, sp.Symbol(vy): q}))
        elif clase == "pares":
            m = _RE_CONJUNTO.match(pieza)
            nombre = m.group(1) + (f"_{m.group(2)}" if m.group(2) else "")
            ctx["relaciones"][nombre] = tuple(_pares(m.group(3), lim))
        elif clase == "producto":
            m = _RE_PRODUCTO.match(pieza)
            pares = _pares(m.group(3), lim, letras_permitidas=True)
            if any(c.free_symbols for p in pares for c in p):
                listas_con_letras.append(pares)
                ctx["productos"][f"{m.group(1)}×{m.group(2)}"] = tuple(pares)
            else:
                ctx["productos"][f"{m.group(1)}×{m.group(2)}"] = tuple(pares)
        elif clase == "igualdad_pares":
            (a1, a2), (b1, b2) = _igualdad_de_pares(pieza)
            ecuaciones.extend([_expresion(a1, lim) - _expresion(b1, lim), _expresion(a2, lim) - _expresion(b2, lim)])

    pedido_texto = piezas[-1].strip()
    m = _RE_CARDINAL.match(pedido_texto)
    if m:
        valor = sp.Integer(_cardinal_de(m.group(1), m.group(2), ctx))
        return Relacional(texto, ctx["conjuntos"], ctx["cardinales"], ctx["relaciones"], ctx["productos"],
                          (), {}, pedido_texto, None, valor)

    pedido = _expresion(pedido_texto, lim)
    incognitas = sorted(pedido.free_symbols | set().union(*(e.free_symbols for e in ecuaciones)) |
                        {c for l in listas_con_letras for p in l for s in p for c in s.free_symbols},
                        key=str)
    if not pedido.free_symbols or not pedido.free_symbols <= set(incognitas):
        raise ErrorNoSoportado("lo que se pide debe usar las letras desconocidas")
    if len(incognitas) > MAX_INCOGNITAS:
        raise ErrorNoSoportado("demasiadas letras desconocidas")
    soluciones: list[dict] = []
    if ecuaciones:
        try:
            soluciones = sp.solve(ecuaciones, incognitas, dict=True)
        except (NotImplementedError, ValueError) as e:
            raise ErrorNoSoportado("no se pudieron resolver las igualdades de pares") from e
        soluciones = [s for s in soluciones if set(s) >= set(incognitas)]
    if listas_con_letras:
        if ecuaciones:
            raise ErrorNoSoportado("un ejercicio con letras en A × B no lleva además una igualdad de pares")
        letras = sorted({c for l in listas_con_letras for p in l for s in p for c in s.free_symbols}, key=str)
        soluciones = _resolver_producto_con_letras(listas_con_letras[0], letras)
    if not soluciones:
        raise ErrorMatematico("los datos no tienen solución")
    valores = []
    for s in soluciones:
        v = sp.nsimplify(sp.simplify(pedido.subs(s)))
        if v.free_symbols:
            raise ErrorNoSoportado("los datos no determinan todas las letras de lo que se pide")
        if not any(_iguales(v, w) for w in valores):
            valores.append(v)
    if len(valores) != 1:
        raise ErrorNoSoportado("los datos no determinan un único valor")
    if valores[0].has(sp.I) or not valores[0].is_real:
        raise ErrorMatematico("el valor pedido no es un número real")
    return Relacional(texto, ctx["conjuntos"], ctx["cardinales"], ctx["relaciones"], ctx["productos"],
                      tuple(incognitas), soluciones[0] if len(soluciones) == 1 else {}, pedido_texto, pedido,
                      valores[0])


def formatear(c: Relacional) -> str:
    return sp.latex(c.valor)


def comprobar(enunciado: str, respuesta: object, limites: Limites | None = None) -> tuple[bool, str]:
    lim = limites or Limites()
    c = analizar_relacional(enunciado, lim)
    if not isinstance(respuesta, str):
        raise ErrorSintaxis("la respuesta debe ser un texto")
    t = _limpio(respuesta)
    if "=" in t:
        t = t.rsplit("=", 1)[1]
    dada = _expresion(t, lim)
    if dada.free_symbols:
        raise ErrorSintaxis("la respuesta debe ser un número")
    return _iguales(sp.nsimplify(dada), c.valor), formatear(c)


def validar_notacion(texto: str, plano) -> None:
    """Lista blanca: los comandos de conjuntos se reconocen aquí; cada expresión
    (elementos, lados de la regla, lo pedido) pasa por `plano` (`latex_a_plano`)."""
    for comando in re.findall(r"\\([A-Za-z]+)", texto):
        if comando not in _COMANDOS:
            raise ErrorSintaxis(f"el comando LaTeX '\\{comando}' no está admitido")
    analizar_relacional(texto)
    for pieza in partir(_limpio(texto)):
        for trozo in re.split(r"\\\{|\\\}|\\in|\\times|\\mathbb\{[NZ]\}|\\wedge|\\land|[;,/()=<>]|\\le(?:q)?|\\ge(?:q)?|"
                              r"\\ne(?:q)?|\bn\b", pieza):
            if re.search(r"[0-9a-z\\]", trozo or "") and not re.fullmatch(r"\s*[A-Z]?(?:_\{?\d\}?)?\s*", trozo):
                limpio = re.sub(r"(?<![A-Za-z\\])[A-Z](?:_\{?\d\}?)?(?![A-Za-z])", " ", trozo).strip()
                if limpio and re.search(r"[0-9a-z]", limpio):
                    plano(limpio)


# ── Pasos de un procedimiento ───────────────────────────────────────────────


def _con_solucion(c: Relacional, valor):
    if isinstance(valor, tuple):
        return tuple(_con_solucion(c, v) for v in valor)
    return sp.nsimplify(valor.subs(c.solucion)) if c.solucion and getattr(valor, "free_symbols", None) else valor


def comprobar_paso(c: Relacional, texto: str, limites: Limites | None = None) -> None:
    from .normalizar import analizar_proposicion

    lim = limites or Limites()
    t = _limpio(texto)
    m = _RE_PRODUCTO.match(t)
    if m:
        clave = f"{m.group(1)}×{m.group(2)}"
        if clave in c.productos:
            esperado = tuple(_con_solucion(c, p) for p in c.productos[clave])
        elif m.group(1) in c.conjuntos and m.group(2) in c.conjuntos:
            esperado = _producto(c.conjuntos[m.group(1)], c.conjuntos[m.group(2)])
        else:
            raise ErrorNoSoportado(f"no se conocen los elementos de {m.group(1)} y {m.group(2)}")
        if not _mismo_conjunto(_pares(m.group(3), lim), esperado):
            raise ErrorPasoFalso(f"ése no es el producto {m.group(1)} × {m.group(2)}")
        return
    m = _RE_CONJUNTO.match(t)
    if m:
        nombre = m.group(1) + (f"_{m.group(2)}" if m.group(2) else "")
        cuerpo = m.group(3).strip()
        if cuerpo.startswith("("):
            if nombre not in c.relaciones:
                raise ErrorNoSoportado(f"no se definió la relación {nombre}")
            if not _mismo_conjunto(_pares(cuerpo, lim), c.relaciones[nombre]):
                raise ErrorPasoFalso(f"ésos no son los pares de {nombre}")
            return
        if nombre in c.conjuntos:
            if not _mismo_conjunto(_conjunto(cuerpo, lim), c.conjuntos[nombre]):
                raise ErrorPasoFalso(f"ésos no son los elementos de {nombre}")
            return
        primeras = {p[0] for k, v in c.productos.items() if k.startswith(nombre + "×") for p in v}
        segundas = {p[1] for k, v in c.productos.items() if k.endswith("×" + nombre) for p in v}
        deducido = tuple(_con_solucion(c, e) for e in (primeras or segundas))
        if deducido and not any(e.free_symbols for e in deducido):
            if not _mismo_conjunto(_conjunto(cuerpo, lim), deducido):
                raise ErrorPasoFalso(f"ésos no son los elementos de {nombre}")
            return
        raise ErrorNoSoportado(f"no se conocen los elementos de {nombre}")
    m = _RE_CARDINAL.match(t)
    if m:
        valor = sp.Integer(_cardinal_de(m.group(1), m.group(2),
                                        {"productos": c.productos, "cardinales": c.cardinales,
                                         "relaciones": c.relaciones}))
        miembros = partir(t, "=")
        if len(miembros) < 2:
            raise ErrorSintaxis("el paso debe dar el número de elementos")
        for miembro in miembros[1:]:
            v = _expresion(miembro, lim)
            if v.free_symbols or not _iguales(sp.nsimplify(v), valor):
                raise ErrorPasoFalso("el número de elementos no es ése")
        return
    if not c.incognitas:
        raise ErrorNoSoportado("paso no reconocido")
    prop = analizar_proposicion(t, lim)
    if prop.op != "=":
        raise ErrorNoSoportado("cada paso debe ser una igualdad")
    libres = set().union(*(x.free_symbols for x in prop.terminos))
    if not libres <= set(c.incognitas) or not c.solucion:
        raise ErrorNoSoportado("el paso usa letras que no son del enunciado")
    valores = [sp.nsimplify(sp.simplify(x.subs(c.solucion))) for x in prop.terminos]
    if any(not _iguales(x, y) for x, y in zip(valores, valores[1:])):
        raise ErrorPasoFalso("el paso no se cumple con los datos del enunciado")


def concluye(c: Relacional, texto: str, limites: Limites | None = None) -> bool:
    """¿El último paso da lo pedido («n(R) = 4», «a b = 35»)?"""
    from .normalizar import analizar_proposicion

    lim = limites or Limites()
    t = _limpio(texto)
    try:
        miembros = partir(t, "=")
        if len(miembros) < 2:
            return False
        ultimo = _expresion(miembros[-1], lim)
        if ultimo.free_symbols or not _iguales(sp.nsimplify(ultimo), c.valor):
            return False
        if c.pedido is None:
            return re.sub(r"\s+", "", miembros[0]) == re.sub(r"\s+", "", c.pedido_texto)
        primero = analizar_proposicion(t, lim).terminos[0]
        return sp.simplify(primero - c.pedido) == 0
    except ErrorVerificacion:
        return False
    except Exception:
        return False
