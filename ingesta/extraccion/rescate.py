"""T35: rescatar la matemática que el modelo deja en el TEXTO del bloque.

Kim (30-12-2026, caps. 10 y 11) leyó con `gemini-2.5-flash-lite`. A diferencia
de las lecturas grabadas, ese modelo:

- deja `katex` vacío y escribe la fórmula dentro del texto con símbolos Unicode
  («Si x + y = 4 y xy = 3, calcula x² + y².»);
- en un ejemplo resuelto deja `katex` vacío y pone la expresión de partida
  como primer paso («E = 2x^3 + 3x^2 − 5x^4», luego «E = x^2(2x + 3 − 5x^2)»);
- a veces pone una frase en el campo `katex` de un paso
  («"2" es divisor común de los coeficientes»).

Sin `katex` el armado no reconoce reglas, ejemplos ni ejercicios: el cap. 10
salía con 0 métodos y 0 ejercicios, y el 11 con 0 métodos.

Aquí sólo se REORDENA lo que el modelo ya leyó: no se inventa matemática. Todo
lo rescatado pasa después por SymPy y KaTeX como cualquier otra fórmula; lo que
no se pueda verificar se descarta allí.
"""

from __future__ import annotations

import re

_SUPERINDICES = str.maketrans({"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5", "⁶": "6",
                               "⁷": "7", "⁸": "8", "⁹": "9", "⁺": "+", "⁻": "-", "ⁿ": "n"})
_RE_SUPER = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ]+")
_SIMBOLOS = {"−": "-", "–": "-", "·": " \\cdot ", "×": " \\times ", "÷": " \\div ", "≤": " \\le ", "≥": " \\ge ",
             "≠": " \\ne "}

# Palabras de enunciado que nunca son matemática (minúsculas, sin tildes).
_PALABRAS = {
    "si", "sabiendo", "que", "calcula", "calcular", "determina", "determinar", "halla", "hallar", "indica", "indicar",
    "el", "la", "los", "las", "lo", "valor", "de", "del", "luego", "factoriza", "factorizar", "efectua", "efectuar",
    "reduce", "reducir", "resuelve", "resolver", "simplifica", "simplificar", "con", "condiciones", "dadas", "dado",
    "dados", "ademas", "entonces", "donde", "cuando", "ejemplo", "sabemos", "numero", "suma", "coeficientes",
    "factores", "primos", "primo", "senala", "conjunto", "solucion", "un", "una", "en", "es", "son", "se", "para", "por", "como", "obtiene", "tiene",
    "expresion", "expresiones", "polinomio", "termino", "terminos", "mayor", "menor", "cual", "cuanto",
    "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez",
}
_TILDES = str.maketrans("áéíóúüÁÉÍÓÚÜ", "aeiouuAEIOUU")
# Desde aquí el texto ya es la resolución del ejemplo, no su enunciado.
_RE_RESOLUCION = re.compile(r"\b(sabemos que|reemplazando|resoluci[oó]n\s*:|por lo tanto)", re.I)
_RE_NUMERACION = re.compile(r"^\s*\d+\s*[.)]\s*")
_RE_CONDICION = re.compile(r"\(\s*([a-z]\s*[<>]=?\s*[a-z0-9]+(?:\s*[<>]=?\s*[a-z0-9]+)*)\s*\)")


def unicode_a_katex(texto: str) -> str:
    """«x² + y²» → «x^{2} + y^{2}»; «m · n» → «m \\cdot n»; «−» → «-»."""
    texto = _RE_SUPER.sub(lambda m: "^{" + m.group(0).translate(_SUPERINDICES) + "}", texto)
    for k, v in _SIMBOLOS.items():
        texto = texto.replace(k, v)
    return re.sub(r"[ \t]{2,}", " ", texto).strip()


def _es_palabra(token: str) -> bool:
    limpio = token.strip(".,;:¿?¡!\"'«»").translate(_TILDES).lower()
    return limpio in _PALABRAS or (len(limpio) >= 4 and limpio.isalpha() and bool(re.search(r"[aeiou]", limpio)))


def _es_matematica(trozo: str) -> bool:
    if not trozo or re.fullmatch(r"[\d'.]+", trozo) or any(_es_palabra(t) for t in trozo.split()):
        return False
    if re.search(r"[=+\-^<>]|\\cdot", trozo):
        return True
    return bool(re.search(r"\d", trozo) and re.search(r"[a-z]", trozo))  # «6a^{3}b^{2}»


def _partir_fuera_de_parentesis(texto: str, separadores: str) -> list[str]:
    """Parte por los separadores, salvo dentro de paréntesis o llaves («P(x, y)»)."""
    partes, actual, nivel = [], [], 0
    for i, c in enumerate(texto):
        if c in "({[":
            nivel += 1
        elif c in ")}]":
            nivel = max(0, nivel - 1)
        if c in separadores and nivel == 0 and not (i and texto[i - 1] == "\\"):  # «\,» y «\;» de KaTeX
            partes.append("".join(actual))
            actual = []
        else:
            actual.append(c)
    partes.append("".join(actual))
    return partes


def _partir_por_y(trozo: str) -> list[str]:
    """«a + b = 7 y ab = 24» → dos ecuaciones. La «y» sólo une dos ecuaciones si
    antes ya hay un «=», después hay otro y no sigue a un operador («x + y = 6»)."""
    for m in re.finditer(r"\s+y\s+", trozo):
        izq, der = trozo[: m.start()], trozo[m.end():]
        if "=" in izq and "=" in der and not re.search(r"[+\-=*/(]\s*$|\\cdot\s*$", izq):
            return [izq.strip()] + _partir_por_y(der.strip())
    return [trozo]


def _partir_ecuaciones(trozo: str) -> list[str]:
    """«x^{2} + y^{2} = 5^{2} xy = 4(3)» (el modelo perdió la coma) → dos ecuaciones."""
    if trozo.count("=") < 2:
        return [trozo]
    for m in re.finditer(r"(?<=[\w)}])\s+(?=[a-zA-Z(])", trozo):
        izq, der = trozo[: m.start()].strip(), trozo[m.end():].strip()
        if izq.count("=") == 1 and "=" in der:
            return [izq] + _partir_ecuaciones(der)
    return [trozo]


def _es_sistema_lineal(trozos: list[str]) -> bool:
    """Dos ecuaciones de primer grado con x e y (sin «xy», potencias ni otras letras)."""
    if len(trozos) != 2 or any(t.count("=") != 1 for t in trozos):
        return False
    junto = " ".join(trozos)
    letras = set(re.findall(r"[a-zA-Z]", junto))
    return (letras == {"x", "y"} and "^" not in junto and "\\" not in junto
            and not re.search(r"[xy]\s*\(?\s*[xy]", junto.replace(" ", "")))


def matematica_del_texto(texto: str) -> str | None:
    """Las fórmulas de un enunciado, en el formato de las lecturas grabadas
    («a + b = 3,\\; ab = 2,\\; M = a^{2} + b^{2}»), o None si no hay ninguna."""
    texto = unicode_a_katex(_RE_NUMERACION.sub("", texto))
    corte = _RE_RESOLUCION.search(texto)
    if corte:
        if corte.start() == 0:
            return None  # «Reemplazando: …»: un trozo de la resolución, no un enunciado
        texto = texto[: corte.start()]
    condicion = None
    m = _RE_CONDICION.search(texto)
    if m:
        condicion = re.sub(r"\s+", "", m.group(1))
        texto = texto[: m.start()] + texto[m.end():]
    trozos: list[str] = []
    for linea in _partir_fuera_de_parentesis(texto, "\n,;:"):
        # Cada palabra de enunciado («calcula», «Si», «indica») separa fórmulas.
        bloques, actual = [], []
        for token in linea.replace(". ", " . ").split():
            if _es_palabra(token) or token == ".":
                bloques.append(" ".join(actual))
                actual = []
            else:
                actual.append(token)
        bloques.append(" ".join(actual))
        for bloque in bloques:
            for pieza in _partir_por_y(bloque.strip(" .:")):
                for ecuacion in _partir_ecuaciones(pieza):
                    ecuacion = re.sub(r"\s+", " ", ecuacion.strip(" .:"))
                    if _es_matematica(ecuacion):
                        trozos.append(ecuacion)
    if not trozos:
        return None
    if _es_sistema_lineal(trozos) and not condicion:
        # «x + y = 6, x − y = 2»: un sistema 2×2 escrito en línea (el armado lo
        # reconoce en la forma de las lecturas grabadas).
        return "\\begin{cases} " + " \\\\ ".join(trozos) + " \\end{cases}"
    salida = ",\\; ".join(trozos)
    return f"{salida}\\; ({condicion})" if condicion else salida


def _paso_es_texto(katex: str) -> bool:
    return '"' in katex or "«" in katex or sum(1 for t in katex.split() if _es_palabra(t)) >= 2


def rescatar(tipo: str, texto: str | None, katex: str | None, pasos: list[dict]) -> tuple[str | None, str | None, list[dict]]:
    """(texto, katex, pasos) con la matemática en su sitio."""
    pasos = [dict(p) for p in pasos]
    for p in pasos:
        k = p.get("katex")
        if isinstance(k, str) and k.strip():
            if _paso_es_texto(k):
                # Una frase en el campo de la fórmula: es la explicación del paso.
                p["explicacion"] = p.get("explicacion") or k.replace('"', "").strip()
                p["katex"] = None
            else:
                p["katex"] = unicode_a_katex(k)
    pasos = [p for p in pasos if p.get("katex")]
    if isinstance(katex, str) and katex.strip():
        return texto, unicode_a_katex(katex), pasos
    if tipo in ("titulo", "subtitulo", "introduccion"):
        return texto, katex, pasos
    if tipo == "ejemplo_resuelto" and pasos:
        # La expresión de partida vino como primer paso.
        primero = pasos[0]["katex"]
        desde_texto = matematica_del_texto(texto) if texto else None
        if desde_texto and "=" in desde_texto:
            return texto, desde_texto, pasos  # el enunciado sí estaba en el texto
        return texto, primero, pasos[1:]
    if texto:
        katex = matematica_del_texto(texto)
        if katex and tipo in ("definicion", "regla"):
            texto = _sin_formulas(texto)  # la explicación se lee en voz alta
        return texto, katex, pasos
    return texto, katex, pasos


def _sin_formulas(texto: str) -> str:
    """«… en función del parámetro m: A_{(m)}\\,x = B_{(m)}» → «… en función del parámetro m.»"""
    tokens = [t for t in unicode_a_katex(texto).split()
              if not re.search(r"[=^{}\\]|\d[a-z]|[a-z]\d", t) and t not in ("+", "-", "<", ">")]
    limpio = re.sub(r"[\s:;,]+$", "", " ".join(tokens))
    return f"{limpio}." if limpio and not limpio.endswith(".") else limpio
