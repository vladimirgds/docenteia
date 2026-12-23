"""Expresiones aritméticas del libro: análisis exacto, KaTeX limpio y lectura en voz.

Sirve al ensamblado del capítulo (`capitulo.py`) para lo que debe ser
determinista y no del modelo:

* calcular con fracciones exactas (nunca coma flotante) el valor de cada
  ejemplo y de cada paso, y descubrir así los pasos que no cuadran;
* medir la estructura (signos de colección anidados, multiplicaciones y
  divisiones) para clasificar la dificultad y escribir las pistas;
* convertir números en huecos `{a}`, `{b}`, `{c}` para las plantillas;
* escribir la fórmula de la pizarra (KaTeX) y su lectura en español natural,
  sin un solo comando LaTeX, para la voz del avatar.

Gramática admitida (la de los capítulos de operaciones del libro):
enteros y decimales, `+ - \\times \\cdot \\div`, `( )`, `[ ]`, `\\{ \\}`, la
multiplicación implícita `3(4 + 1)`, `4[7]`, `(2)(3)` y POTENCIAS con
exponente entero `2^3`, `(-2)^{4}`, `5^{0}`, `2^{-3}` (capítulos de
potenciación, pedido del cliente 21-12-2026; `-3^2` es `-(3^2)`, como en el
libro). Las expresiones con letras o fracciones no son aritméticas aquí: las
calcula SymPy en el validador (`ExpresionNoAritmetica`).

La verificación final la hace siempre el validador (SymPy); este módulo sólo
prepara el borrador.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from fractions import Fraction

MAX_LONGITUD = 500
MAX_NODOS = 200


class ExpresionNoAritmetica(ValueError):
    """La expresión no es aritmética simple (o está mal escrita)."""


# ── Árbol ────────────────────────────────────────────────────────────────────

@dataclass
class Numero:
    valor: Fraction
    texto: str  # tal como se escribió (sin signo): «5», «5.4», «5,4» (el separador del libro se conserva)
    hueco: str | None = None  # nombre de la variable en una plantilla


@dataclass
class Negativo:
    hijo: "Nodo"


@dataclass
class Binaria:
    op: str  # + - * /
    izq: "Nodo"
    der: "Nodo"
    simbolo: str = ""  # \times, \cdot, \div, \frac (fracción), implícito ""


@dataclass
class Grupo:
    tipo: str  # ( [ {
    hijo: "Nodo"


@dataclass
class Potencia:
    base: "Nodo"
    exponente: int


MAX_EXPONENTE = 20
MAX_CIFRAS = 30  # ningún resultado intermedio con más cifras (2^20 cabe de sobra)

Nodo = "Numero | Negativo | _Positivo | Binaria | Grupo | Potencia"

_CIERRES = {"(": ")", "[": "]", "{": "}"}


# ── Léxico ───────────────────────────────────────────────────────────────────

_RE_TOKEN = re.compile(
    r"\s*(?:"
    r"(?P<num>\d+(?:(?:[.,]|\{,\})\d+)?)"
    r"|(?P<frac>\\[dt]?frac(?![A-Za-z]))"
    r"|(?P<lla>\{(?![a-z][a-z0-9_]{0,15}\}))"
    r"|(?P<llc>\}(?<!\\\}))"
    r"|(?P<hueco>\{[a-z][a-z0-9_]{0,15}\})"
    r"|(?P<pot>\^\s*(?:\{\s*[+\-]?\s*\d{1,3}\s*\}|\d))"
    r"|(?P<cmd>\\times|\\cdot|\\div)"
    r"|(?P<abre>\\\{|\\left\(|\\left\[|\\left\\\{|\(|\[)"
    r"|(?P<cierra>\\\}|\\right\)|\\right\]|\\right\\\}|\)|\])"
    r"|(?P<op>[+\-])"
    r")"
)


@dataclass
class _Token:
    tipo: str
    texto: str


def _tokens(texto: str) -> list[_Token]:
    if len(texto) > MAX_LONGITUD:
        raise ExpresionNoAritmetica("expresión demasiado larga")
    salida: list[_Token] = []
    i = 0
    while i < len(texto):
        if texto[i].isspace():
            i += 1
            continue
        m = _RE_TOKEN.match(texto, i)
        if not m or m.end() == i:
            raise ExpresionNoAritmetica(f"símbolo no aritmético en la posición {i}")
        tipo = m.lastgroup or ""
        valor = m.group(tipo)
        if tipo == "abre":
            valor = {"\\{": "{", "\\left(": "(", "\\left[": "[", "\\left\\{": "{"}.get(valor, valor)
        elif tipo == "cierra":
            valor = {"\\}": "}", "\\right)": ")", "\\right]": "]", "\\right\\}": "}"}.get(valor, valor)
        elif tipo == "num":
            valor = valor.replace("{,}", ",")
        elif tipo == "pot":
            valor = re.sub(r"[\s^{}+]", "", valor)  # «^{-3}» → «-3»
        salida.append(_Token(tipo, valor))
        i = m.end()
    if not salida:
        raise ExpresionNoAritmetica("expresión vacía")
    return salida


# ── Sintaxis ─────────────────────────────────────────────────────────────────

class _Analizador:
    def __init__(self, tokens: list[_Token]):
        self.t = tokens
        self.i = 0
        self.nodos = 0

    def _ver(self) -> _Token | None:
        return self.t[self.i] if self.i < len(self.t) else None

    def _contar(self) -> None:
        self.nodos += 1
        if self.nodos > MAX_NODOS:
            raise ExpresionNoAritmetica("expresión demasiado compleja")

    def expresion(self) -> Nodo:
        nodo = self.termino()
        while (t := self._ver()) is not None and t.tipo == "op":
            self.i += 1
            self._contar()
            nodo = Binaria(t.texto, nodo, self.termino())
        return nodo

    def termino(self) -> Nodo:
        nodo = self.factor()
        while (t := self._ver()) is not None:
            if t.tipo == "cmd":
                self.i += 1
                self._contar()
                op = "/" if t.texto == "\\div" else "*"
                nodo = Binaria(op, nodo, self.factor(), t.texto)
            elif t.tipo == "abre":
                # Multiplicación implícita: 3(4 + 1), (2)(3), 4[7].
                self._contar()
                nodo = Binaria("*", nodo, self.factor(), "")
            elif t.tipo in ("num", "hueco"):
                raise ExpresionNoAritmetica("número tras otro sin operador (ambiguo)")
            elif t.tipo == "pot":
                raise ExpresionNoAritmetica("potencia de una potencia sin paréntesis (ambiguo)")
            else:
                break
        return nodo

    def factor(self) -> Nodo:
        t = self._ver()
        if t is None:
            raise ExpresionNoAritmetica("falta un número al final")
        if t.tipo == "op":
            self._contar()
            self.i += 1
            hijo = self.factor()
            return Negativo(hijo) if t.texto == "-" else _Positivo(hijo)
        # Sin signo delante: un primario y, si sigue «^», su potencia. Así
        # «-3^2» es «-(3^2)» y «(-3)^2» eleva el paréntesis, como en el libro.
        base = self.primario()
        p = self._ver()
        if p is not None and p.tipo == "pot":
            self.i += 1
            self._contar()
            exponente = int(p.texto)
            if abs(exponente) > MAX_EXPONENTE:
                raise ExpresionNoAritmetica("exponente demasiado grande")
            if isinstance(base, Numero) and base.hueco is not None:
                raise ExpresionNoAritmetica("una plantilla no lleva huecos en la base de una potencia")
            return Potencia(base, exponente)
        return base

    def primario(self) -> Nodo:
        t = self._ver()
        if t is None:
            raise ExpresionNoAritmetica("falta un número al final")
        self._contar()
        if t.tipo == "num":
            self.i += 1
            return Numero(Fraction(t.texto.replace(",", ".")), t.texto)
        if t.tipo == "frac":
            # \frac{a}{b}: una división escrita como fracción.
            self.i += 1
            numerador = self._entre_llaves()
            denominador = self._entre_llaves()
            return Binaria("/", numerador, denominador, "\\frac")
        if t.tipo == "hueco":
            self.i += 1
            return Numero(Fraction(0), t.texto, hueco=t.texto[1:-1])
        if t.tipo == "abre":
            self.i += 1
            hijo = self.expresion()
            cierre = self._ver()
            if cierre is None or cierre.tipo != "cierra" or cierre.texto != _CIERRES[t.texto]:
                raise ExpresionNoAritmetica("signo de colección sin cerrar o mal emparejado")
            self.i += 1
            return Grupo(t.texto, hijo)
        raise ExpresionNoAritmetica("signo inesperado")

    def _entre_llaves(self) -> Nodo:
        t = self._ver()
        if t is None or t.tipo != "lla":
            raise ExpresionNoAritmetica("\\frac sin sus llaves")
        self.i += 1
        hijo = self.expresion()
        c = self._ver()
        if c is None or c.tipo != "llc":
            raise ExpresionNoAritmetica("llave de \\frac sin cerrar")
        self.i += 1
        return hijo


@dataclass
class _Positivo:
    """Signo más escrito delante de un número («+9»): no cambia el valor."""

    hijo: Nodo


_RE_NOMBRE = re.compile(r"^\s*[A-Z](?:_\{?\w{1,3}\}?)?\s*=\s*(?=\S)")


def sin_nombre(texto: str) -> str:
    """«E = 2^3 + 1» → «2^3 + 1»: el nombre de la expresión no se calcula."""
    return _RE_NOMBRE.sub("", texto, count=1)


def analizar(texto: str) -> Nodo:
    """Árbol de la expresión. Lanza `ExpresionNoAritmetica` si no es aritmética."""
    a = _Analizador(_tokens(texto))
    nodo = a.expresion()
    if a._ver() is not None:
        raise ExpresionNoAritmetica("sobran símbolos al final (¿signo sin pareja?)")
    return nodo


# ── Cálculo exacto ───────────────────────────────────────────────────────────

def valor(nodo: object, huecos: dict[str, int] | None = None) -> Fraction:
    if isinstance(nodo, Numero):
        if nodo.hueco is not None:
            if not huecos or nodo.hueco not in huecos:
                raise ExpresionNoAritmetica(f"hueco sin valor: {nodo.hueco}")
            return Fraction(huecos[nodo.hueco])
        return nodo.valor
    if isinstance(nodo, Negativo):
        return -valor(nodo.hijo, huecos)
    if isinstance(nodo, _Positivo):
        return valor(nodo.hijo, huecos)
    if isinstance(nodo, Grupo):
        return valor(nodo.hijo, huecos)
    if isinstance(nodo, Potencia):
        b = valor(nodo.base, huecos)
        if b == 0 and nodo.exponente <= 0:
            raise ExpresionNoAritmetica("cero elevado a cero o a un exponente negativo")
        r = b ** nodo.exponente
        if len(str(abs(r.numerator))) > MAX_CIFRAS or len(str(r.denominator)) > MAX_CIFRAS:
            raise ExpresionNoAritmetica("resultado demasiado grande")
        return r
    if isinstance(nodo, Binaria):
        a, b = valor(nodo.izq, huecos), valor(nodo.der, huecos)
        if nodo.op == "+":
            return a + b
        if nodo.op == "-":
            return a - b
        if nodo.op == "*":
            return a * b
        if b == 0:
            raise ExpresionNoAritmetica("división entre cero")
        return a / b
    raise ExpresionNoAritmetica("nodo desconocido")


def calcular(texto: str) -> Fraction:
    return valor(analizar(texto))


def formatear(v: Fraction) -> str:
    """Respuesta en un formato de T1: entero o fracción irreducible."""
    return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"


# ── Estructura (dificultad y pistas) ─────────────────────────────────────────

@dataclass
class Estructura:
    numeros: int = 0
    sumas_restas: int = 0
    productos: int = 0  # × · ÷ e implícitos
    divisiones: int = 0
    profundidad: int = 0  # signos de colección anidados
    grupos: int = 0
    negativos_en_grupo: int = 0
    tipos_grupo: set[str] = field(default_factory=set)
    potencias: int = 0
    exponentes_especiales: int = 0  # exponente 0 o negativo


def estructura(nodo: object, prof: int = 0, e: Estructura | None = None) -> Estructura:
    e = e or Estructura()
    if isinstance(nodo, Numero):
        e.numeros += 1
    elif isinstance(nodo, (Negativo, _Positivo)):
        estructura(nodo.hijo, prof, e)
    elif isinstance(nodo, Potencia):
        e.potencias += 1
        if nodo.exponente <= 0:
            e.exponentes_especiales += 1
        estructura(nodo.base, prof, e)
    elif isinstance(nodo, Grupo) and _es_numero_con_signo(nodo.hijo):
        e.numeros += 1  # «(-8)»: sólo encierra un número, no es un signo de colección a resolver
    elif isinstance(nodo, Grupo):
        e.grupos += 1
        e.tipos_grupo.add(nodo.tipo)
        e.profundidad = max(e.profundidad, prof + 1)
        estructura(nodo.hijo, prof + 1, e)
    elif isinstance(nodo, Binaria):
        if nodo.op in "+-":
            e.sumas_restas += 1
        else:
            e.productos += 1
            if nodo.op == "/":
                e.divisiones += 1
        estructura(nodo.izq, prof, e)
        estructura(nodo.der, prof, e)
    return e


def _es_numero_con_signo(n: object) -> bool:
    while isinstance(n, (Negativo, _Positivo)):
        n = n.hijo
    return isinstance(n, Numero)


def _es_numero_o_fraccion(n: object) -> bool:
    """Un número (con signo), o una fracción de dos números, con o sin paréntesis."""
    while isinstance(n, (Grupo, Negativo, _Positivo)):
        n = n.hijo
    if isinstance(n, Binaria) and n.op == "/":
        return _es_numero_con_signo(n.izq) and _es_numero_con_signo(n.der)
    return isinstance(n, Numero)


def es_potencia_directa(nodo: object) -> bool:
    """Una sola potencia cuya base es un número o una fracción de números."""
    while isinstance(nodo, (Negativo, _Positivo)):
        nodo = nodo.hijo
    return isinstance(nodo, Potencia) and _es_numero_o_fraccion(nodo.base)


def puntaje(nodo: object) -> int:
    """Cuánto trabajo pide una expresión, para ordenar ejercicios del mismo
    capítulo: cada operación suma; productos, potencias y signos de colección
    pesan más; bases negativas y exponentes 0 o negativos, un poco más."""
    e = estructura(nodo)
    negativas = sum(1 for p in _potencias(nodo) if valor(p.base) < 0)
    return (e.sumas_restas + 2 * e.productos + 2 * e.potencias + 3 * e.profundidad
            + e.exponentes_especiales + negativas)


def dificultad(nodo: object) -> str:
    """Básico: sólo sumas y restas sin anidar. Intermedio: jerarquía o un nivel
    de signos de colección. Avanzado: signos anidados o muchas operaciones."""
    if es_potencia_directa(nodo):
        # «Calcula 2⁻³, 5⁰, (−3)², (2/3)²»: una sola potencia de un número es
        # el ejercicio básico del tema, aunque el exponente sea 0 o negativo
        # (informe del cliente: Potenciación I salía con 0 ejercicios Básico).
        return "Básico"
    e = estructura(nodo)
    operaciones = e.sumas_restas + e.productos + e.potencias
    if e.profundidad >= 2 or operaciones >= 8:
        return "Avanzado"
    if e.potencias:
        # Una potencia sola es Básico; combinada con otras operaciones,
        # Intermedio; con exponente 0 o negativo y varias potencias, Avanzado.
        if e.exponentes_especiales and e.potencias >= 2 and operaciones >= 4:
            return "Avanzado"
        return "Básico" if operaciones == 1 and not e.exponentes_especiales else "Intermedio"
    if e.productos or e.profundidad == 1:
        return "Intermedio"
    return "Básico"


def grupos_internos(nodo: object) -> list[Grupo]:
    """Signos de colección que no contienen otros (se resuelven primero)."""
    salida: list[Grupo] = []

    def tiene_grupo(n: object) -> bool:
        if isinstance(n, Grupo):
            return True
        if isinstance(n, (Negativo, _Positivo)):
            return tiene_grupo(n.hijo)
        if isinstance(n, Potencia):
            return tiene_grupo(n.base)
        if isinstance(n, Binaria):
            return tiene_grupo(n.izq) or tiene_grupo(n.der)
        return False

    def recorrer(n: object) -> None:
        if isinstance(n, Grupo):
            if tiene_grupo(n.hijo):
                recorrer(n.hijo)
            elif not isinstance(n.hijo, Numero) and not isinstance(n.hijo, (Negativo, _Positivo)):
                salida.append(n)
        elif isinstance(n, (Negativo, _Positivo)):
            recorrer(n.hijo)
        elif isinstance(n, Potencia):
            recorrer(n.base)
        elif isinstance(n, Binaria):
            recorrer(n.izq)
            recorrer(n.der)

    recorrer(nodo)
    return salida


def terminos_sumados(nodo: object) -> list[Fraction] | None:
    """Si la expresión es sólo una suma/resta de números, sus términos con signo."""
    salida: list[Fraction] = []

    def recorrer(n: object, signo: int) -> bool:
        if isinstance(n, Numero):
            salida.append(signo * n.valor)
            return True
        if isinstance(n, Negativo):
            return recorrer(n.hijo, -signo)
        if isinstance(n, _Positivo):
            return recorrer(n.hijo, signo)
        if isinstance(n, Binaria) and n.op in "+-":
            return recorrer(n.izq, signo) and recorrer(n.der, signo if n.op == "+" else -signo)
        return False

    return salida if recorrer(nodo, 1) else None


# ── Escritura: KaTeX y voz ───────────────────────────────────────────────────

# Los corchetes van como `\left[ … \right]`: KaTeX los dibuja igual y el
# verificador los reconoce siempre como signos de agrupación (sin un comando
# LaTeX en el texto, `[ ]` se leería como un intervalo).
_ABRE_KATEX = {"(": "(", "[": "\\left[", "{": "\\{"}
_CIERRA_KATEX = {"(": ")", "[": "\\right]", "{": "\\}"}
_PREC = {"+": 1, "-": 1, "*": 2, "/": 2}


def a_katex(nodo: object) -> str:
    """KaTeX limpio y uniforme (espacios, `\\times`, `\\div`, `\\{ \\}`)."""
    if isinstance(nodo, Numero):
        # «5,4» se escribe «5{,}4»: KaTeX no deja espacio tras la coma decimal.
        return "{" + nodo.hueco + "}" if nodo.hueco else nodo.texto.replace(",", "{,}")
    if isinstance(nodo, Negativo):
        return "-" + a_katex(nodo.hijo)
    if isinstance(nodo, _Positivo):
        return "+" + a_katex(nodo.hijo)
    if isinstance(nodo, Grupo):
        return _ABRE_KATEX[nodo.tipo] + a_katex(nodo.hijo) + _CIERRA_KATEX[nodo.tipo]
    if isinstance(nodo, Potencia):
        return a_katex(nodo.base) + "^{" + str(nodo.exponente) + "}"
    if isinstance(nodo, Binaria) and nodo.simbolo == "\\frac":
        return "\\frac{" + a_katex(nodo.izq) + "}{" + a_katex(nodo.der) + "}"
    if isinstance(nodo, Binaria):
        izq, der = a_katex(nodo.izq), a_katex(nodo.der)
        if nodo.op in "+-":
            return f"{izq} {nodo.op} {der}"
        if nodo.simbolo == "" and isinstance(nodo.der, Grupo):
            return f"{izq}{der}"
        simbolo = nodo.simbolo or "\\times"
        return f"{izq} {simbolo} {der}"
    raise ExpresionNoAritmetica("nodo desconocido")


def a_plano(nodo: object) -> str:
    """Notación plana (`*`, `/`, sólo paréntesis) para `formula_respuesta`:
    la entienden igual el verificador (SymPy) y el evaluador de la app."""
    if isinstance(nodo, Numero):
        return "{" + nodo.hueco + "}" if nodo.hueco else nodo.texto.replace(",", ".")
    if isinstance(nodo, Negativo):
        return "-" + a_plano(nodo.hijo)
    if isinstance(nodo, _Positivo):
        return a_plano(nodo.hijo)
    if isinstance(nodo, Grupo):
        return "(" + a_plano(nodo.hijo) + ")"
    if isinstance(nodo, Potencia):
        return a_plano(nodo.base) + "^(" + str(nodo.exponente) + ")"
    if isinstance(nodo, Binaria) and nodo.simbolo == "\\frac":
        return "(" + a_plano(nodo.izq) + ") / (" + a_plano(nodo.der) + ")"
    if isinstance(nodo, Binaria):
        izq, der = a_plano(nodo.izq), a_plano(nodo.der)
        if isinstance(nodo.der, (Negativo, _Positivo)):
            der = f"({der})"
        return f"{izq} {nodo.op} {der}"
    raise ExpresionNoAritmetica("nodo desconocido")


_ABRE_VOZ = {"(": "abre paréntesis", "[": "abre corchete", "{": "abre llave"}
_CIERRA_VOZ = {"(": "cierra paréntesis", "[": "cierra corchete", "{": "cierra llave"}


def numero_en_voz(v: Fraction | int | str) -> str:
    """«-15» → «menos 15»; «81/2» → «81 medios»; «5.4» → «5 coma 4»."""
    if isinstance(v, str):
        v = Fraction(v)
    if isinstance(v, int):
        v = Fraction(v)
    signo = "menos " if v < 0 else ""
    v = abs(v)
    if v.denominator == 1:
        return f"{signo}{v.numerator}"
    nombres = {2: "medios", 3: "tercios", 4: "cuartos", 5: "quintos", 6: "sextos", 7: "séptimos",
               8: "octavos", 9: "novenos", 10: "décimos"}
    if v.denominator in nombres:
        if v.numerator == 1:  # «un octavo», no «1 octavos»
            return f"{signo}un {nombres[v.denominator][:-1]}"
        return f"{signo}{v.numerator} {nombres[v.denominator]}"
    return f"{signo}{v.numerator} entre {v.denominator}"


def a_voz(nodo: object) -> str:
    """Lectura en español: sin LaTeX, sin símbolos que el TTS lea mal."""
    if isinstance(nodo, Numero):
        if nodo.hueco:
            return "{" + nodo.hueco + "}"
        # Misma escritura que la pizarra: «5.4» se lee «5 punto 4» y «5,4»,
        # «5 coma 4» (pedido del cliente, 21-12-2026: voz y pizarra iguales).
        return nodo.texto.replace(".", " punto ").replace(",", " coma ")
    if isinstance(nodo, Negativo):
        return "menos " + a_voz(nodo.hijo)
    if isinstance(nodo, _Positivo):
        return "más " + a_voz(nodo.hijo)
    if isinstance(nodo, Grupo):
        if nodo.tipo != "(" and isinstance(nodo.hijo, Numero):
            return a_voz(nodo.hijo)  # «4[10]» se lee «4 por 10»
        return f"{_ABRE_VOZ[nodo.tipo]} {a_voz(nodo.hijo)} {_CIERRA_VOZ[nodo.tipo]}"
    if isinstance(nodo, Potencia):
        if isinstance(nodo.base, Grupo) and nodo.base.tipo == "(" and _es_numero_con_signo(nodo.base.hijo):
            base = f"{a_voz(nodo.base.hijo)}, entre paréntesis,"  # «(-3)^2»
        else:
            base = a_voz(nodo.base)
        if nodo.exponente == 2:
            return f"{base} al cuadrado"
        if nodo.exponente == 3:
            return f"{base} al cubo"
        return f"{base} elevado a {numero_en_voz(nodo.exponente)}"
    if isinstance(nodo, Binaria) and nodo.simbolo == "\\frac":
        return f"la fracción {a_voz(nodo.izq)} entre {a_voz(nodo.der)}"
    if isinstance(nodo, Binaria):
        palabra = {"+": "más", "-": "menos", "*": "por", "/": "entre"}[nodo.op]
        return f"{a_voz(nodo.izq)} {palabra} {a_voz(nodo.der)}"
    raise ExpresionNoAritmetica("nodo desconocido")


# ── Plantillas y variantes ───────────────────────────────────────────────────

def numeros(nodo: object) -> list[Numero]:
    salida: list[Numero] = []

    def recorrer(n: object) -> None:
        if isinstance(n, Numero):
            salida.append(n)
        elif isinstance(n, (Negativo, _Positivo, Grupo)):
            recorrer(n.hijo)
        elif isinstance(n, Potencia):
            recorrer(n.base)
        elif isinstance(n, Binaria):
            recorrer(n.izq)
            recorrer(n.der)

    recorrer(nodo)
    return salida


def es_entero_positivo(n: Numero) -> bool:
    return n.hueco is None and n.valor.denominator == 1 and n.valor > 0 and "." not in n.texto and "," not in n.texto


def variar(nodo: Nodo, desplazamiento: int, enteros: bool = True) -> Nodo | None:
    """Copia con otros números (para «Ahora tú»): desplaza los enteros que no
    están en una división (así ésta sigue exacta) y conserva los positivos.
    Si no puede dar un resultado entero, `None` (con `enteros=False` se
    admite una fracción exacta: banco de ejercicios generados)."""
    import copy

    nuevo = copy.deepcopy(nodo)
    bases = _bases_de_potencia(nuevo)
    en_division = {id(n) for d in _divisiones(nuevo) for n in numeros(d)} - set(bases)
    # Las fracciones unitarias siguen siéndolo: «(1/6)^{-2}» → «(1/7)^{-2}».
    unos = {id(d.izq) for d in _divisiones(nuevo) if isinstance(d.izq, Numero) and d.izq.valor == 1}
    variables = [n for n in numeros(nuevo) if id(n) not in en_division and id(n) not in unos]
    if not variables or not all(es_entero_positivo(n) for n in variables):
        return None
    # Las bases de potencia iguales siguen iguales («2^3 · 2^2» → «3^3 · 3^2»):
    # si no, el «Ahora tú» ya no practica la ley del capítulo. Nunca base 1.
    nueva_base: dict[Fraction, Fraction] = {}
    k = 0
    for n in variables:
        if id(n) in bases:
            if n.valor not in nueva_base:
                v = n.valor + abs(desplazamiento)
                nueva_base[n.valor] = v if v >= 2 else Fraction(2)
            v = nueva_base[n.valor]
        else:
            # Alterna el desplazamiento para que no sea una traslación trivial.
            d = desplazamiento if k % 2 == 0 else -desplazamiento
            k += 1
            v = n.valor + d
            if v <= 0:
                v = n.valor + abs(desplazamiento)
        n.valor, n.texto = v, str(v)
    try:
        resultado = valor(nuevo)
        if enteros:
            _divisiones_exactas(nuevo)
    except ExpresionNoAritmetica:
        return None
    if (enteros and resultado.denominator != 1) or a_katex(nuevo) == a_katex(nodo):
        return None
    return nuevo


def _divisiones(nodo: object) -> list[Binaria]:
    salida: list[Binaria] = []

    def recorrer(n: object) -> None:
        if isinstance(n, Binaria):
            if n.op == "/":
                salida.append(n)
            recorrer(n.izq)
            recorrer(n.der)
        elif isinstance(n, (Negativo, _Positivo, Grupo)):
            recorrer(n.hijo)
        elif isinstance(n, Potencia):
            recorrer(n.base)

    recorrer(nodo)
    return salida


def _bases_de_potencia(nodo: object) -> dict[int, Numero]:
    """Números que son (o están en) la base de una potencia, por `id`."""
    return {id(n): n for p in _potencias(nodo) for n in numeros(p.base)}


def _potencias(nodo: object) -> list[Potencia]:
    salida: list[Potencia] = []

    def recorrer(n: object) -> None:
        if isinstance(n, Potencia):
            salida.append(n)
            recorrer(n.base)
        elif isinstance(n, (Negativo, _Positivo, Grupo)):
            recorrer(n.hijo)
        elif isinstance(n, Binaria):
            recorrer(n.izq)
            recorrer(n.der)

    recorrer(nodo)
    return salida


def _divisiones_exactas(nodo: object, huecos: dict[str, int] | None = None) -> None:
    if isinstance(nodo, Binaria):
        if nodo.op == "/":
            a, b = valor(nodo.izq, huecos), valor(nodo.der, huecos)
            if b == 0 or (a / b).denominator != 1:
                raise ExpresionNoAritmetica("división no exacta")
        _divisiones_exactas(nodo.izq, huecos)
        _divisiones_exactas(nodo.der, huecos)
    elif isinstance(nodo, (Negativo, _Positivo, Grupo)):
        _divisiones_exactas(nodo.hijo, huecos)
    elif isinstance(nodo, Potencia):
        _divisiones_exactas(nodo.base, huecos)


@dataclass
class Plantilla:
    enunciado: str
    variables: dict[str, list[int]]
    formula: str = ""  # respuesta en notación plana (`a_plano`)


def plantilla(nodo: Nodo, nombres: tuple[str, ...] = ("a", "b", "c"), max_valores: int = 5,
              sin_original: bool = False) -> Plantilla | None:
    """Convierte hasta 3 enteros positivos en huecos `{a}`, `{b}`, `{c}`.

    Los valores de cada variable rodean al original (sin cero, sin negativos)
    y se exige que TODAS las combinaciones den divisiones exactas: así la
    respuesta es siempre un entero y el validador la verifica con SymPy.

    Con `sin_original`, ningún hueco toma el valor del libro: el ejercicio
    del libro sólo sirve de molde y ninguna combinación lo reproduce
    (anti-plagio, decisión del cliente 2026-12-21).
    """
    import copy
    import itertools

    nuevo = copy.deepcopy(nodo)
    # Los números de una división no se tocan: así la división sigue exacta.
    # Las bases de potencia sí (la app evalúa «{a}^(3)»), pero las que valen
    # lo mismo comparten hueco: «2^3 · 2^2» → «{a}^{3} · {a}^{2}», y nunca
    # valen 1 (sería una potencia trivial).
    bases = _bases_de_potencia(nuevo)
    en_division = {id(n) for d in _divisiones(nuevo) for n in numeros(d)} - set(bases)
    candidatos = [n for n in numeros(nuevo) if es_entero_positivo(n) and id(n) not in en_division]
    grupos: list[list[Numero]] = []
    for n in candidatos:
        igual = next((g for g in grupos if id(n) in bases and id(g[0]) in bases and g[0].valor == n.valor), None)
        if igual is not None:
            igual.append(n)
        else:
            grupos.append([n])
    if len(grupos) < 2 and not (grupos and len(grupos[0]) >= 2):
        return None
    variables: dict[str, list[int]] = {}
    for nombre, grupo in zip(nombres, grupos):
        base = int(grupo[0].valor)
        minimo = 2 if id(grupo[0]) in bases else 1
        valores = sorted({v for v in range(base - 2, base + 3) if v >= minimo
                          and not (sin_original and v == base)})[:max_valores]
        if sin_original and len(valores) < 2:
            valores = sorted(set(valores) | {base + 3, base + 4})[:max_valores]
        variables[nombre] = valores
        for n in grupo:
            n.hueco = nombre
    nombres_usados = list(variables)
    for combinacion in itertools.product(*(variables[n] for n in nombres_usados)):
        huecos = dict(zip(nombres_usados, combinacion))
        try:
            v = valor(nuevo, huecos)
            _divisiones_exactas(nuevo, huecos)
        except ExpresionNoAritmetica:
            return None
        if v.denominator != 1:
            return None
    return Plantilla(a_katex(nuevo), variables, a_plano(nuevo))
