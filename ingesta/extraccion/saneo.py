"""Saneamiento determinista de lo que escribe el modelo: pizarra y voz por separado.

* `sanear_katex`: la fórmula de la PIZARRA. Normaliza Unicode (−, ×, ÷, ·),
  quita delimitadores `$`, el «=» final de los enunciados («-4 + 5 =») y
  `\\left`/`\\right`; escribe el producto implícito tras un signo de colección
  («(6 - 1) 8» → «(6 - 1) \\cdot 8»). Si la expresión es aritmética, la
  reescribe de forma uniforme. Después la comprueba el linter KaTeX (T2).
* `sanear_voz`: el GUION del avatar. Español hablado, sin un solo comando
  LaTeX ni llaves: «÷» → «entre», «-15» → «menos 15», «( ); [ ]; { }» →
  «paréntesis, corchetes y llaves». Si después de sanearlo sigue habiendo
  marcado, devuelve `None` y quien llama lo deja para revisión humana.

Nada de esto inventa matemática: sólo cambia la escritura. Los cálculos los
verifica SymPy en el validador.
"""

from __future__ import annotations

import re

from verificador.base import ErrorVerificacion
from verificador.latex import validar_latex, validar_locucion

from . import aritmetica, sistemas

_UNICODE_KATEX = {
    "−": "-", "–": "-", "—": "-", "×": "\\times ", "÷": "\\div ", "·": "\\cdot ", "≤": "\\le ", "≥": "\\ge ",
    "≠": "\\ne ", "\u00a0": " ",
    # Exponentes en Unicode (capítulos de potenciación): «2³» → «2^{3}».
    "⁰": "^{0}", "¹": "^{1}", "²": "^{2}", "³": "^{3}", "⁴": "^{4}", "⁵": "^{5}", "⁶": "^{6}", "⁷": "^{7}",
    "⁸": "^{8}", "⁹": "^{9}",
}
_RE_PRODUCTO_TRAS_GRUPO = re.compile(r"(\)|\]|\\\})\s*(\d)")
_RE_ESPACIOS = re.compile(r"\s+")


def sanear_katex(texto: str | None) -> str | None:
    """Fórmula limpia para la pizarra, o `None` si no queda nada utilizable."""
    if texto is None:
        return None
    t = texto.strip()
    for origen, destino in _UNICODE_KATEX.items():
        t = t.replace(origen, destino)
    t = t.strip("$").strip()
    t = sistemas.normalizar(t)
    t = t.replace("\\left", "").replace("\\right", "")
    t = re.sub(r"\\mbox\{([^{}]*)\}", r"\\text{\1}", t)
    t = re.sub(r"(=\s*\?*\s*)+$", "", t).strip()  # «-4 + 5 =» → «-4 + 5»
    if not sistemas.es_sistema(t):  # en un sistema, «\\end{cases}» no va seguido de un factor
        t = _RE_PRODUCTO_TRAS_GRUPO.sub(r"\1 \\cdot \2", t)
    t = _RE_ESPACIOS.sub(" ", t).strip()
    if not t:
        return None
    try:
        return aritmetica.a_katex(aritmetica.analizar(t))
    except aritmetica.ExpresionNoAritmetica:
        pass
    try:
        informe = validar_latex(t)
    except ErrorVerificacion:
        return None
    return t if informe.ok else None


# ── Voz ──────────────────────────────────────────────────────────────────────

_FRASES_SIGNOS = (
    (re.compile(r"\(\s*\)\s*[;,]?\s*\[\s*\]\s*[;,]?\s*(?:y\s*)?\{\s*\}"), "paréntesis, corchetes y llaves"),
    (re.compile(r"\(\s*\)\s*,\s*\[\s*\]\s*,\s*\{\s*\}"), "paréntesis, corchetes y llaves"),
    (re.compile(r"\(\s*\)"), "paréntesis"),
    (re.compile(r"\[\s*\]"), "corchetes"),
    (re.compile(r"\\?\{\s*\\?\}"), "llaves"),
)
_COMANDOS_VOZ = {
    "\\times": " por ", "\\cdot": " por ", "\\div": " entre ", "\\le": " menor o igual que ",
    "\\ge": " mayor o igual que ", "\\ne": " distinto de ", "\\pm": " más o menos ", "\\pi": " pi ",
}
_SIMBOLOS_VOZ = (
    ("÷", " entre "), ("×", " por "), ("·", " por "), ("≤", " menor o igual que "), ("≥", " mayor o igual que "),
    ("≠", " distinto de "), ("−", "-"), ("√", " raíz de "), ("²", " al cuadrado"), ("³", " al cubo"),
)


def _frac_a_voz(m: re.Match[str]) -> str:
    return f"{m.group(1)} entre {m.group(2)}"


def sanear_voz(texto: str | None, huecos: frozenset[str] = frozenset()) -> str | None:
    """Guion hablado sin marcado; `None` si no se puede dejar limpio."""
    if texto is None:
        return None
    t = texto.strip()
    if not t:
        return None
    t = t.replace("$", "")
    for patron, reemplazo in _FRASES_SIGNOS:
        t = patron.sub(reemplazo, t)
    # «( ); [ ]; { } Todo signo…»: la lista de signos queda como su propia frase.
    t = re.sub(r"^(paréntesis, corchetes y llaves)\s+(?=[A-ZÁÉÍÓÚ])", r"Los signos de colección son \1. ", t)
    t = re.sub(r'"\s*\+\s*"', "«más»", t)
    t = re.sub(r'"\s*-\s*"', "«menos»", t)
    t = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", _frac_a_voz, t)
    t = re.sub(r"\^\{?2\}?", " al cuadrado", t)
    t = re.sub(r"\^\{?3\}?", " al cubo", t)
    t = re.sub(r"\^\{([^{}]*)\}|\^(\w)", lambda m: f" elevado a {m.group(1) or m.group(2)}", t)
    for comando, palabra in _COMANDOS_VOZ.items():
        t = t.replace(comando, palabra)
    for simbolo, palabra in _SIMBOLOS_VOZ:
        t = t.replace(simbolo, palabra)
    # «x, ÷» en una lista de operaciones: la x es el signo «por».
    t = re.sub(r"(:\s*)x(\s*,)", r"\1por\2", t)
    # Decimales: se lee el separador que se escribe («5.4» → «5 punto 4»,
    # «5,4» → «5 coma 4»), igual que en la pizarra.
    t = re.sub(r"(\d)\{,\}(\d)", r"\1 coma \2", t)
    # (Con exactamente tres cifras detrás, «1.000» o «1,000» son miles: se dejan.)
    t = re.sub(r"(\d)\.(\d)(?!\d\d(?!\d))", r"\1 punto \2", t)
    t = re.sub(r"(\d),(\d)(?!\d\d(?!\d))", r"\1 coma \2", t)
    t = re.sub(r"(?<![\w\d])-\s?(\d)", r"menos \1", t)  # «-15» → «menos 15»
    t = re.sub(r"(?<=[\s(])\+\s?(\d)", r"más \1", t)
    t = re.sub(r"\s\+\s", " más ", t)
    t = re.sub(r"\s-\s", " menos ", t)
    t = re.sub(r"\s=\s", " es igual a ", t)
    t = re.sub(r":\s*\+\s*,\s*menos\b", ": más, menos", t)
    t = re.sub(r":\s*\+\s*,\s*-", ": más, menos", t)
    # Quedan llaves que no son huecos declarados o restos de comandos: fuera.
    t = re.sub(r"\\[A-Za-z]+", " ", t)
    t = re.sub(r"\{([a-z][a-z0-9_]{0,15})\}", lambda m: m.group(0) if m.group(1) in huecos else m.group(1), t)
    t = t.replace("\\", " ").replace("_", " ")
    t = _RE_ESPACIOS.sub(" ", t).strip()
    t = re.sub(r"\s+([,.;:])", r"\1", t)
    if not t:
        return None
    informe = validar_locucion(t, huecos)
    return t if informe.ok else None


def oraciones(texto: str) -> list[str]:
    partes = re.split(r"(?<=[.!?])\s+", texto.strip())
    return [p.strip() for p in partes if p.strip()]


def como_oracion(texto: str) -> str:
    """Mayúscula inicial y punto final."""
    t = texto.strip()
    if not t:
        return t
    t = t[0].upper() + t[1:]
    return t if t[-1] in ".!?" else t + "."


def tipo_oracion(titulo: str) -> str:
    """«OPERACIONES BÁSICAS» u «Operaciones Básicas» → «Operaciones básicas»."""
    t = _RE_ESPACIOS.sub(" ", titulo.strip()).rstrip(":.")
    if not t:
        return t
    palabras = t.split(" ")
    if t.isupper() or all(p[:1].isupper() for p in palabras if p[:1].isalpha()):
        # Los números romanos siguen en mayúscula: «POTENCIACIÓN I» →
        # «Potenciación I», no «Potenciación i» (informe del cliente, 21-12-2026).
        t = " ".join(p if _RE_ROMANO.fullmatch(p.rstrip(".,:;")) else p.lower() for p in palabras)
    return t[0].upper() + t[1:]


_RE_ROMANO = re.compile(r"(?=[IVXLC])(X{0,3})(IX|IV|V?I{0,3})|(XL|L?X{0,3})(IX|IV|V?I{0,3})")
