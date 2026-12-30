"""Capítulo «Funciones I: Relaciones» (producto cartesiano, relaciones, pares).

La lectura del libro casi nunca trae algo que el armador general pueda
calcular: los resultados son listas de pares, diagramas sagitales y
cartesianos, y alternativas. Por eso, cuando el capítulo trata de producto
cartesiano o relaciones, este módulo arma el capítulo a partir de sus
definiciones (como los capítulos de teoría, decisión del cliente del
2026-12-21):

- **Métodos**: producto cartesiano, relación de A en B e igualdad de pares
  ordenados, cada uno con un ejemplo que se comprueba paso a paso.
- **Procedimientos** («Ahora tú»): con la estructura de los ejercicios
  resueltos del libro. El primero usa los conjuntos del libro si la lectura
  los trae; los demás son del sistema.
- **Ejercicios**: propios del sistema en tres niveles (cardinal del producto,
  relaciones con una regla, igualdad de pares, producto con letras) y tres
  plantillas, una con {a}, {b} y {c}. Ningún enunciado del libro se copia.

Todo se verifica con `verificador.relaciones` (y SymPy) antes de entrar al
paquete; lo que no se verifica no entra.
"""
from __future__ import annotations

import re
from typing import Any

import sympy as sp

from verificador import relaciones as VR
from verificador.base import ErrorVerificacion
from verificador.verificar import verificar_cadena, verificar_ejercicio

from . import algebra as AL

NIVELES = ("Básico", "Intermedio", "Avanzado")
_RE_TEMA = re.compile(r"relaci[oó]n(es)?\b|producto\s+cartesiano|pares?\s+ordenados?", re.I)
_RE_CONJUNTO_LIBRO = re.compile(r"(?<![A-Za-z\\])([A-Z])\s*=\s*\\?\{\s*(-?\d+(?:\s*[;,]\s*-?\d+){1,4})\s*\\?\}")

PROPIO = ("Ejercicio propio del sistema, derivado de las definiciones del capítulo (producto cartesiano, "
          "relación e igualdad de pares): el libro sólo sirvió de molde")

PISTAS = {
    "producto": ["Cuenta los elementos de cada conjunto.",
                 "Cada elemento del primer conjunto forma un par con cada elemento del segundo.",
                 "Multiplica el número de elementos del primer conjunto por el del segundo."],
    "comprension": ["Primero escribe cada conjunto por extensión, elemento por elemento.",
                    "Cada elemento del primer conjunto forma un par con cada elemento del segundo.",
                    "Multiplica el número de elementos del primer conjunto por el del segundo."],
    "relacion": ["Escribe todos los pares del producto cartesiano.",
                 "Quédate sólo con los pares que cumplen la regla de correspondencia.",
                 "Cuenta cuántos pares quedaron."],
    "igualdad": ["Dos pares ordenados son iguales si sus primeras componentes son iguales y sus segundas también.",
                 "Iguala componente con componente y despeja cada letra.",
                 "Reemplaza los valores que hallaste en lo que te piden."],
    "letras": ["Las primeras componentes forman el primer conjunto y las segundas, el segundo.",
               "En el producto cartesiano aparecen todos los pares posibles, cada uno una sola vez.",
               "Busca qué pares faltan: ésos te dan el valor de cada letra."],
}

# Ejercicios propios (ninguno es del libro). Clase → pistas; se verifican al armar.
EJERCICIOS: tuple[tuple[str, str, str], ...] = (
    ("Básico", "producto", r"A=\{2;4;6;8\};\ B=\{1;3;5\};\ n(A \times B)"),
    ("Básico", "comprension", r"A=\{x \in \mathbb{N} / 2<x<6\};\ B=\{x \in \mathbb{N} / 1 \le x \le 2\};\ n(A \times B)"),
    ("Básico", "igualdad", r"(x;\ 4)=(7;\ y);\ x+y"),
    ("Intermedio", "relacion", r"A=\{1;2;3;4\};\ B=\{3;5;7\};\ R=\{(x;y) \in A \times B / x+y<8\};\ n(R)"),
    ("Intermedio", "relacion", r"A=\{2;3;5\};\ B=\{1;4;6\};\ R=\{(x;y) \in A \times B / y>x\};\ n(R)"),
    ("Intermedio", "igualdad", r"(2x;\ y-3)=(10;\ 4);\ x y"),
    ("Avanzado", "relacion", r"A=\{1;2;3;4\};\ B=\{1;4;8;9\};\ R=\{(x;y) \in A \times B / y=x^{2}\};\ n(R)"),
    ("Avanzado", "relacion", r"A=\{x \in \mathbb{N} / 3 \le x \le 7\};\ B=\{x \in \mathbb{N} / 2<x<6\};\ "
                             r"R=\{(x;y) \in A \times B / x+y=9\};\ n(R)"),
    ("Avanzado", "letras", r"A \times B=\{(2;4), (5;4), (2;a), (5;9), (7;b), (7;9)\};\ a+b"),
)

PLANTILLAS: tuple[tuple[str, str, str, dict, str], ...] = (
    ("Básico", "producto", r"n(A)={a};\ n(B)={b};\ n(A \times B)", {"a": [2, 3, 4, 5], "b": [3, 4, 6]}, "{a}*{b}"),
    ("Intermedio", "igualdad", r"(x-{a};\ y+{b})=(4;\ 9);\ x y", {"a": [1, 2, 3], "b": [1, 2, 5]},
     "({a}+4)*(9-{b})"),
    ("Avanzado", "igualdad", r"(2x+{a};\ {b})=({c};\ y-3);\ x+y", {"a": [1, 3, 5], "b": [2, 4, 6], "c": [9, 11, 13]},
     "({c}-{a})/2+{b}+3"),
)


def es_capitulo(bloques: list, tema: str | None = None) -> bool:
    """¿El capítulo trata de producto cartesiano o relaciones? Se mira el título
    (o el tema), y si no, que el texto defina el producto cartesiano."""
    titulos = " ".join([tema or ""] + [b.texto or "" for b in bloques if b.tipo in ("titulo", "subtitulo")])
    if _RE_TEMA.search(titulos) and not re.search(r"\bfactoriz|ecuaci|inecuaci|sistema", titulos, re.I):
        return True
    return any(re.search(r"producto\s+cartesiano", (b.texto or "") + " " + (b.katex or ""), re.I)
               and b.tipo in ("definicion", "regla", "titulo", "subtitulo") for b in bloques)


# ── Lectura en voz alta ─────────────────────────────────────────────────────

_OPS_VOZ = {"<": "menor que", ">": "mayor que", "≤": "menor o igual que", "≥": "mayor o igual que",
            "=": "igual a", "≠": "distinto de"}


def _voz_expr(t: str) -> str:
    t = re.sub(r"(?<=[a-z0-9}])\s+(?=[a-z])", r" \\cdot ", t.strip())
    return AL.voz_katex(t)


def _voz_condicion(cond: str) -> str:
    partes = []
    for parte in VR._RE_Y.split(cond):
        ops = [VR._normalizar_op(o) for o in VR._RE_COMPARADOR.findall(parte)]
        lados = VR._RE_COMPARADOR.split(parte)
        trozos = [_voz_expr(lados[0])]
        for op, lado in zip(ops, lados[1:]):
            trozos += [_OPS_VOZ[op], _voz_expr(lado)]
        partes.append(" ".join(trozos))
    return " y ".join(partes)


def _y(elementos: list[str]) -> str:
    return elementos[0] if len(elementos) == 1 else ", ".join(elementos[:-1]) + " y " + elementos[-1]


def _voz_elemento(e: str) -> str:
    return e if re.fullmatch(r"-?\d+|[A-Za-z]", e.strip()) else _voz_expr(e)


def _voz_pieza(pieza: str) -> str:
    m = VR._RE_CARDINAL_DATO.match(pieza)
    if m:
        return f"{m.group(1)} tiene {m.group(2)} elementos"
    m = VR._RE_PRODUCTO.match(pieza)
    if m:
        return f"{m.group(1)} por {m.group(2)} es el conjunto de pares de la pizarra"
    m = VR._RE_CONJUNTO.match(pieza)
    if m:
        cuerpo = m.group(3).strip()
        r = VR._RE_RELACION.match(cuerpo)
        if r:
            vx, vy, a, b, cond = r.groups()
            return (f"{m.group(1)} es la relación de {a} en {b} formada por los pares {_voz_expr(vx)}, {_voz_expr(vy)} "
                    f"que cumplen que {_voz_condicion(cond)}")
        c = VR._RE_COMPRENSION.match(cuerpo)
        if c:
            dominio = "números naturales" if c.group(2) == "N" else "números enteros"
            return f"{m.group(1)} es el conjunto de los {dominio} {_voz_expr(c.group(1))} tales que {_voz_condicion(c.group(3))}"
        return f"{m.group(1)} es el conjunto formado por {_y([_voz_elemento(e) for e in VR.partir(cuerpo, ';,')])}"
    pares = VR._igualdad_de_pares(pieza)
    if pares:
        (a1, a2), (b1, b2) = pares
        return (f"el par {_voz_expr(a1)}, {_voz_expr(a2)} es igual al par {_voz_expr(b1)}, {_voz_expr(b2)}")
    return _voz_expr(pieza)


def _voz_pedido(pedido: str) -> str:
    m = VR._RE_CARDINAL.match(pedido)
    if m:
        if m.group(2):
            return f"¿cuántos pares tiene {m.group(1)} por {m.group(2)}?"
        return f"¿cuántos pares tiene {m.group(1)}?" if m.group(1).startswith("R") else \
            f"¿cuántos elementos tiene {m.group(1)}?"
    return f"calcula {_voz_expr(pedido)}."


def voz(enunciado: str) -> str:
    """«Si A es el conjunto formado por 1, 3 y 5, y B …, ¿cuántos pares tiene A por B?»"""
    piezas = VR.partir(VR._limpio(enunciado))
    datos = [_voz_pieza(p) for p in piezas[:-1]]
    texto = "Si " + (", y ".join(datos)) + ", " + _voz_pedido(piezas[-1])
    return texto[0].upper() + texto[1:]


# ── Fórmulas ────────────────────────────────────────────────────────────────


def _el(e: sp.Expr) -> str:
    return sp.latex(e)


def _lista(elementos) -> str:
    return "\\{" + ";".join(_el(e) for e in elementos) + "\\}"


def _lista_pares(pares) -> str:
    return "\\{" + ", ".join(f"({_el(a)};{_el(b)})" for a, b in pares) + "\\}"


def _verificada(enunciado: str, pasos: list[str]) -> bool:
    return verificar_cadena(" \\implies ".join([enunciado] + pasos)).ok


def _respuesta(enunciado: str) -> str | None:
    try:
        return VR.formatear(VR.analizar_relacional(enunciado))
    except ErrorVerificacion:
        return None


def _paso(orden: int, titulo: str, formula: str, voz_paso: str) -> dict:
    return {"orden": orden, "titulo": titulo, "formula_katex": formula, "locucion_avatar": voz_paso}


def _reemplazar(pedido: str, solucion: dict) -> str:
    """«a b» con a = 8, b = 1 → «8 \\cdot 1»; los negativos y fracciones van entre paréntesis."""
    t = re.sub(r"(?<=[a-z0-9}])\s+(?=[a-z])", r" \\cdot ", pedido.strip())
    t = re.sub(r"(?<=\d)(?=[a-z])", r" \\cdot ", t)
    for letra, valor in solucion.items():
        texto = _el(valor) if valor.is_integer and valor >= 0 else f"({_el(valor)})"
        t = re.sub(rf"(?<![A-Za-z\\]){letra}(?![A-Za-z])", lambda _: texto, t)
    return t


def voz_resultado(enunciado: str, respuesta: str) -> str:
    """«A por B tiene 6 pares», «equis más ye vale 8»."""
    pedido = VR.partir(VR._limpio(enunciado))[-1]
    m = VR._RE_CARDINAL.match(pedido)
    if m:
        if m.group(2):
            return f"{m.group(1)} por {m.group(2)} tiene {respuesta} pares"
        return f"{m.group(1)} tiene {respuesta} " + ("pares" if m.group(1).startswith("R") else "elementos")
    return f"{_voz_expr(pedido)} vale {respuesta}"


def _pasos_producto(enunciado: str) -> list[tuple[str, str, str]] | None:
    """Producto cartesiano con conjuntos explícitos: pares (si son pocos) y cardinal."""
    c = VR.analizar_relacional(enunciado)
    nombres = list(c.conjuntos)
    if len(nombres) < 2:
        return None
    a, b = nombres[0], nombres[1]
    pasos = []
    for nombre, cuerpo in ((a, None), (b, None)):
        if re.search(rf"{nombre}=\\{{[a-z] \\in", VR._limpio(enunciado)):
            pasos.append((f"Escribimos {nombre} por extensión", f"{nombre}={_lista(c.conjuntos[nombre])}",
                          f"Escribimos {nombre} por extensión: sus elementos son "
                          f"{_y([_voz_elemento(_el(e)) for e in c.conjuntos[nombre]])}."))
    na, nb = len(c.conjuntos[a]), len(c.conjuntos[b])
    if na * nb <= 12:
        pares = VR._producto(c.conjuntos[a], c.conjuntos[b])
        pasos.append(("Formamos los pares", f"{a} \\times {b}={_lista_pares(pares)}",
                      f"Formamos los pares: cada elemento de {a} con cada elemento de {b}. "
                      "Nos queda lo que ves en la pizarra."))
    pasos.append(("Contamos los pares", f"n({a} \\times {b}) = {na} \\cdot {nb} = {na * nb}",
                  f"Contamos: {na} por {nb} da {na * nb} pares."))
    return pasos


def _pasos_relacion(enunciado: str) -> list[tuple[str, str, str]] | None:
    c = VR.analizar_relacional(enunciado)
    if not c.relaciones:
        return None
    nombre, pares = next(iter(c.relaciones.items()))
    r = VR._RE_RELACION.match(VR._RE_CONJUNTO.match(next(
        p for p in VR.partir(VR._limpio(enunciado)) if VR._clase(p) == "relacion")).group(3).strip())
    a, b = r.group(3), r.group(4)
    pasos = []
    for conjunto in (a, b):
        if re.search(rf"{conjunto}=\\{{[a-z] \\in", VR._limpio(enunciado)):
            pasos.append((f"Escribimos {conjunto} por extensión", f"{conjunto}={_lista(c.conjuntos[conjunto])}",
                          f"Escribimos {conjunto} por extensión: sus elementos son "
                          f"{_y([_voz_elemento(_el(e)) for e in c.conjuntos[conjunto]])}."))
    total = len(c.conjuntos[a]) * len(c.conjuntos[b])
    if total <= 12:
        pasos.append(("Formamos los pares", f"{a} \\times {b}={_lista_pares(VR._producto(c.conjuntos[a], c.conjuntos[b]))}",
                      f"Formamos todos los pares de {a} por {b}. Nos queda lo que ves en la pizarra."))
    pasos.append(("Elegimos los que cumplen la regla", f"{nombre}={_lista_pares(pares)}",
                  f"Nos quedamos sólo con los pares que cumplen que {_voz_condicion(r.group(5))}."))
    pasos.append(("Contamos", f"n({nombre}) = {len(pares)}", f"Contamos: la relación tiene {len(pares)} pares."))
    return pasos


def _pasos_igualdad(enunciado: str) -> list[tuple[str, str, str]] | None:
    c = VR.analizar_relacional(enunciado)
    pieza = next((p for p in VR.partir(VR._limpio(enunciado)) if VR._clase(p) == "igualdad_pares"), None)
    if pieza is None or not c.solucion:
        return None
    (a1, a2), (b1, b2) = VR._igualdad_de_pares(pieza)
    pasos = [("Igualamos las primeras componentes", f"{a1.strip()}={b1.strip()}",
              f"Igualamos las primeras componentes: {_voz_expr(a1)} igual a {_voz_expr(b1)}."),
             ("Igualamos las segundas componentes", f"{a2.strip()}={b2.strip()}",
              f"Igualamos las segundas componentes: {_voz_expr(a2)} igual a {_voz_expr(b2)}.")]
    for letra in c.incognitas:
        v = c.solucion[letra]
        pasos.append((f"Despejamos {letra}", f"{letra}={_el(v)}", f"Despejamos: {_voz_expr(str(letra))} vale {_voz_elemento(_el(v))}."))
    pedido = c.pedido_texto
    con_numeros = _reemplazar(pedido, c.solucion)
    pasos.append(("Calculamos lo que se pide", f"{pedido} = {con_numeros} = {_el(c.valor)}",
                  f"Reemplazamos: {_voz_expr(pedido)} vale {_voz_elemento(_el(c.valor))}."))
    return pasos


def _pasos_letras(enunciado: str) -> list[tuple[str, str, str]] | None:
    c = VR.analizar_relacional(enunciado)
    if not c.solucion or not c.productos:
        return None
    clave, pares = next(iter(c.productos.items()))
    a, b = clave.split("×")
    primeras = sorted({p[0] for p in pares if not p[0].free_symbols}, key=sp.default_sort_key)
    segundas = sorted({p[1] for p in pares if not p[1].free_symbols}, key=sp.default_sort_key)
    pasos = [(f"Hallamos {a}", f"{a}={_lista(primeras)}",
              f"Las primeras componentes forman {a}: {_y([_voz_elemento(_el(e)) for e in primeras])}."),
             (f"Hallamos {b}", f"{b}={_lista(segundas)}",
              f"Las segundas componentes forman {b}: {_y([_voz_elemento(_el(e)) for e in segundas])}.")]
    for letra in c.incognitas:
        v = c.solucion[letra]
        pasos.append((f"Hallamos {letra}", f"{letra}={_el(v)}",
                      f"Falta un par para completar {a} por {b}: por eso {_voz_expr(str(letra))} vale {_voz_elemento(_el(v))}."))
    pedido = c.pedido_texto
    con_numeros = _reemplazar(pedido, c.solucion)
    pasos.append(("Calculamos lo que se pide", f"{pedido} = {con_numeros} = {_el(c.valor)}",
                  f"Reemplazamos: {_voz_expr(pedido)} vale {_voz_elemento(_el(c.valor))}."))
    return pasos


def _pasos(clase: str, enunciado: str) -> list[tuple[str, str, str]] | None:
    try:
        return {"producto": _pasos_producto, "comprension": _pasos_producto, "relacion": _pasos_relacion,
                "igualdad": _pasos_igualdad, "letras": _pasos_letras}[clase](enunciado)
    except (ErrorVerificacion, StopIteration, KeyError, AttributeError):
        return None


# ── Del libro ───────────────────────────────────────────────────────────────


def conjuntos_del_libro(bloques: list) -> tuple[tuple[int, ...], tuple[int, ...], int] | None:
    """Los dos primeros conjuntos numéricos por extensión que trae la lectura (y su página)."""
    for b in bloques:
        vistos: dict[str, tuple[int, ...]] = {}
        for nombre, cuerpo in _RE_CONJUNTO_LIBRO.findall(AL_texto(b)):
            elementos = tuple(dict.fromkeys(int(e) for e in re.split(r"\s*[;,]\s*", cuerpo.strip())))
            if nombre not in vistos and 2 <= len(elementos) <= 5:
                vistos[nombre] = elementos
            if len(vistos) == 2:
                a, c = list(vistos.values())
                if len(a) * len(c) <= 12:
                    return a, c, b.pagina
                break
    return None


def AL_texto(b: Any) -> str:
    from .rescate import unicode_a_katex

    return unicode_a_katex(f"{b.katex or ''} {b.texto or ''}")


def _pagina_tema(bloques: list) -> int:
    for b in bloques:
        if re.search(r"producto\s+cartesiano|relaci[oó]n", (b.texto or ""), re.I):
            return b.pagina
    return bloques[0].pagina if bloques else 0


# ── Armado ──────────────────────────────────────────────────────────────────


def _metodo(orden: int, titulo: str, explicacion: str, formula: str, ejemplo: str, voz_ejemplo: str,
            pagina: int) -> dict:
    return {
        "orden": orden,
        "titulo": titulo,
        "explicacion_avatar": explicacion,
        "formula_katex": formula,
        "ejemplo_katex": ejemplo,
        "locucion_avatar": voz_ejemplo,
        "grafico_svg": None,
        "revision_humana": {"pendiente": True, "motivos": [
            f"Método escrito a partir de la definición del libro (pág. {pagina}); la fórmula y el ejemplo los "
            "comprobó el sistema: revisa la explicación."]},
    }


def _cadena_metodo(enunciado: str, clase: str) -> str | None:
    pasos = _pasos(clase, enunciado)
    if not pasos:
        return None
    formulas = [f for _, f, _ in pasos]
    if clase in ("producto", "comprension", "relacion"):
        formulas = [f for f in formulas if not re.match(r"^[A-Z]=\\\{[^()]*\\\}$", f)][-2:]  # sin «A = {…}»
    elif clase == "igualdad":
        formulas = formulas[:2] + formulas[-1:]  # las dos ecuaciones y lo pedido
    if not _verificada(enunciado, formulas):
        return None
    return " \\implies ".join([enunciado] + formulas)


def metodos(bloques: list) -> list[dict]:
    pagina = _pagina_tema(bloques)
    salida = []
    libro = conjuntos_del_libro(bloques)
    a, b = (libro[0], libro[1]) if libro else ((2, 4, 6), (1, 3))
    definiciones = [
        ("Producto cartesiano", "producto",
         "El producto cartesiano de A y B, que se escribe A por B, es el conjunto de todos los pares ordenados "
         "cuya primera componente es de A y cuya segunda componente es de B. Por eso tiene tantos pares como el "
         "número de elementos de A multiplicado por el de B.",
         f"A={_lista(map(sp.Integer, a))};\\ B={_lista(map(sp.Integer, b))};\\ n(A \\times B)",
         r"A=\{4;6;8\};\ B=\{1;2\};\ n(A \times B)"),
        ("Relación de A en B", "relacion",
         "Una relación R de A en B es un subconjunto del producto cartesiano A por B. Se forma con los pares que "
         "cumplen una regla de correspondencia, y se escribe R de A en B.",
         r"A=\{2;3;5\};\ B=\{1;4\};\ R=\{(x;y) \in A \times B / x+y \le 6\};\ n(R)",
         r"A=\{2;4\};\ B=\{1;3;5\};\ R=\{(x;y) \in A \times B / y>x\};\ n(R)"),
        ("Igualdad de pares ordenados", "igualdad",
         "Dos pares ordenados son iguales cuando sus primeras componentes son iguales y sus segundas componentes "
         "también lo son. Así, de una igualdad de pares salen dos ecuaciones.",
         r"(a+b;\ 7)=(9;\ a-b);\ a b",
         r"(x+1;\ 5)=(4;\ y);\ x+y"),
    ]
    for titulo, clase, explicacion, enunciado, ejemplo in definiciones:
        formula = _cadena_metodo(enunciado, clase)
        cadena_ejemplo = _cadena_metodo(ejemplo, clase)
        respuesta = _respuesta(ejemplo)
        if formula is None or cadena_ejemplo is None or respuesta is None:
            continue
        piezas = VR.partir(VR._limpio(ejemplo))
        datos = ", y ".join(_voz_pieza(x) for x in piezas[:-1])
        salida.append(_metodo(len(salida) + 1, titulo, explicacion, formula, cadena_ejemplo,
                              f"Por ejemplo, si {datos}, entonces {voz_resultado(ejemplo, respuesta)}.", pagina))
    return salida


def _procedimiento(orden: int, titulo: str, nivel: str, capacidad: str, enunciado: str, clase: str,
                   ahora: str, motivo: str) -> dict | None:
    pasos = _pasos(clase, enunciado)
    respuesta_ahora = _respuesta(ahora)
    if not pasos or respuesta_ahora is None or not _verificada(enunciado, [f for _, f, _ in pasos]):
        return None
    return {
        "orden": orden,
        "titulo": titulo,
        "dificultad": nivel,
        "capacidad_asociada": capacidad,
        "enunciado_katex": enunciado,
        "grafico_svg": None,
        "introduccion_avatar": f"Vamos a resolverlo paso a paso. {voz(enunciado)}",
        "pasos": [_paso(k, t, f, v) for k, (t, f, v) in enumerate(pasos, start=1)],
        "ahora_tu": {"enunciado_katex": ahora, "respuesta_correcta": respuesta_ahora, "pista": PISTAS[clase][1]},
        "revision_humana": {"pendiente": True, "motivos": [motivo]},
    }


def procedimientos(bloques: list, capacidad: str) -> list[dict]:
    libro = conjuntos_del_libro(bloques)
    if libro:
        a, b, pagina = libro
        primero = (f"A={_lista(map(sp.Integer, a))};\\ B={_lista(map(sp.Integer, b))};\\ n(A \\times B)",
                   f"Con los conjuntos del libro (pág. {pagina}); los pasos los escribió el sistema: revísalos.")
    else:
        primero = (r"A=\{2;4;6\};\ B=\{1;3\};\ n(A \times B)",
                   "Pasos escritos por el sistema con la definición del libro: revísalos.")
    sistema = "Pasos escritos por el sistema con la estructura de los ejercicios resueltos del libro: revísalos."
    lista = [
        ("Formar el producto cartesiano", "Básico", primero[0], "producto",
         r"A=\{2;6\};\ B=\{1;5;7\};\ n(A \times B)", primero[1]),
        ("Hallar una relación con su regla", "Intermedio",
         r"A=\{1;2;4\};\ B=\{2;5\};\ R=\{(x;y) \in A \times B / x+y \le 6\};\ n(R)", "relacion",
         r"A=\{1;2;4\};\ B=\{2;3\};\ R=\{(x;y) \in A \times B / x+y \le 5\};\ n(R)", sistema),
        ("Relación con conjuntos por comprensión", "Avanzado",
         r"A=\{x \in \mathbb{N} / 5 \le x \le 9\};\ B=\{x \in \mathbb{N} / 1<x<5\};\ R=\{(x;y) \in A \times B / x+y=10\};\ n(R)",
         "relacion",
         r"A=\{x \in \mathbb{N} / 1 \le x \le 4\};\ B=\{x \in \mathbb{N} / 2<x<6\};\ R=\{(x;y) \in A \times B / x+y=7\};\ n(R)",
         sistema),
        ("Usar la igualdad de pares ordenados", "Intermedio", r"(2a-1;\ 9)=(5;\ a+b);\ a b", "igualdad",
         r"(3a;\ 8)=(12;\ a+b);\ a b", sistema),
        ("Hallar las letras de un producto cartesiano", "Avanzado",
         r"A \times B=\{(2;6), (4;6), (8;a), (2;3), (4;b), (8;3)\};\ a b", "letras",
         r"A \times B=\{(4;2), (6;2), (4;a), (6;8), (9;b), (9;8)\};\ a+b", sistema),
    ]
    salida = []
    for titulo, nivel, enunciado, clase, ahora, motivo in lista:
        p = _procedimiento(len(salida) + 1, titulo, nivel, capacidad, enunciado, clase, ahora, motivo)
        if p is not None:
            salida.append(p)
    return salida


def ejercicios(capacidad: str) -> list[dict]:
    salida: list[dict] = []
    filas: list[tuple[str, dict]] = []
    for nivel, clase, enunciado in EJERCICIOS:
        respuesta = _respuesta(enunciado)
        if respuesta is None or not verificar_ejercicio({"enunciado": enunciado, "respuesta": respuesta}).ok:
            continue
        filas.append((nivel, {
            "dificultad": nivel,
            "capacidad_asociada": capacidad,
            "es_plantilla": False,
            "enunciado_katex": enunciado,
            "grafico_svg": None,
            "respuesta_correcta": respuesta,
            "verificado_sympy": True,
            "pistas": list(PISTAS[clase]),
            "formula_katex": enunciado,
            "locucion_avatar": voz(enunciado),
            "revision_humana": {"pendiente": True, "motivos": [PROPIO + "; revisa la clave."]},
        }))
    for nivel, clase, enunciado, variables, formula in PLANTILLAS:
        r = verificar_ejercicio({"es_plantilla": True, "enunciado": enunciado, "formula_respuesta": formula,
                                 "variables": variables})
        if not r.ok:
            continue
        filas.append((nivel, {
            "dificultad": nivel,
            "capacidad_asociada": capacidad,
            "es_plantilla": True,
            "enunciado_katex": enunciado,
            "grafico_svg": None,
            "variables": variables,
            "formula_respuesta": formula,
            "verificado_sympy": True,
            "pistas": list(PISTAS[clase]),
            "formula_katex": enunciado,
            "locucion_avatar": "Resuelve el ejercicio de la pizarra con los números que te tocaron.",
            "revision_humana": {"pendiente": True, "motivos": [
                PROPIO + ": revisa los valores de " + ", ".join("{" + n + "}" for n in variables) + " y la clave."]},
        }))
    filas.sort(key=lambda f: NIVELES.index(f[0]))
    for orden, (_, ej) in enumerate(filas, start=1):
        salida.append({"orden": orden, **ej})
    return salida


def armar(bloques: list, capacidad: str) -> tuple[list[dict], list[dict], list[dict]]:
    return metodos(bloques), procedimientos(bloques, capacidad), ejercicios(capacidad)
