"""Ensamblado de UN capítulo: páginas extraídas → borrador del contrato v2.2.

El modelo sólo LEE (una página por llamada, `pagina.py`). Todo lo de aquí es
determinista y reproducible, sin red ni coste:

* **Métodos** con su regla y un ejemplo verificado (`formula_katex`,
  `ejemplo_katex`) y el guion del avatar sin LaTeX.
* **3 a 5 procedimientos** a partir de los ejemplos resueltos del libro, con
  cada paso calculado con fracciones exactas: un paso que no cuadra (p. ej. un
  signo menos que el modelo no leyó) corta el ejemplo ahí y se marca para
  revisión; el resultado final lo calcula el sistema, no el modelo. Cada uno
  con su «Ahora tú» (otra expresión de la misma forma, con respuesta exacta).
* **Banco de 9 a 12 ejercicios** en tres niveles (Básico, Intermedio,
  Avanzado), cada uno con 3 pistas escalonadas y su respuesta exacta. Si el
  libro traía alternativas a)–e), no se usan: la respuesta se calcula.
* **Al menos 3 plantillas** (`es_plantilla: true`) con huecos `{a}`, `{b}`,
  `{c}`; todas sus combinaciones dan divisiones exactas.
* **Pizarra y voz separadas**: `formula_katex`/`enunciado_katex` limpias y
  `locucion_avatar`/pistas en español natural, sin comandos LaTeX.
* **Marcadores de revisión humana** (`revision_humana: {pendiente, motivos}`)
  en lo que un docente debe mirar antes de publicarlo: respuestas calculadas
  porque el libro sólo traía alternativas, enunciados parafraseados, fórmulas
  reescritas, plantillas generadas, gráficos SVG, ejemplos recortados y la
  alineación CNEB elegida automáticamente. El validador no deja importar un
  paquete con marcadores pendientes (`revision_humana_pendiente`).

Al final se valida con el validador del contrato (SymPy y KaTeX, con el
catálogo CNEB). Lo que aun así no pasa se retira del borrador y se informa en
`descartes`, de modo que el borrador queda válido salvo la revisión humana.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from contrato import limites_app as LA
from contrato.catalogo import CatalogoCNEB
from contrato.esquema import RAMAS
from contrato.validar import Politica, validar_paquete
from graficos import EspecificacionNoValida, generar

from . import algebra as AL
from . import aritmetica as A
from . import ecuaciones as EC
from . import relaciones as RE
from .rescate import rescatar
from .saneo import como_oracion, oraciones, sanear_katex, sanear_voz, tipo_oracion

VERSION_ENSAMBLADO = "capitulo-v1"

MAX_METODOS = 5
MAX_PROCEDIMIENTOS = 5
MIN_PROCEDIMIENTOS = 3
EJERCICIOS_FIJOS = 9   # mínimo del banco (3 por nivel si hay)
EJERCICIOS_MAX = 12    # el banco: ítems GENERADOS a partir de los del libro (anti-plagio)
PLANTILLAS = 3         # mínimo de plantillas parametrizadas
NIVELES = ("Básico", "Intermedio", "Avanzado")
CODIGO_RAMA = {"Aritmética": "ARI", "Álgebra": "ALG", "Geometría": "GEO", "Trigonometría": "TRI"}
_TITULOS_IGNORADOS = {"capitulo", "capítulo", "unidad", "tema", *(r.lower() for r in RAMAS), "algebra", "aritmetica",
                      "geometria", "trigonometria"}


class DatosNoValidos(ValueError):
    """Los datos del capítulo (número, rama, grado…) no son válidos."""


@dataclass
class DatosCapitulo:
    numero: int
    rama: str = "Álgebra"
    grado: str = "1.º Grado"
    etapa: str = "Secundaria"
    tema: str | None = None
    competencia: str | None = None
    capacidades: list[str] | None = None
    desempeno: str | None = None
    codigo_paquete: str | None = None

    def comprobar(self) -> None:
        if not isinstance(self.numero, int) or isinstance(self.numero, bool) or not 1 <= self.numero <= 99:
            raise DatosNoValidos("el número de capítulo debe estar entre 1 y 99")
        if self.rama not in RAMAS:
            raise DatosNoValidos(f"rama no admitida: {' | '.join(RAMAS)}")
        if not re.match(r"^[1-9]\.º Grado$", self.grado or ""):
            raise DatosNoValidos("grado con la forma «1.º Grado»")
        if self.tema is not None and not (1 <= len(self.tema.strip()) <= 200):
            raise DatosNoValidos("el tema debe tener entre 1 y 200 caracteres")


@dataclass
class Borrador:
    paquete: dict[str, Any]
    revision: list[dict[str, Any]]
    descartes: list[dict[str, Any]]
    resumen: dict[str, Any]
    informe: dict[str, Any] | None = None

    def a_dict(self) -> dict[str, Any]:
        return {
            "version": VERSION_ENSAMBLADO,
            "paquete": self.paquete,
            "revision": self.revision,
            "descartes": self.descartes,
            "resumen": self.resumen,
            "informe": self.informe,
        }


# ── Bloques de las páginas ───────────────────────────────────────────────────

@dataclass
class _Bloque:
    pagina: int
    tipo: str
    texto: str | None
    katex: str | None
    pasos: list[dict]
    respuesta: str | None
    parafraseado: bool
    alternativas: bool
    grafico: dict | None


_RE_TERMINO_ALGEBRAICO = re.compile(r"t[ée]rminos? algebraicos?|expresi[oó]n(es)? algebraicas?|parte (literal|variable)", re.I)
_RE_TEMA_TERMINOS = re.compile(r"t[ée]rminos? algebraicos?|expresiones algebraicas", re.I)


def _capitulo_de_terminos(bloques: list) -> bool:
    """El TEMA del capítulo (títulos y subtítulos) es el término algebraico. No
    basta con que una definición lo mencione: «Valor numérico: … reemplazar
    las expresiones algebraicas…» es de otro tema (cap. 10)."""
    return any(b.tipo in ("titulo", "subtitulo") and _RE_TEMA_TERMINOS.search(b.texto or "") for b in bloques)


TERMINO_PROPIO = "6a^{3}b^{2}"  # término del sistema para un capítulo de teoría sin términos legibles
_RE_MATEMATICA_EN_LINEA = re.compile(r"\$\$?([^$]+?)\$?\$")


def _bloques(paginas: list[dict]) -> list[_Bloque]:
    salida: list[_Bloque] = []
    for pagina in paginas:
        if not isinstance(pagina, dict):
            continue
        if pagina.get("tipo_pagina") in ("portada", "indice", "solucionario"):
            continue
        numero = pagina.get("pagina") if isinstance(pagina.get("pagina"), int) else 0
        for b in pagina.get("bloques") or []:
            if not isinstance(b, dict):
                continue
            texto, katex = b.get("texto"), b.get("katex")
            if not (isinstance(katex, str) and katex.strip()) and isinstance(texto, str) and "$" in texto:
                # El modelo a veces deja la fórmula en el texto («los términos
                # $8x^{a+2}$ y $-3x^{10}$…») y el campo katex vacío.
                trozos = [t.strip() for t in _RE_MATEMATICA_EN_LINEA.findall(texto) if t.strip()]
                if trozos:
                    katex = " ; ".join(trozos)
                    texto = _RE_MATEMATICA_EN_LINEA.sub(lambda m: m.group(1), texto).replace("$", "")
            pasos = [p for p in (b.get("pasos") or []) if isinstance(p, dict)]
            # T35: matemática en el texto con símbolos Unicode, expresión de partida
            # como primer paso, frases en el campo de la fórmula (gemini-2.5-flash-lite).
            texto, katex, pasos = rescatar(b.get("tipo", ""), texto, katex, pasos)
            salida.append(_Bloque(
                numero, b.get("tipo", ""), texto, katex,
                pasos,
                b.get("respuesta"), b.get("parafraseado") is True, b.get("alternativas_omitidas") is True,
                b.get("grafico") if isinstance(b.get("grafico"), dict) else None,
            ))
    return salida


_RE_INSTRUCCION = re.compile(r"^\s*(efect[uú]a|calcula|reduce|resuelve|simplifica|halla|ejemplos?|determina|factoriza|"
                             r"desarrolla|multiplica)\s*:?\s*$", re.I)
_RE_PARECE_MATEMATICA = re.compile(r"\d")


def _candidata_katex(b: _Bloque) -> str | None:
    if b.katex:
        return b.katex
    if b.texto and _RE_PARECE_MATEMATICA.search(b.texto) and not re.search(r"[a-zA-Záéíóúñ]{3,}", b.texto):
        return b.texto
    return None


def _dividir_igualdades(texto: str) -> list[str]:
    """«a = b = c» → [a, b, c] (fuera de llaves)."""
    partes, nivel, actual = [], 0, []
    for c in texto:
        if c == "{":
            nivel += 1
        elif c == "}":
            nivel -= 1
        if c == "=" and nivel == 0:
            partes.append("".join(actual))
            actual = []
        else:
            actual.append(c)
    partes.append("".join(actual))
    return [p.strip() for p in partes if p.strip()]


# ── Pistas y voz de un ejercicio aritmético ──────────────────────────────────

_NOMBRE_GRUPO = {"(": "del paréntesis", "[": "del corchete", "{": "de la llave"}


def _terminos_superiores(nodo: object) -> list[object]:
    """Términos de la suma/resta exterior, con su signo («a - b × c» → [a, -(b × c)])."""
    salida: list[object] = []

    def recorrer(n: object, signo: int) -> None:
        if isinstance(n, A.Binaria) and n.op in "+-":
            recorrer(n.izq, signo)
            recorrer(n.der, signo if n.op == "+" else -signo)
        else:
            salida.append((signo, n))

    recorrer(nodo, 1)
    return salida


def _cifras(v: Fraction) -> str:
    n = len(str(abs(v.numerator)))
    return "una cifra" if n == 1 else f"{n} cifras"


def pistas_aritmeticas(nodo: object) -> list[str]:
    """Tres pistas escalonadas: estrategia, un resultado parcial y una comprobación."""
    e = A.estructura(nodo)
    if e.potencias and not e.profundidad:
        p1 = ("Primero calcula las potencias; recuerda que una base negativa con exponente par da un resultado "
              "positivo, y con exponente impar, negativo.")
    elif e.profundidad >= 2:
        p1 = "Empieza por el signo de colección más interno y avanza hacia afuera, respetando la jerarquía."
    elif e.profundidad == 1:
        p1 = "Primero resuelve lo que está dentro de los signos de colección."
    elif e.productos:
        p1 = "Primero haz las multiplicaciones y divisiones, de izquierda a derecha; después, las sumas y restas."
    else:
        p1 = "Junta por un lado los números positivos y por otro los negativos."

    internos = A.grupos_internos(nodo)
    terminos = A.terminos_sumados(nodo)
    potencias = A._potencias(nodo)
    if potencias and not internos:
        pot = potencias[0]
        p2 = f"{como_oracion(A.a_voz(pot))[:-1]} vale {A.numero_en_voz(A.valor(pot))}."
        if pot.exponente == 0:
            p2 = f"Todo número distinto de cero elevado a cero vale 1: {A.a_voz(pot)} vale 1."
        elif pot.exponente < 0:
            p2 = (f"Un exponente negativo invierte la base: {A.a_voz(pot)} vale "
                  f"{A.numero_en_voz(A.valor(pot))}.")
    elif internos:
        g = internos[0]
        p2 = f"Lo que está dentro {_NOMBRE_GRUPO[g.tipo]}, {A.a_voz(g.hijo)}, vale {A.numero_en_voz(A.valor(g))}."
    elif terminos is not None and len(terminos) >= 2:
        positivos = sum((t for t in terminos if t > 0), Fraction(0))
        negativos = sum((t for t in terminos if t < 0), Fraction(0))
        if positivos and negativos:
            p2 = (f"Los positivos suman {A.numero_en_voz(positivos)} y los negativos suman "
                  f"{A.numero_en_voz(negativos)}; ahora réstalos.")
        else:
            p2 = "Todos los números tienen el mismo signo: súmalos y conserva ese signo."
    else:
        valores = [A.numero_en_voz(s * A.valor(t)) for s, t in _terminos_superiores(nodo)]
        if len(valores) >= 2:
            p2 = "Al resolver las multiplicaciones y divisiones te quedan estos términos: " + ", ".join(valores[:-1]) + \
                 f" y {valores[-1]}."
        else:
            p2 = "Resuelve las operaciones de izquierda a derecha, con cuidado con los signos."

    v = A.valor(nodo)
    if v == 0:
        p3 = "Revisa los signos al final: los términos se compensan."
    elif v.denominator != 1:
        p3 = f"El resultado es una fracción {'negativa' if v < 0 else 'positiva'}; simplifícala al final."
    else:
        p3 = f"Comprueba: el resultado es un número {'negativo' if v < 0 else 'positivo'} de {_cifras(v)}."
    return [p1, p2, p3]


PISTAS_PLANTILLA = [
    "Primero mira qué operaciones hay y en qué orden se resuelven.",
    "Resuelve los signos de colección y luego las multiplicaciones y divisiones.",
    "Termina con las sumas y restas, cuidando cada signo.",
]
PISTAS_GENERALES = [
    "Lee con calma el enunciado y fíjate en qué te piden.",
    "Aplica la regla del método que corresponde a este ejercicio.",
    "Comprueba tu resultado antes de responder.",
]


def _voz_ejercicio(nodo: object) -> str:
    e = A.estructura(nodo)
    if e.sumas_restas + e.productos + e.potencias <= 6:
        return f"Calcula: {A.a_voz(nodo)}."
    if e.grupos:
        return "Calcula la expresión de la pizarra. Empieza por los signos de colección."
    return "Calcula la expresión de la pizarra respetando la jerarquía de las operaciones."


def _es_resultado(nodo: object) -> bool:
    """Un número, con o sin signo, o una fracción de números («\\frac{1}{8}»)."""
    if isinstance(nodo, A.Negativo):
        nodo = nodo.hijo
    if isinstance(nodo, A.Numero):
        return True
    return (isinstance(nodo, A.Binaria) and nodo.simbolo == "\\frac"
            and isinstance(nodo.izq, A.Numero) and isinstance(nodo.der, A.Numero))


def _factores_iguales(nodo: object) -> bool:
    """¿Hay un producto de 3 o más factores iguales, como (3)(3)(3)(3)?"""
    def factores(n: object) -> list[object] | None:
        if isinstance(n, A.Binaria) and n.op == "*":
            izq, der = factores(n.izq), factores(n.der)
            return (izq or [n.izq]) + (der or [n.der])
        return None

    def recorrer(n: object) -> bool:
        f = factores(n)
        if f and len(f) >= 3 and len({A.valor(x) for x in f}) == 1:
            return True
        hijos = [getattr(n, k) for k in ("izq", "der", "hijo", "base") if hasattr(n, k)]
        return any(recorrer(h) for h in hijos)

    return recorrer(nodo)


def _titulo_procedimiento(nodo: object) -> str:
    e = A.estructura(nodo)
    if e.potencias:
        exponentes = [p.exponente for p in A._potencias(nodo)]
        if any(x < 0 for x in exponentes):
            return "Potencias con exponente negativo"
        if any(x == 0 for x in exponentes):
            return "Potencias con exponente cero"
        bases_iguales = len({A.valor(p.base) for p in A._potencias(nodo)}) == 1
        if e.divisiones and e.potencias >= 2 and bases_iguales:
            return "Cociente de potencias de igual base"
        if e.productos and e.potencias >= 2 and bases_iguales:
            return "Producto de potencias de igual base"
        if e.sumas_restas or e.productos or e.profundidad:
            return "Operaciones combinadas con potencias"
        p = A._potencias(nodo)[0]
        if A.valor(p.base) < 0:
            return f"Potencia de base negativa con exponente {'par' if p.exponente % 2 == 0 else 'impar'}"
        return "Calcular una potencia"
    if _factores_iguales(nodo):
        return "Escribir factores iguales como potencia"
    if e.profundidad >= 2:
        return "Signos de colección anidados"
    if e.profundidad == 1 and e.productos:
        return "Operaciones combinadas con signos de colección"
    if e.profundidad == 1:
        return "Suprimir signos de colección"
    if e.productos:
        return "Jerarquía de las operaciones"
    return "Sumar y restar números enteros"


# ── Textos de reglas e introducción ──────────────────────────────────────────

_RE_VINETA = re.compile(r"^\s*(?:[•\-–*]|\d{1,2}[.)]|[a-z][)])\s+")
_PALABRAS_DE_ENLACE = {"a", "al", "con", "de", "del", "el", "en", "la", "las", "lo", "los", "o", "para",
                       "por", "que", "se", "su", "sus", "un", "una", "y", "e", "es", "son", "cuyo", "cuya"}
_NUMEROS_EN_PALABRAS = {"cero": 0, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
                        "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}


_RE_SEMEJANTES = re.compile(r"\\equiv|T_\{?\d|semejante|mism[oa]s? exponentes?|misma parte (literal|variable)", re.I)
_RE_IMPLICA = re.compile(r"\\implies|\\Rightarrow|\\Longrightarrow|⇒|\\to\b")


def _parece_ecuacion(texto: str) -> bool:
    return "=" in texto and ("x" in texto or "ˣ" in texto)


def _puntaje(c: "_Ejercicio") -> int:
    if c.algebra is not None:
        return AL.puntaje(c.algebra)
    return EC.puntaje(c.ecuacion) if c.ecuacion is not None else A.puntaje(c.nodo)


def _katex_enunciado(e: object) -> str:
    if isinstance(e, tuple):
        return f"{e[0].katex()} = {e[1].katex()}"
    return EC.katex(e)


def _titulo_ecuacion(ec: object) -> str:
    izq, der = EC._con_x(ec.izq), EC._con_x(ec.der)
    if izq and der:
        return "Incógnita en los dos miembros"
    if len(izq + der) > 1:
        return "Producto de potencias con la incógnita"
    distintos = {n for n in EC._numeros(ec.izq) + EC._numeros(ec.der) if n > 1}
    if distintos - {EC.base_comun(ec)}:
        return "Escribir los dos miembros con la misma base"
    return "Bases iguales, exponentes iguales"


_TITULOS_PASO_EC = {
    "Escribimos": "Misma base",
    "Aplicamos potencia de potencia": "Potencia de potencia",
    "Multiplicación de bases iguales": "Sumamos los exponentes",
    "Como las bases son iguales": "Igualamos los exponentes",
    "Despejamos": "Resultado",
}


def _largo_procedimiento(pasos: object) -> int:
    return len(EC.pasos(pasos)) + 1 if isinstance(pasos, EC.Ecuacion) else len(pasos)


def _locucion_plantilla(item: object) -> str:
    que = {"reducir": "Reduce la expresión", "factorizar": "Factoriza la expresión"}.get(item.accion)
    if item.tipo == "vieta":
        pregunta = AL.VI.que_pregunta(item.expr)
        return (f"En la ecuación de la pizarra, con los números que te tocaron, calcula "
                f"{pregunta if pregunta != 'el valor pedido' else 'lo que se pide con sus raíces'}.")
    if que is None:
        que = "Resuelve la inecuación" if item.tipo == "inecuacion" else "Resuelve la ecuación"
    previo = f"{item.contexto} " if item.contexto else ""
    return f"{previo}{que} de la pizarra con los números que te tocaron."


def _es_aritmetica(katex: str) -> bool:
    try:
        A.analizar(sanear_katex(A.sin_nombre(_dividir_igualdades(katex)[0])) or "")
        return True
    except (A.ExpresionNoAritmetica, IndexError):
        return False


def _metodo_sistema(c: tuple) -> str | None:
    cad = c[1]
    return cad.item.metodo if isinstance(cad, AL.Cadena) and cad.item.tipo == "sistema" else None


def _metodos_de_sistema(cadenas: list[tuple], elegidas: list[tuple]) -> None:
    """Sistemas (T29): cada método que el libro resuelve (reducción, sustitución,
    igualación) tiene su procedimiento; entra en lugar del más corto de un
    método repetido."""
    for c in cadenas:
        metodo = _metodo_sistema(c)
        if metodo is None or c in elegidas or metodo in {_metodo_sistema(e) for e in elegidas}:
            continue
        repetidos = [e for e in elegidas if _metodo_sistema(e)
                     and sum(_metodo_sistema(o) == _metodo_sistema(e) for o in elegidas) > 1]
        if repetidos:
            elegidas.remove(min(repetidos, key=lambda e: _largo_procedimiento(e[1])))
            elegidas.append(c)


def _otra_igualdad_algebraica(formula: str) -> tuple[str, str, None] | None:
    """Una sola igualdad con letras: el ejemplo es una variante (otros números)."""
    primero = _RE_IMPLICA.split(formula)[0]
    primero = primero if "\\implies" in formula else primero.split("=")[0]
    try:
        v = AL.variante(AL.analizar(primero), 1)
    except AL.NoAlgebraico:
        return None
    if v is None:
        return None
    if v.tipo == "sistema":
        return AL.implicacion_sistema(v)
    if v.tipo == "condicionado":
        return AL.igualdad(v.katex)
    katex = (f"{v.katex} \\implies x = {v.respuesta}" if v.tipo == "ecuacion" and "\\implies" in formula
             else f"{v.katex} = {v.respuesta}" if v.tipo == "expresion" else None)
    if katex is None or not AL.verificar_cadena(katex).ok:
        return None
    voz = (f"{AL.voz_katex(v.katex)} es igual a {AL.voz_katex(v.respuesta)}" if v.tipo == "expresion" else
           f"si {AL.voz_katex(v.katex)}, entonces equis vale {AL.voz_katex(v.respuesta)}")
    return katex, voz, None


def _abc(p: object) -> bool:
    """La app pide al menos una plantilla con los huecos {a}, {b} y {c} (T23)."""
    return {"a", "b", "c"} <= set(p.variables)


def _exponencial(texto: str) -> bool:
    """¿La x está en un exponente? (si no, es una ecuación algebraica)."""
    try:
        EC.analizar(texto)
        return True
    except EC.NoEsEcuacion:
        return False
    except EC.SinSolucion:
        return True


def _medible(c: "_Ejercicio") -> bool:
    return c.nodo is not None or c.ecuacion is not None or c.algebra is not None


def _valor_katex(v) -> str:
    """Resultado para la pizarra: entero o \\frac{n}{d} con su signo."""
    if v.denominator == 1:
        return str(v.numerator)
    signo = "-" if v < 0 else ""
    return f"{signo}\\frac{{{abs(v.numerator)}}}{{{v.denominator}}}"


def _igualdad(nodo) -> tuple[str, str, str]:
    """(KaTeX «expresión = valor», expresión en voz, valor en texto plano)."""
    v = A.valor(nodo)
    return f"{A.a_katex(nodo)} = {_valor_katex(v)}", A.a_voz(nodo), A.formatear(v)


def _oraciones_completas(texto: str) -> list[str]:
    """Oraciones que se sostienen solas: fuera las que anuncian una lista
    («Pero también:») y los restos de una o dos palabras."""
    return [o for o in oraciones(texto)
            if not o.rstrip().endswith(":") and len(re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{2,}", o)) >= 3]


def _titulo_de_regla(texto: str) -> str:
    """La primera frase de la regla, sin cortar a media idea: si es larga, se
    toman hasta 10 palabras y se quitan las de enlace del final."""
    corte = re.split(r"[:;.]|,\s", texto, maxsplit=1)[0].strip()
    palabras = corte.split()
    if len(corte) > 70:
        palabras = palabras[:10]
        while palabras and palabras[-1].lower() in _PALABRAS_DE_ENLACE:
            palabras.pop()
        palabras.append("…")
    return tipo_oracion(" ".join(palabras))


def _titulo_aceptable(titulo: str) -> bool:
    """Al menos dos palabras de verdad, sin cortes a media frase y sin ser una
    condición («Si se tiene…» no es un título)."""
    return (len(re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{3,}", titulo)) >= 2 and not titulo.endswith("…")
            and not re.match(r"^(si|cuando|dado|dados|sea|sean)\b", titulo, re.IGNORECASE)
            # T35: el comienzo de una definición no nombra nada («Se denomina así»).
            and not re.match(r"^(se (denomina|llama|define|aplica)|es aquel|son aquell|es el\b|es la\b|consiste)",
                             titulo, re.IGNORECASE))


def _numeros_mencionados(texto: str) -> set[int]:
    """Números que la regla nombra en palabras («potencias de siete»)."""
    return {n for p, n in _NUMEROS_EN_PALABRAS.items()
            if re.search(rf"\b(?:potencias|tabla|múltiplos|divisores)\s+de\s+{p}\b", texto, re.IGNORECASE) and n >= 2}


def _numeros_en(katex: str) -> set[int]:
    return {int(x) for x in re.findall(r"(?<![\d.,{])\d+(?![\d.,])", katex.replace("{,}", ","))}


# ── Ensamblado ───────────────────────────────────────────────────────────────

@dataclass
class _Ejercicio:
    pagina: int
    katex: str
    nodo: object | None  # árbol aritmético (None si no es aritmético)
    respuesta: str
    dificultad: str
    motivos: list[str] = field(default_factory=list)
    grafico: str | None = None
    ecuacion: object | None = None  # EC.Ecuacion (cap. «Ecuaciones exponenciales»)
    algebra: object | None = None   # AL.Item (expresiones, ecuaciones e inecuaciones con letras)
    instruccion: str | None = None  # «Factoriza:», «Reduce:»… (decide qué se pide)
    propio: bool = False  # escrito por el sistema desde la definición (capítulo de teoría)


@dataclass
class _Generado:
    """Ítem del banco: plantilla o variante concreta; nunca el enunciado del libro."""
    molde: _Ejercicio
    plantilla: object | None          # A.Plantilla | EC.Plantilla
    katex: str | None                 # variante concreta
    respuesta: str | None
    ecuacion: object | None = None
    nodo: object | None = None
    algebra: object | None = None
    nivel: str | None = None  # fijado al repartir el banco generado en niveles

    @property
    def dificultad(self) -> str:
        return self.nivel or self.molde.dificultad

    def puntaje(self) -> int:
        if self.algebra is not None:
            return AL.puntaje(self.algebra)
        if self.nodo is not None:
            return A.puntaje(self.nodo)
        if self.ecuacion is not None:
            return EC.puntaje(self.ecuacion)
        return _puntaje(self.molde) if _medible(self.molde) else 0

    @property
    def enunciado(self) -> str:
        return self.plantilla.enunciado if self.plantilla is not None else self.katex


@dataclass
class _Ensamblador:
    datos: DatosCapitulo
    catalogo: CatalogoCNEB | None
    revision: list[dict] = field(default_factory=list)
    descartes: list[dict] = field(default_factory=list)
    niveles_relativos: bool = False
    factorizacion: bool = False  # capítulo de factorización: las expresiones se factorizan

    def descartar(self, pagina: int, que: str, motivo: str, detalle: str | None = None) -> None:
        # `detalle`: el ítem exacto (su fórmula o el comienzo de su texto), para
        # que quien revisa sepa CUÁL falló (pedido del cliente, 21-12-2026).
        d = {"pagina": pagina, "que": que, "motivo": motivo}
        if detalle:
            d["detalle"] = detalle[:160]
        self.descartes.append(d)

    # ── unidad ──

    def unidad(self, bloques: list[_Bloque], metodos: int, procedimientos: int, ejercicios: int) -> dict:
        d = self.datos
        motivos: list[str] = []
        tema = (d.tema or "").strip()
        if not tema:
            for b in bloques:
                if b.tipo != "titulo" or not b.texto:
                    continue
                t = b.texto.strip()
                if len(re.sub(r"[^A-Za-zÁÉÍÓÚáéíóúÑñ]", "", t)) < 4 or t.lower().strip(" .:") in _TITULOS_IGNORADOS:
                    continue
                if t.isupper() and len(t.split()) == 1:
                    continue  # «ÁLGEBRA», «MATEMÁTICA»: nombre del libro o de la serie, no del tema
                tema = tipo_oracion(t)
                break
            motivos.append("El título del tema se tomó del libro: confírmalo.")
        tema = tema or f"Capítulo {d.numero}"

        competencia, capacidades, desempeno = d.competencia, d.capacidades, d.desempeno
        if self.catalogo is not None and not competencia:
            elegida = next((c for c in self.catalogo.competencias if d.rama in c.ramas_base), None) \
                or self.catalogo.competencias[0]
            competencia = elegida.nombre
            motivos.append("La competencia CNEB se eligió automáticamente por la rama: confírmala.")
        comp = self.catalogo.competencia(competencia) if (self.catalogo is not None and competencia) else None
        if not capacidades:
            capacidades = list(comp.capacidades[:10]) if comp else []
            if capacidades:
                motivos.append("Se marcaron todas las capacidades de la competencia: deja sólo las que trabaja el capítulo.")
        if not desempeno:
            referencia = comp.desempenos_por_grado.get(d.grado, ()) if comp else ()
            desempeno = referencia[0] if referencia else "Desempeño por definir."
            motivos.append("El desempeño se tomó del catálogo para el grado: elige el que corresponde al capítulo.")

        introduccion_bloques = [sanear_voz(b.texto) for b in bloques if b.tipo == "introduccion" and b.texto]
        frases = [f"En este capítulo trabajaremos {tema[0].lower() + tema[1:]}."]
        for texto in introduccion_bloques:
            if texto:
                frases.extend(como_oracion(o) for o in _oraciones_completas(texto)[:2])
            if len(frases) >= 3:
                break
        if metodos:
            frases.append("Primero verás las reglas del tema, cada una con un ejemplo en la pizarra.")
        if procedimientos:
            frases.append("Después resolveremos ejemplos paso a paso y practicarás con ejercicios de tres niveles.")
        if len(frases) < 3:
            frases.append("Al final podrás comprobar lo aprendido con tus propios ejercicios.")
        introduccion = " ".join(frases[:5])
        motivos.append("La introducción se armó automáticamente: revísala y ajústala al tono del colegio.")
        if self.niveles_relativos:
            motivos.append("Los ejercicios del libro eran todos de un nivel parecido: los niveles Básico, Intermedio "
                           "y Avanzado se repartieron de más sencillo a más largo dentro del capítulo. Revísalos.")

        unidad = {
            "rama_disciplinaria": d.rama,
            "competencia_minedu": competencia or "",
            "capacidades_minedu": capacidades or [],
            "desempeno_minedu": desempeno,
            "etapa": (self.catalogo.etapa if self.catalogo is not None else d.etapa),
            "grado_minimo": d.grado,
            "tema": tema[:200],
            "introduccion": introduccion,
            "activo_por_defecto": True,
            "tiene_motor": False,
            "motor_id": None,
        }
        if motivos:
            unidad["revision_humana"] = {"pendiente": True, "motivos": motivos}
        return unidad

    def capacidad(self, capacidades: list[str]) -> str:
        return next((c for c in capacidades if "estrategias" in c.lower()), capacidades[0] if capacidades else "")

    # ── ejemplos encadenados ──

    def cadena(self, b: _Bloque) -> tuple[list[tuple[object, str, str | None]], list[str]] | None:
        """[(árbol, katex, explicación)] de un ejemplo resuelto; recorta donde no cuadra."""
        piezas: list[tuple[str, str | None]] = []
        if b.katex:
            partes = _dividir_igualdades(b.katex)
            if partes and re.fullmatch(r"[A-Z](?:_\{?\w{1,3}\}?)?", partes[0]):
                partes = partes[1:]  # «E = 2^3 + 1 = 9»: «E» es el nombre, no un paso
            piezas.extend((p, None) for p in partes)
        for paso in b.pasos:
            explicacion = paso.get("explicacion")
            for k, p in enumerate(_dividir_igualdades(paso.get("katex") or "")):
                piezas.append((p, explicacion if k == 0 else None))
        if len(piezas) < 2 and not (len(piezas) == 1 and b.respuesta):
            return None
        salida: list[tuple[object, str, str | None]] = []
        motivos: list[str] = []
        valor0: Fraction | None = None
        for k, (texto, explicacion) in enumerate(piezas):
            limpio = sanear_katex(texto)
            try:
                nodo = A.analizar(limpio or "")
            except A.ExpresionNoAritmetica:
                if k == 0:
                    return None
                motivos.append(f"El paso {k + 1} del libro no se pudo leer; el ejemplo se recortó ahí.")
                break
            try:
                v = A.valor(nodo)
            except A.ExpresionNoAritmetica:
                return None
            if valor0 is None:
                valor0 = v
            elif v != valor0:
                motivos.append(f"El paso {k + 1} del libro no cuadraba (posible signo mal leído); "
                               "el ejemplo se recortó ahí y el resultado lo calculó el sistema.")
                break
            if salida and A.a_katex(salida[-1][0]) == A.a_katex(nodo):
                continue
            salida.append((nodo, A.a_katex(nodo), explicacion))
        if not salida or valor0 is None:
            return None
        if not _es_resultado(salida[-1][0]):
            final = A.analizar(A.formatear(valor0)) if valor0.denominator == 1 else None
            if final is None:
                return None
            salida.append((final, A.a_katex(final), "Se opera y se obtiene el resultado."))
        if len(salida) < 2:
            return None
        return salida, motivos

    # ── métodos ──

    def ecuacion_de(self, pagina: int, que: str, texto: str) -> object | None:
        """Ecuación exponencial del libro, o None (con el motivo en «Lo que no entró»)."""
        try:
            ec = EC.analizar(texto)
            EC.resolver(ec)
            if EC.base_comun(ec) is None:
                raise EC.SinSolucion("los números no son potencias de una misma base")
            return ec
        except EC.SinSolucion as e:
            self.descartar(pagina, que, f"la ecuación no tiene solución exacta ({e}): revisa el enunciado, "
                           "puede ser una errata del libro", texto)
        except EC.NoEsEcuacion as e:
            self.descartar(pagina, que, f"no se pudo leer como ecuación ({e})", texto)
        return None

    def cadena_ecuacion(self, b: _Bloque) -> tuple[list[str], str, Fraction] | None:
        """«3^{x} = 3^{2} ⇒ x = 2»: todos los enunciados con la misma solución."""
        textos = [b.katex] if b.katex else []
        if b.pasos:
            textos.append(" \\implies ".join(p.get("katex") or "" for p in b.pasos if isinstance(p, dict)))
        for crudo in textos:
            limpio = sanear_katex(crudo or "")
            if not limpio or not _parece_ecuacion(limpio):
                continue
            partes = [t.strip() for t in _RE_IMPLICA.split(limpio) if t.strip()]
            try:
                enunciados = [EC.analizar_enunciado(t) for t in partes]
                if not isinstance(enunciados[0], EC.Ecuacion) or EC.base_comun(enunciados[0]) is None:
                    continue
                x = EC.resolver(enunciados[0])
                if any(EC.resolver(e) != x for e in enunciados[1:]):
                    continue
            except (EC.NoEsEcuacion, EC.SinSolucion):
                continue
            katex = [_katex_enunciado(e) for e in enunciados]
            if not (isinstance(enunciados[-1], tuple) and enunciados[-1][0] == EC.Lineal(a=Fraction(1))):
                katex.append(f"x = {EC._num(x)}")
            return katex, EC.voz(enunciados[0]), x
        return None

    def metodos(self, bloques: list[_Bloque]) -> list[dict]:
        candidatos: list[tuple[_Bloque, list[_Bloque]]] = []
        actual: tuple[_Bloque, list[_Bloque]] | None = None
        abierta = False  # la regla anterior terminaba en «:» y anuncia una lista
        for b in bloques:
            if b.tipo in ("regla", "definicion") and b.texto:
                if actual is not None and abierta and not actual[1] and len(b.texto) <= 160:
                    actual[0].texto = (actual[0].texto or "").rstrip() + " " + b.texto.strip()
                    continue
                if actual is not None and not actual[1] and re.match(r"^\s*(siendo|donde|con|si|para)\b|^\s*[a-záéíóúñ]", b.texto):
                    # «siendo: a ∈ R⁺ − {1}»: condición de la regla anterior, no
                    # una regla nueva (cap. 4: se quedaba con los ejemplos del teorema).
                    continue
                abierta = b.texto.rstrip().endswith(":")
                actual = (b, [])
                candidatos.append(actual)
            elif actual is not None and b.tipo in ("ejemplo_resuelto", "ejercicio") and b.pagina - actual[0].pagina <= 1:
                # Sólo ejemplos de la misma página o la siguiente: más lejos suelen
                # ser de otra regla (informe del cliente: «Potencias de siete» con
                # una fórmula de fracciones).
                actual[1].append(b)

        metodos: list[dict] = []
        vistos: set[str] = set()
        for regla, ejemplos in candidatos:
            if regla.katex and AL.IN.regla_de_definicion(regla.katex) is not None:
                # «⟨a; b⟩ = {x ∈ ℝ / a < x < b}»: la regla con letras (comprobada con
                # varios números) y un ejemplo propio con el mismo tipo de extremos.
                metodo = self.metodo_intervalo(regla, bloques)
                if metodo is not None and metodo["titulo"].lower() not in vistos:
                    vistos.add(metodo["titulo"].lower())
                    metodo["orden"] = len(metodos) + 1
                    metodos.append(metodo)
                elif metodo is None:
                    self.descartar(regla.pagina, "regla", "no se pudo comprobar la definición del intervalo", regla.katex)
                if len(metodos) >= MAX_METODOS:
                    break
                continue
            if regla.katex and AL.VV.tiene_raices(regla.katex):
                # «x₁ + x₂ = −b/a»: la regla general se comprueba con letras y el
                # ejemplo es uno del capítulo que pregunta lo mismo.
                metodo = self.metodo_vieta(regla, bloques)
                if metodo is not None and metodo["titulo"].lower() not in vistos:
                    vistos.add(metodo["titulo"].lower())
                    metodo["orden"] = len(metodos) + 1
                    metodos.append(metodo)
                elif metodo is None:
                    self.descartar(regla.pagina, "regla", "no se encontró un ejemplo del capítulo que use esta regla",
                                   regla.katex)
                if len(metodos) >= MAX_METODOS:
                    break
                continue
            igualdades: list[tuple[str, str, str | None]] = []
            if regla.katex:
                # La regla trae su propio ejemplo con letras («3x² + 5x² = 8x²»).
                igualdades.extend(AL.igualdades_de_regla(regla.katex)[:2])
            for b in ejemplos:
                if len(igualdades) >= 2:
                    break
                ec = self.cadena_ecuacion(b)
                if ec is not None:
                    katex, hablado, x = ec
                    igualdades.append((" \\implies ".join(katex), hablado, A.formatear(x)))
                    if len(igualdades) >= 2:
                        break
                    continue
                algebraica = AL.igualdad(b.katex) if b.katex and not _es_aritmetica(b.katex) else None
                if algebraica is not None:
                    igualdades.append(algebraica)
                elif b.tipo == "ejemplo_resuelto":
                    r = self.cadena(b)
                    if r and not r[1]:
                        igualdades.append(_igualdad(r[0][0][0]))
                else:
                    crudo = _candidata_katex(b)
                    limpio = sanear_katex(A.sin_nombre(crudo) if crudo else crudo)
                    try:
                        igualdades.append(_igualdad(A.analizar(limpio or "")))
                    except A.ExpresionNoAritmetica:
                        continue
                if len(igualdades) >= 2:
                    break
            if not igualdades:
                continue
            texto = _RE_VINETA.sub("", (regla.texto or "").strip().strip("“”\"«»").strip())
            texto = re.sub(r"[“”«»]", "", texto)
            mencionados = _numeros_mencionados(texto)
            coherentes = [i for i in igualdades if not mencionados or mencionados & _numeros_en(i[0])]
            dudosa = not coherentes
            igualdades = coherentes or igualdades
            encabezado = re.match(r"^([A-ZÁÉÍÓÚÑ0-9 ,()]{8,}?)[.:]\s+(.*)$", texto)
            if encabezado:
                titulo, cuerpo = tipo_oracion(encabezado.group(1)), encabezado.group(2)
            else:
                cuerpo = texto
                titulo = _titulo_de_regla(texto)
            algebraico = igualdades[0][2] is None
            es_ecuacion = "\\implies" in igualdades[0][0] and not algebraico
            if not _titulo_aceptable(titulo) and es_ecuacion:
                titulo = "Igualdad de potencias de la misma base"
            if not _titulo_aceptable(titulo) and algebraico:
                try:
                    titulo = AL.titulo(AL.analizar(_RE_IMPLICA.split(igualdades[0][0])[0].split("=")[0]
                                                   if "\\implies" not in igualdades[0][0] else
                                                   _RE_IMPLICA.split(igualdades[0][0])[0]))
                except AL.NoAlgebraico:
                    pass
            if not _titulo_aceptable(titulo):
                try:
                    titulo = _titulo_procedimiento(A.analizar(igualdades[0][0].rsplit("=", 1)[0]))
                except A.ExpresionNoAritmetica:
                    titulo = titulo.rstrip("…").strip() or "Regla del tema"
            voz = sanear_voz(cuerpo)
            if not voz or titulo.lower() in vistos:
                if not voz:
                    self.descartar(regla.pagina, "regla", "la regla tenía notación que no se pudo leer en voz alta",
                                   texto[:80])
                continue
            vistos.add(titulo.lower())
            frases = [como_oracion(o) for o in _oraciones_completas(voz)][:3]
            for relleno in ("Observa la regla escrita en la pizarra.", "Fíjate en el ejemplo de la pizarra."):
                if len(frases) < 2:
                    frases.append(relleno)
            if len(igualdades) == 1 and es_ecuacion:
                otra = EC.variante(EC.analizar(_RE_IMPLICA.split(igualdades[0][0])[0].strip()), 1)
                if otra is not None:
                    ec_otra = EC.analizar(otra[0])
                    igualdades.append((f"{EC.katex(ec_otra)} \\implies x = {EC._num(otra[1])}", EC.voz(ec_otra),
                                       A.formatear(otra[1])))
            if len(igualdades) == 1 and algebraico:
                otra = _otra_igualdad_algebraica(igualdades[0][0])
                if otra is not None:
                    igualdades.append(otra)
            if len(igualdades) == 1 and not es_ecuacion and not algebraico:
                # Una sola igualdad: el ejemplo es una variante calculada, para
                # que la pizarra no repita la fórmula (informe del cliente).
                try:
                    variante = A.variar(A.analizar(igualdades[0][0].rsplit("=", 1)[0]), 1)
                    if (variante is not None and _igualdad(variante)[0] != igualdades[0][0]
                            and (not mencionados or mencionados & _numeros_en(_igualdad(variante)[0]))):
                        igualdades.append(_igualdad(variante))
                except A.ExpresionNoAritmetica:
                    pass
            if algebraico and (len(igualdades) < 2 or igualdades[0][0] == igualdades[1][0]):
                self.descartar(regla.pagina, "regla", "no se encontró un segundo ejemplo distinto de la fórmula",
                               igualdades[0][0])
                continue
            formula = igualdades[0][0]
            ejemplo, voz_ejemplo, ejemplo_valor = igualdades[1] if len(igualdades) > 1 else igualdades[0]
            motivos = ["La fórmula de la pizarra es un ejemplo verificado del libro. Si prefieres la regla general con "
                       "letras, escríbela en el campo «Fórmula de la pizarra» de este método."]
            if dudosa:
                motivos.append("El ejemplo no usa los números que menciona la regla: comprueba que le corresponde.")
            metodos.append({
                "orden": len(metodos) + 1,
                "titulo": titulo[:200],
                "explicacion_avatar": " ".join(frases),
                "formula_katex": formula,
                "ejemplo_katex": ejemplo,
                "locucion_avatar": (f"Por ejemplo, {voz_ejemplo}." if ejemplo_valor is None else
                                    f"Por ejemplo, si {voz_ejemplo}, entonces equis vale "
                                    f"{EC.numero_hablado(Fraction(ejemplo_valor))}." if es_ecuacion else
                                    f"Por ejemplo, {voz_ejemplo} da {A.numero_en_voz(ejemplo_valor)}."),
                "grafico_svg": None,
                "revision_humana": {"pendiente": True, "motivos": motivos},
            })
            if len(metodos) >= MAX_METODOS:
                break
        if not metodos:
            metodos.extend(self.metodos_de_definiciones(bloques))
        return metodos

    def metodo_intervalo(self, regla: _Bloque, bloques: list[_Bloque]) -> dict | None:
        """Definición de un tipo de intervalo: la regla «condición ⟹ x ∈ I» con
        letras y un ejemplo propio (variante de un ejercicio del capítulo del mismo
        tipo, o, si no hay, uno con números del sistema)."""
        regla_formula = AL.IN.regla_de_definicion(regla.katex)
        if regla_formula is None or not AL.verificar_cadena(regla_formula).ok:
            return None
        forma = AL.IN.forma_de_regla(regla_formula)
        ejemplo = None
        for b in bloques:
            katex = b.katex or _candidata_katex(b)
            if b.tipo not in ("ejemplo_resuelto", "ejercicio") or not katex:
                continue
            try:
                item = AL.analizar(katex, b.texto)
            except AL.NoAlgebraico:
                continue
            if item.tipo == "intervalo" and AL.IN.clase(item.expr) == "desigualdad" and \
                    AL.IN.forma_de_conjunto(item.valor) == forma:
                ejemplo = AL.variante(item, 2) or AL.variante(item, 1) or None  # distinto del banco
                if ejemplo is not None:
                    break
        propio = ejemplo is None
        if propio:
            texto_ejemplo = AL.IN.ejemplo_de_forma(forma)
            if texto_ejemplo is None:
                return None
            try:
                ejemplo = AL.IN.item_desigualdad(texto_ejemplo)
            except AL.ErrorVerificacion:
                return None
        formula_ejemplo = f"{ejemplo.katex} \\implies x \\in {ejemplo.respuesta}"
        if not AL.verificar_cadena(formula_ejemplo).ok:
            return None
        texto = sanear_voz(_RE_VINETA.sub("", (regla.texto or "").strip())) or ""  # T35: regla sólo con fórmula
        titulo = re.split(r"[:.;]", texto)[0].strip() or "Intervalo"
        titulo = re.sub(r",?\s*si\s+x\b.*$", "", titulo).strip() or "Intervalo"
        # «desde a, incluyendo a»: la «a» final se lee como preposición → «desde a (incluido)».
        titulo = re.sub(r",\s*incluyendo\s+([a-z])$", " (incluido)", titulo)
        titulo = re.sub(r",\s*sin\s+incluir\s+([a-z])$", " (sin incluir)", titulo)
        frases = [como_oracion(o) for o in _oraciones_completas(texto)][:2] if texto else []
        frases = frases or [f"{tipo_oracion(titulo)}."]
        frases.append("Con menor que, el extremo queda abierto y no se incluye; con menor o igual, queda cerrado y "
                      "sí se incluye." if not (forma[0] or forma[1]) else
                      "El infinito no es un número: por ese lado el intervalo siempre queda abierto.")
        return {
            "orden": 0,
            "titulo": tipo_oracion(titulo)[:200],
            "explicacion_avatar": " ".join(frases[:3]),
            "formula_katex": regla_formula,
            "ejemplo_katex": formula_ejemplo,
            "locucion_avatar": f"Por ejemplo, si {AL.voz_katex(ejemplo.katex)}, equis pertenece a "
                               f"{AL.IN.voz_conjunto(ejemplo.valor, AL.voz_katex)}.".replace(" a el ", " al "),
            "grafico_svg": None,
            "revision_humana": {"pendiente": True, "motivos": [
                "La fórmula de la pizarra es la definición del libro escrita como regla, comprobada con varios "
                "números; el ejemplo es " + ("del sistema" if propio else "una variante de un ejercicio del libro")
                + ", con la respuesta comprobada."]},
        }

    def metodo_vieta(self, regla: _Bloque, bloques: list[_Bloque]) -> dict | None:
        """Suma o producto de raíces: la regla del libro sobre la forma general
        (comprobada con letras) y un ejemplo del capítulo con la misma pregunta."""
        partes = AL.dividir_igualdades(AL.VI.normalizar(regla.katex or ""))
        if len(partes) != 2:
            return None
        lado = re.sub(r"\s+", "", partes[0])
        forma = {"x_1+x_2": AL.VI.SUMA, "x_1\\cdotx_2": AL.VI.PRODUCTO, "x_1x_2": AL.VI.PRODUCTO}.get(lado)
        if forma is None:
            return None
        regla_general = f"a x^2 + b x + c = 0;\\ {forma} \\implies {forma} = {AL.separar_letras(partes[1].strip())}"
        if not AL.verificar_cadena(regla_general).ok:
            return None
        ejemplos: list[object] = []
        for b in sorted(bloques, key=lambda b: b.tipo != "ejemplo_resuelto"):
            katex = b.katex or _candidata_katex(b)  # la lectura del modelo deja la fórmula en el texto
            if b.tipo not in ("ejemplo_resuelto", "ejercicio") or not katex:
                continue
            try:
                item = AL.analizar(katex, b.texto)
            except AL.NoAlgebraico:
                continue
            if item.tipo == "vieta" and not item.expr.es_condicion and re.sub(r"\s+", "", AL.VI.lado(item.expr)) == \
                    re.sub(r"\s+", "", forma):
                ejemplos.append(item)
                break
        if not ejemplos:
            return None
        otro = AL.variante(ejemplos[0], 1)
        ejemplo = otro or ejemplos[0]
        formula_ejemplo = f"{ejemplo.katex} \\implies {forma} = {ejemplo.respuesta}"
        if not AL.verificar_cadena(formula_ejemplo).ok:
            return None
        titulo = AL.titulo(ejemplo)
        voz = sanear_voz(_RE_VINETA.sub("", (regla.texto or "").strip()))
        frases = [como_oracion(o) for o in _oraciones_completas(voz)][:2] if voz else []
        frases.append("Se cumple en toda ecuación cuadrática a x al cuadrado más b x más c igual a cero, con a "
                      "distinto de cero.")
        que = "la suma de sus raíces" if forma == AL.VI.SUMA else "el producto de sus raíces"
        ecuacion = AL.voz_katex(ejemplo.katex.split(";")[0])
        return {
            "orden": 0,
            "titulo": titulo[:200],
            "explicacion_avatar": " ".join(frases),
            "formula_katex": regla_general,
            "ejemplo_katex": formula_ejemplo,
            "locucion_avatar": f"Por ejemplo, en la ecuación {ecuacion}, {que} es {AL.voz_katex(ejemplo.respuesta)}.",
            "grafico_svg": None,
            "revision_humana": {"pendiente": True, "motivos": [
                "La fórmula de la pizarra es la regla del libro, comprobada con letras; el ejemplo es "
                + ("una variante de un ejercicio del libro" if otro is not None else "un ejemplo del libro")
                + ", con la respuesta comprobada."]},
        }

    def metodos_de_definiciones(self, bloques: list[_Bloque]) -> list[dict]:
        """Capítulo de teoría (p. ej. «Expresiones algebraicas»): el método se
        deriva de la definición de término algebraico: coeficiente por parte
        variable, con un ejemplo propio (otros números).

        El término puede venir de cualquier bloque (la lectura real separa
        «Ejemplo:», «7x» y la definición en bloques distintos). Si el capítulo
        define el término algebraico pero no queda ninguno legible, el sistema
        usa uno propio."""
        definicion = next((b for b in bloques if b.tipo in ("definicion", "regla") and b.texto
                           and _RE_TERMINO_ALGEBRAICO.search(b.texto)), None) \
            or next((b for b in bloques if b.tipo in ("definicion", "regla") and b.texto and b.katex), None)
        de_teoria = _capitulo_de_terminos(bloques)
        terminos: list[str] = []
        for b in sorted(bloques, key=lambda b: b.tipo not in ("definicion", "regla")):
            if not de_teoria and not (b.tipo in ("definicion", "regla") and b.texto):
                continue
            crudo = (_candidata_katex(b) if de_teoria else b.katex) or ""
            for trozo in re.split(r";|\\quad|,", crudo):
                if trozo.strip() and trozo.strip() not in terminos:
                    terminos.append(trozo.strip())
        if de_teoria:
            terminos.append(TERMINO_PROPIO)
        metodos: list[dict] = []
        usados: set[str] = set()
        for trozo in terminos:
            forma = AL.descomponer_termino(trozo)
            otro = AL.otro_termino(trozo)
            ejemplo = AL.descomponer_termino(otro) if otro else None
            if forma is None or ejemplo is None or forma[0] in usados:
                continue
            usados.add(forma[0])
            texto = re.sub(r"[“”«»]", "", (definicion.texto if definicion else "").strip())
            encabezado = re.match(r"^([^:.]{4,60})[:.]\s*(.*)$", texto)
            titulo = tipo_oracion(encabezado.group(1)) if encabezado else _titulo_de_regla(texto) if texto else ""
            if not _titulo_aceptable(titulo) or _RE_TERMINO_ALGEBRAICO.search(titulo):
                titulo = "Partes de un término algebraico"
            voz = sanear_voz(encabezado.group(2) if encabezado else texto) or ""
            frases = [como_oracion(o) for o in _oraciones_completas(voz)][:3]
            while len(frases) < 2:
                frases.append("Observa en la pizarra el coeficiente y la parte variable." if not frases else
                              "El coeficiente es el número y la parte variable, las letras con sus exponentes.")
            propio = trozo == TERMINO_PROPIO
            metodos.append({
                "orden": len(metodos) + 1,
                "titulo": titulo[:200],
                "explicacion_avatar": " ".join(frases),
                "formula_katex": forma[0],
                "ejemplo_katex": ejemplo[0],
                "locucion_avatar": f"Por ejemplo, {ejemplo[1]}.",
                "grafico_svg": None,
                "revision_humana": {"pendiente": True, "motivos": [
                    ("Método escrito por el sistema a partir de la definición de término algebraico (el libro no "
                     "trae un término que se pudiera leer): revisa la fórmula y el ejemplo." if propio else
                     "Método derivado de la definición del libro (capítulo de teoría): la fórmula muestra el "
                     "coeficiente por la parte variable; el ejemplo usa otros números.")]},
            })
            if len(metodos) >= 2:
                break
        return metodos

    # ── procedimientos ──

    def ecuacion_de_ejemplo(self, b: _Bloque) -> object | None:
        """El enunciado de un ejercicio resuelto que es una ecuación exponencial."""
        textos = [b.katex] if b.katex else []
        if b.pasos and isinstance(b.pasos[0], dict):
            textos.append(b.pasos[0].get("katex"))
        if b.texto and ":" in b.texto:
            textos.append(b.texto.split(":", 1)[1])
        for crudo in textos:
            limpio = sanear_katex(crudo or "")
            if not limpio or not _parece_ecuacion(limpio):
                continue
            primero = _RE_IMPLICA.split(limpio)[0].strip()
            try:
                ec = EC.analizar(primero)
                EC.resolver(ec)
                if EC.base_comun(ec) is not None:
                    return ec
            except (EC.NoEsEcuacion, EC.SinSolucion):
                continue
        return None

    def procedimiento_ecuacion(self, b: _Bloque, ec: object, capacidad: str, banco: list[_Ejercicio],
                               usados_en_ahora: set[str], titulos: dict[str, int]) -> dict | None:
        titulo = _titulo_ecuacion(ec)
        titulos[titulo] = titulos.get(titulo, 0) + 1
        if titulos[titulo] > 1:
            titulo = f"{titulo} ({titulos[titulo]})"
        pasos = []
        for k, paso in enumerate(EC.pasos(ec), start=1):
            corto = next((t for inicio, t in _TITULOS_PASO_EC.items() if paso.explicacion.startswith(inicio)), f"Paso {k}")
            pasos.append({"orden": k, "titulo": corto, "formula_katex": paso.katex, "locucion_avatar": paso.voz})
        ahora = None
        for desplazamiento in (1, 2, 3):
            ahora = EC.variante(ec, desplazamiento)
            if ahora is not None:
                break
        motivos: list[str] = []
        if ahora is None:
            # Una variante de otro ejercicio del libro (nunca su enunciado literal).
            for e in banco:
                if e.ecuacion is None or e.katex in usados_en_ahora or e.katex == EC.katex(ec):
                    continue
                v = EC.variante(e.ecuacion, 1)
                if v is not None:
                    usados_en_ahora.add(e.katex)
                    ahora = v
                    motivos.append("El «Ahora tú» es una variante de un ejercicio del libro: revísalo.")
                    break
            if ahora is None:
                self.descartar(b.pagina, "ejemplo resuelto", "no se encontró un «Ahora tú» con respuesta exacta", EC.katex(ec))
                return None
        if b.respuesta:
            try:
                if Fraction(re.sub(r"^\s*x\s*=\s*", "", b.respuesta).strip()) != EC.resolver(ec):
                    motivos.append("La respuesta impresa en el libro no coincide con la calculada: revisa el enunciado.")
            except (ValueError, ZeroDivisionError):
                pass
        motivos.append("Los pasos los escribió el sistema con el método del libro (misma base, igualar exponentes): "
                       "compáralos con la resolución del libro.")
        proc = {
            "orden": 0,
            "titulo": titulo,
            "dificultad": EC.dificultad(ec),
            "capacidad_asociada": capacidad,
            "enunciado_katex": EC.katex(ec),
            "grafico_svg": None,
            "introduccion_avatar": "Vamos a resolver esta ecuación paso a paso. " + EC.pistas(ec)[0],
            "pasos": pasos,
            "ahora_tu": {
                "enunciado_katex": ahora[0],
                "respuesta_correcta": A.formatear(ahora[1]),
                "pista": EC.pistas(EC.analizar(ahora[0]))[0],
            },
            "revision_humana": {"pendiente": True, "motivos": motivos},
        }
        return proc

    def instruccion(self, b: _Bloque) -> str | None:
        """Lo que pide el ejercicio («Factoriza:»…). En un capítulo de
        factorización, una expresión sin instrucción se factoriza."""
        if b.texto and re.search(r"factori|reduce|efect|desarroll|multiplic|resuelve|simplifica", b.texto, re.I):
            return b.texto
        return "Factoriza" if self.factorizacion else b.texto

    def con_conjuntos_previos(self, katex: str | None, texto: str | None) -> str | None:
        """Intervalos: «Del problema anterior, halla (A ∪ B) − (A ∩ B)» usa los
        conjuntos A y B del ejemplo anterior (se copian al enunciado)."""
        if not katex or not AL.IN.es_tema(katex, texto):
            return katex
        definiciones = [p for p in AL.IN.canonico(katex).split(";\\ ") if re.match(r"^\s*[A-Z]\s*=", p)]
        if definiciones:
            self._conjuntos_previos = definiciones
            return katex
        usados = set(re.findall(r"(?<![A-Za-z\\])[A-Z](?![A-Za-z])", re.sub(r"\\[A-Za-z]+(\{[^}]*\})?", " ", katex)))
        previos = getattr(self, "_conjuntos_previos", [])
        nombres = {p.split("=")[0].strip() for p in previos}
        if usados and usados <= nombres and re.search(r"\banterior\b", texto or "", re.I):
            return ";\\ ".join(previos + [katex])
        return katex

    def cadena_algebra(self, b: _Bloque) -> object | None:
        """Ejemplo resuelto con letras: los pasos del libro (el cliente autoriza
        copiar procedimientos), comprobados con SymPy."""
        piezas: list[tuple[str, str | None]] = []
        katex_intervalo = self.con_conjuntos_previos(b.katex, b.texto)
        if katex_intervalo and AL.IN.armar(katex_intervalo, b.texto) is not None:
            # Intervalos: los pasos del libro si todos se comprueban (si no, los escribe el sistema).
            pasos_libro = [(p.get("katex") or "", p.get("explicacion")) for p in b.pasos if isinstance(p, dict)]
            try:
                return AL.cadena([(katex_intervalo, None)] + pasos_libro, b.texto)
            except AL.NoAlgebraico:
                return None
        if b.katex and AL.VI.armar(b.katex, b.texto, AL.preparar) is not None:
            # Raíces de una cuadrática: la pregunta está en el texto; los pasos del
            # libro se usan si todos se comprueban (si no, los escribe el sistema).
            pasos_libro = [(p.get("katex") or "", p.get("explicacion")) for p in b.pasos if isinstance(p, dict)]
            try:
                return AL.cadena([(b.katex, None)] + pasos_libro, b.texto)
            except AL.NoAlgebraico:
                return None
        if b.katex and AL.SI.es_sistema(AL.SI.normalizar(b.katex.strip())):
            try:
                return AL.cadena([(b.katex, None)], b.texto)  # los pasos los escribe el sistema
            except AL.NoAlgebraico:
                return None
        if b.katex:
            semejantes = (AL.exponentes_iguales(b.katex)
                          if _RE_SEMEJANTES.search(b.katex + " " + (b.texto or "")) else [])
            piezas.extend((p, None) for p in (semejantes[:1] or AL.piezas(b.katex)))
        for paso in b.pasos:
            if not isinstance(paso, dict):
                continue
            for k, p in enumerate(AL.piezas(paso.get("katex") or "")):
                piezas.append((p, paso.get("explicacion") if k == 0 else None))
        if not piezas:
            return None
        try:
            return AL.cadena(piezas, self.instruccion(b))
        except AL.NoAlgebraico:
            return None

    def cadenas_generadas(self, banco: list[_Ejercicio], cuantas: int,
                          vistos: set[str] | None = None) -> list[tuple]:
        """Capítulo con pocos ejemplos resueltos: el procedimiento lo escribe el
        sistema sobre una VARIANTE de un ejercicio del libro (pasos estándar).
        `vistos` (se actualiza) evita repetir una variante ya usada."""
        salida: list[tuple] = []
        vistos = set() if vistos is None else vistos
        for c, desplazamiento in [(c, d) for d in (4, 5, 6, 7, 8, 9) for c in banco]:
            if len(salida) >= cuantas:
                break
            if c.algebra is None:
                continue
            v = AL.variante(c.algebra, desplazamiento, c.instruccion)
            if v is None or v.katex in vistos:
                continue
            v.contexto = c.algebra.contexto
            pasos = AL.pasos_generados(v)
            if not pasos:
                continue
            vistos.add(v.katex)
            cad = AL.Cadena(v, pasos, ["Procedimiento escrito por el sistema (el libro no trae suficientes ejemplos "
                                       "resueltos) sobre " + ("un ejercicio propio, derivado de la definición"
                                                              if c.propio else "una variante de un ejercicio del libro")
                                       + ": revisa los pasos."])
            bloque = _Bloque(c.pagina, "ejemplo_resuelto", c.instruccion, v.katex, [], None, False, False, None)
            salida.append((bloque, cad, cad.motivos))
        return salida

    def procedimiento_algebra(self, b: _Bloque, cad: object, capacidad: str, usados_en_ahora: set[str],
                              titulos: dict[str, int]) -> dict | None:
        item = cad.item
        if _RE_SEMEJANTES.search((b.katex or "") + " " + (b.texto or "")):
            item.contexto = AL.CONTEXTO_SEMEJANTES
        titulo = ("Hallar el exponente en términos semejantes" if item.contexto == AL.CONTEXTO_SEMEJANTES
                  else AL.titulo(item))
        pasos = []
        for k, (formula, explicacion) in enumerate(cad.pasos, start=1):
            expl = sanear_voz(explicacion) if explicacion else None
            final = k == len(cad.pasos)
            if final:
                cierre = (f"El resultado es {AL.voz_katex(item.respuesta)}." if item.tipo in ("expresion", "vieta") else
                          f"El resultado es {AL.IN.voz_resultado(item.expr, AL.voz_katex)}." if item.tipo == "intervalo" else
                          f"La solución es {AL.voz(item.valor)}.")
            elif item.tipo == "intervalo":
                cierre = como_oracion(AL.IN.voz_paso(formula, item.expr, AL.voz_katex).rstrip(", "))
            else:
                dicho = AL.voz_katex(AL.dividir_igualdades(formula)[-1] if item.tipo == 'expresion' else formula)
                cierre = f"Nos queda {dicho.rstrip(', ')}."
            locucion = f"{como_oracion(expl)} {cierre}" if expl else cierre
            if len(locucion) > LA.PASO_EXPLICA:
                # T34: la pizarra ya muestra la expresión; leerla entera (paréntesis
                # a paréntesis) no cabe en el paso de la app. Se dice sin leerla.
                corto = ("El resultado es el que ves en la pizarra." if final
                         else "Nos queda lo que ves en la pizarra.")
                locucion = (f"{ajustar_voz(como_oracion(expl), LA.PASO_EXPLICA - len(corto) - 1)} {corto}"
                            if expl else corto)
            titulo_paso = (tipo_oracion(expl.rstrip(".")) if expl and len(expl) <= 90 else
                           "Resultado" if final else f"Paso {k}")
            pasos.append({"orden": k, "titulo": titulo_paso[:200], "formula_katex": formula, "locucion_avatar": locucion})
        ahora = None
        for d in (1, 2, 3, 4):
            v = AL.variante(item, d, self.instruccion(b))
            if v is not None and v.katex not in usados_en_ahora:
                ahora = v
                usados_en_ahora.add(v.katex)
                break
        if ahora is None:
            self.descartar(b.pagina, "ejemplo resuelto", "no se encontró un «Ahora tú» con respuesta exacta", item.katex)
            return None
        titulos[titulo] = titulos.get(titulo, 0) + 1
        if titulos[titulo] > 1:
            titulo = f"{titulo} ({titulos[titulo]})"
        que = {"reducir": "reducir esta expresión", "factorizar": "factorizar esta expresión",
               "calcular": (f"hallar {item.expr.parametro}" if item.tipo == "vieta" and item.expr.es_condicion else
                            "calcular el valor que se pide" if item.tipo == "condicionado" else
                            AL.IN.que_se_hace(item.expr) if item.tipo == "intervalo" else
                            "calcular lo que se pide con las raíces")}.get(
            item.accion, "resolver esta inecuación" if item.tipo == "inecuacion" else
            "resolver este sistema" if item.tipo == "sistema" else "resolver esta ecuación")
        previo = f"{item.contexto} " if item.contexto else ""
        proc = {
            "orden": 0,
            "titulo": titulo[:200],
            "dificultad": AL.dificultad(item),
            "capacidad_asociada": capacidad,
            "enunciado_katex": f"{item.katex} = {item.respuesta}" if item.tipo == "expresion" else item.katex,
            "grafico_svg": None,
            "introduccion_avatar": f"{previo}Vamos a {que} paso a paso. " + AL.pistas(item)[0],
            "pasos": pasos,
            "ahora_tu": {
                "enunciado_katex": ahora.katex,
                "respuesta_correcta": ahora.respuesta,
                "pista": AL.pistas(ahora)[0],
            },
        }
        if cad.motivos:
            proc["revision_humana"] = {"pendiente": True, "motivos": list(cad.motivos)}
        return proc

    def procedimientos(self, bloques: list[_Bloque], capacidad: str, banco: list[_Ejercicio]) -> list[dict]:
        cadenas = []
        for b in bloques:
            if b.tipo != "ejemplo_resuelto":
                continue
            ec = self.ecuacion_de_ejemplo(b)
            if ec is not None and len(EC.pasos(ec)) < 2:
                self.descartar(b.pagina, "ejemplo resuelto", "ecuación de un solo paso: sirve de ejemplo del método, "
                               "no de procedimiento", EC.katex(ec))
                continue
            if ec is not None:
                # Ecuación exponencial: los pasos los escribe el sistema (los
                # del libro mezclan texto y flechas) y SymPy los comprueba.
                cadenas.append((b, ec, []))
                continue
            r = self.cadena(b)
            if r is None:
                algebra = self.cadena_algebra(b)
                if algebra is not None:
                    cadenas.append((b, algebra, algebra.motivos))
                    continue
                self.descartar(b.pagina, "ejemplo resuelto", "no se pudo leer como una cadena de pasos que cuadre",
                               b.katex or b.texto)
                continue
            cadenas.append((b, *r))
        # Los más completos primero, sin perder el orden del libro entre iguales.
        # Los más completos primero; entre ecuaciones, las que el libro resuelve
        # (con pasos) antes que los ejemplos sueltos de la introducción.
        elegidas = sorted(cadenas, key=lambda c: -_largo_procedimiento(c[1])
                          - (10 if isinstance(c[1], EC.Ecuacion) and c[0].pasos else 0))[:MAX_PROCEDIMIENTOS]
        _metodos_de_sistema(cadenas, elegidas)
        elegidas.sort(key=lambda c: cadenas.index(c))
        for c in cadenas:
            if c not in elegidas:
                self.descartar(c[0].pagina, "ejemplo resuelto", f"sobra: el capítulo usa {MAX_PROCEDIMIENTOS} procedimientos",
                               EC.katex(c[1]) if isinstance(c[1], EC.Ecuacion) else
                               c[1].enunciado if isinstance(c[1], AL.Cadena) else c[1][0][1])

        usados_en_ahora: set[str] = set()
        procedimientos: list[dict] = []
        titulos: dict[str, int] = {}
        generadas_vistas: set[str] = set()
        if len(elegidas) < MIN_PROCEDIMIENTOS:
            elegidas = list(elegidas) + self.cadenas_generadas(banco, MIN_PROCEDIMIENTOS - len(elegidas),
                                                               generadas_vistas)
        # Un procedimiento elegido aún puede caer (p. ej. sin «Ahora tú»): se
        # rellena DESPUÉS de armarlos, hasta el mínimo de 3 (IC), si se puede.
        self._estado_procedimientos = {"banco": banco, "capacidad": capacidad, "usados": usados_en_ahora,
                                       "titulos": titulos, "vistas": generadas_vistas}
        cola = list(elegidas)
        rondas = 0
        while True:
            if not cola:
                faltan = MIN_PROCEDIMIENTOS - len(procedimientos)
                if faltan <= 0 or rondas >= 3:
                    break
                rondas += 1
                cola = self.cadenas_generadas(banco, faltan, generadas_vistas)
                if not cola:
                    break
            b, pasos, motivos = cola.pop(0)
            if isinstance(pasos, AL.Cadena):
                proc = self.procedimiento_algebra(b, pasos, capacidad, usados_en_ahora, titulos)
                if proc is not None:
                    proc["orden"] = len(procedimientos) + 1
                    procedimientos.append(proc)
                continue
            if isinstance(pasos, EC.Ecuacion):
                proc = self.procedimiento_ecuacion(b, pasos, capacidad, banco, usados_en_ahora, titulos)
                if proc is not None:
                    proc["orden"] = len(procedimientos) + 1
                    procedimientos.append(proc)
                continue
            nodo0 = pasos[0][0]
            titulo = _titulo_procedimiento(nodo0)
            titulos[titulo] = titulos.get(titulo, 0) + 1
            if titulos[titulo] > 1:
                titulo = f"{titulo} ({titulos[titulo]})"
            lista_pasos = []
            for k, (nodo, katex, explicacion) in enumerate(pasos[1:], start=1):
                expl = sanear_voz(explicacion) if explicacion else None
                es_final = k == len(pasos) - 1
                cierre = (f"El resultado es {A.numero_en_voz(A.valor(nodo))}." if es_final
                          else f"Nos queda {A.a_voz(nodo)}.")
                locucion = f"{como_oracion(expl)} {cierre}" if expl else cierre
                titulo_paso = tipo_oracion(expl.rstrip(".")) if expl and len(expl) <= 90 else (
                    "Resultado" if es_final else f"Paso {k}")
                lista_pasos.append({
                    "orden": k,
                    "titulo": titulo_paso[:200],
                    "formula_katex": f"x = {katex}",
                    "locucion_avatar": locucion,
                })
            ahora = None
            for desplazamiento in (1, 2, 3, -1):
                variante = A.variar(nodo0, desplazamiento)
                if variante is not None:
                    ahora = (variante, False)
                    break
            if ahora is None:
                for e in banco:
                    if e.nodo is None or e.dificultad != A.dificultad(nodo0) or e.katex in usados_en_ahora:
                        continue
                    v = next((x for x in (A.variar(e.nodo, d) for d in (1, 2, 3, -1)) if x is not None), None)
                    if v is not None:
                        ahora = (v, True)
                        usados_en_ahora.add(e.katex)
                        break
            if ahora is None:
                self.descartar(b.pagina, "ejemplo resuelto", "no se encontró un «Ahora tú» con respuesta exacta", pasos[0][1])
                continue
            variante, de_banco = ahora
            motivos = list(motivos)
            if de_banco:
                motivos.append("El «Ahora tú» es una variante de un ejercicio del libro: revísalo.")
            proc = {
                "orden": len(procedimientos) + 1,
                "titulo": titulo,
                "dificultad": A.dificultad(nodo0),
                "capacidad_asociada": capacidad,
                "enunciado_katex": f"x = {pasos[0][1]}",
                "grafico_svg": None,
                "introduccion_avatar": "Vamos a calcular esta expresión paso a paso. " + pistas_aritmeticas(nodo0)[0],
                "pasos": lista_pasos,
                "ahora_tu": {
                    "enunciado_katex": A.a_katex(variante),
                    "respuesta_correcta": A.formatear(A.valor(variante)),
                    "pista": pistas_aritmeticas(variante)[0],
                },
            }
            if motivos:
                proc["revision_humana"] = {"pendiente": True, "motivos": motivos}
            procedimientos.append(proc)
        return procedimientos

    def reponer_procedimientos(self, procedimientos: list[dict]) -> int:
        """El validador retiró procedimientos y quedan menos de 3 (IC): se
        reponen con procedimientos escritos por el sistema sobre variantes
        (pasos estándar, revisión humana pendiente). Devuelve cuántos añadió."""
        est = getattr(self, "_estado_procedimientos", None)
        if not est:
            return 0
        añadidos = 0
        for _ in range(3):
            faltan = MIN_PROCEDIMIENTOS - len(procedimientos)
            if faltan <= 0:
                break
            cola = self.cadenas_generadas(est["banco"], faltan, est["vistas"])
            if not cola:
                break
            for b, cad, _motivos in cola:
                proc = self.procedimiento_algebra(b, cad, est["capacidad"], est["usados"], est["titulos"])
                if proc is not None:
                    proc["orden"] = len(procedimientos) + 1
                    procedimientos.append(proc)
                    añadidos += 1
        return añadidos

    # ── ejercicios ──

    def candidatos(self, bloques: list[_Bloque]) -> list[_Ejercicio]:
        vistos: set[str] = set()
        salida: list[_Ejercicio] = []
        for b in bloques:
            if b.tipo not in ("ejercicio", "problema_verbal"):
                continue
            crudo = _candidata_katex(b)
            if not crudo:
                if b.texto and not _RE_INSTRUCCION.match(b.texto):
                    self.descartar(b.pagina, "ejercicio", "sin expresión matemática que se pueda calcular", b.texto)
                continue
            if b.tipo == "problema_verbal":
                # El banco del contrato es de expresiones: el problema verbal se
                # deja para que el docente lo escriba (con su parafraseo).
                self.descartar(b.pagina, "problema verbal", "los problemas verbales se revisan a mano", b.texto or crudo)
                continue
            if AL.IN.es_tema(crudo, b.texto) or AL.IN.armar(crudo, b.texto) is not None:
                # Intervalos: se leen tal cual (los nombres «A = …» se conservan).
                try:
                    item = AL.analizar(crudo, b.texto)
                except AL.NoAlgebraico as e:
                    self.descartar(b.pagina, "ejercicio", f"no se pudo calcular de forma exacta ({e})", crudo)
                    continue
                if item.katex in vistos:
                    continue
                vistos.add(item.katex)
                salida.append(_Ejercicio(b.pagina, item.katex, None, item.respuesta, AL.dificultad(item), [],
                                         None, None, item, b.texto))
                continue
            semejantes = AL.exponentes_iguales(crudo) if _RE_SEMEJANTES.search((crudo or "") + " " + (b.texto or "")) else []
            if semejantes:
                # «Si los términos son semejantes, halla m»: lo que se resuelve es
                # la igualdad de exponentes (verificable); se usa como molde.
                for ecuacion in semejantes[:1]:
                    try:
                        item = AL.analizar(ecuacion)
                    except AL.NoAlgebraico as e:
                        self.descartar(b.pagina, "ejercicio", f"no se pudo calcular de forma exacta ({e})", crudo)
                        continue
                    if item.katex in vistos:
                        continue
                    vistos.add(item.katex)
                    item.contexto = AL.CONTEXTO_SEMEJANTES
                    motivos = ["Del libro se tomó la igualdad de exponentes de los términos semejantes: revisa la letra "
                               "de la incógnita (en la pizarra va como equis)."]
                    salida.append(_Ejercicio(b.pagina, item.katex, None, item.respuesta, AL.dificultad(item), motivos,
                                             None, None, item, b.texto))
                continue
            limpio = sanear_katex(A.sin_nombre(crudo))
            if limpio is None:
                self.descartar(b.pagina, "ejercicio", "la fórmula no es KaTeX válido después de sanearla", crudo)
                continue
            if limpio in vistos:
                continue
            vistos.add(limpio)
            motivos: list[str] = []
            if _parece_ecuacion(limpio) and _exponencial(limpio):
                ec = self.ecuacion_de(b.pagina, "ejercicio", limpio)
                if ec is not None:
                    if b.alternativas:
                        motivos.append("El libro traía alternativas: la respuesta la calculó el sistema; compárala con la clave.")
                    salida.append(_Ejercicio(b.pagina, EC.katex(ec), None, A.formatear(EC.resolver(ec)),
                                             EC.dificultad(ec), motivos, None, ec))
                continue
            try:
                nodo = A.analizar(limpio)
                v = A.valor(nodo)
            except A.ExpresionNoAritmetica as e:
                # Con letras: expresión, ecuación o inecuación (álgebra simbólica).
                try:
                    item = AL.analizar(limpio, self.instruccion(b))
                except AL.NoAlgebraico as e2:
                    # Sin letras es aritmética: su motivo es el del lector aritmético.
                    motivo = str(e) if "no tiene letras" in str(e2) or not AL._letras(limpio) else str(e2)
                    self.descartar(b.pagina, "ejercicio", f"no se pudo calcular de forma exacta ({motivo})", limpio)
                    continue
                if b.alternativas:
                    motivos.append("El libro traía alternativas: la respuesta la calculó el sistema; compárala con la clave.")
                salida.append(_Ejercicio(b.pagina, item.katex, None, item.respuesta, AL.dificultad(item), motivos,
                                         None, None, item, self.instruccion(b)))
                continue
            respuesta = A.formatear(v)
            if b.alternativas:
                motivos.append("El libro traía alternativas: la respuesta la calculó el sistema; compárala con la clave.")
            if b.respuesta:
                try:
                    if A.calcular(sanear_katex(b.respuesta) or "") != v:
                        motivos.append("La respuesta impresa en el libro no coincide con la calculada: revisa el enunciado.")
                except A.ExpresionNoAritmetica:
                    pass
            if b.parafraseado:
                motivos.append("Enunciado parafraseado: revisa que conserve los datos.")
            if _compacto(crudo) != _compacto(limpio):
                motivos.append("Se corrigió la escritura de la fórmula para la pizarra: compárala con el libro.")
            grafico = None
            if b.grafico:
                try:
                    grafico = generar(b.grafico)
                    motivos.append("Gráfico SVG generado a partir de la descripción: revísalo.")
                except EspecificacionNoValida:
                    motivos.append("El gráfico del libro no se pudo generar: añádelo o quítalo.")
            salida.append(_Ejercicio(b.pagina, limpio, nodo, respuesta, A.dificultad(nodo), motivos, grafico))
        return salida

    def nivelar(self, candidatos: list[_Ejercicio]) -> None:
        """Niveles relativos al capítulo cuando los fijos dejan un nivel corto.

        La clasificación fija (`A.dificultad`) sirve para operaciones básicas,
        pero en «Potenciación I» todos los ejercicios del libro combinan 3–5
        potencias y salía «0 básico» (informe del cliente). Si a algún nivel
        le faltan ejercicios, se ordenan los del capítulo por `A.puntaje` y se
        reparten en tercios: los más sencillos, Básico; los más largos, Avanzado.
        """
        medibles = [c for c in candidatos if _medible(c)]
        objetivo = EJERCICIOS_FIJOS // len(NIVELES)
        cuenta = {n: sum(1 for c in medibles if c.dificultad == n) for n in NIVELES}
        if len(medibles) < len(NIVELES) * objetivo or all(cuenta[n] >= objetivo for n in NIVELES):
            return
        orden = sorted(medibles, key=lambda c: (_puntaje(c), medibles.index(c)))
        tercio = len(orden) // 3
        cortes = (tercio, len(orden) - tercio)
        for i, c in enumerate(orden):
            c.dificultad = "Básico" if i < cortes[0] else "Intermedio" if i < cortes[1] else "Avanzado"
        self.niveles_relativos = True

    def generado(self, c: _Ejercicio) -> _Generado | None:
        """Un ítem propio a partir de un ejercicio del libro (el molde).

        Anti-plagio (decisión del cliente 2026-12-21): el enunciado del libro
        nunca pasa al banco. Primero se intenta una plantilla `{a}`, `{b}`,
        `{c}` cuyos valores excluyen los del libro; si la forma no admite
        huecos, una variante concreta con otros números (respuesta exacta).
        """
        if c.ecuacion is not None:
            p = EC.plantilla(c.ecuacion, sin_original=True)
            if p is not None:
                return _Generado(c, p, None, None)
            for d in (1, 2, 3):
                v = EC.variante(c.ecuacion, d)
                if v is not None:
                    return _Generado(c, None, v[0], A.formatear(v[1]), EC.analizar(v[0]))
            return None
        if c.algebra is not None:
            p = AL.plantilla(c.algebra)
            if p is not None:
                return _Generado(c, p, None, None)
            for d in (1, 2, 3):
                v = AL.variante(c.algebra, d, c.instruccion)
                if v is not None:
                    v.contexto = c.algebra.contexto
                    return _Generado(c, None, v.katex, v.respuesta, algebra=v)
            return None
        if c.nodo is None:
            return None
        p = A.plantilla(c.nodo, sin_original=True)
        if p is not None:
            return _Generado(c, p, None, None)
        for enteros in (True, False):
            for d in (1, 2, 3, -1, 4, 5, -2, 6):
                v = A.variar(c.nodo, d, enteros=enteros)
                if v is not None and abs(A.valor(v).denominator) <= 1000 and _fracciones_reducidas(A.a_katex(v)):
                    return _Generado(c, None, A.a_katex(v), A.formatear(A.valor(v)), nodo=v)
        return None

    def nivelar_banco(self, elegidos: list[_Generado]) -> None:
        """Si al banco generado le falta un nivel (relleno de un capítulo de
        teoría, moldes de un solo nivel), se reparte en tercios por dificultad."""
        objetivo = EJERCICIOS_FIJOS // len(NIVELES)
        cuenta = {n: sum(1 for g in elegidos if g.dificultad == n) for n in NIVELES}
        if len(elegidos) < len(NIVELES) * objetivo or all(cuenta[n] >= objetivo for n in NIVELES):
            return
        orden = sorted(elegidos, key=lambda g: (g.puntaje(), elegidos.index(g)))
        tercio = len(orden) // 3
        for i, g in enumerate(orden):
            g.nivel = "Básico" if i < tercio else "Intermedio" if i < len(orden) - tercio else "Avanzado"
        self.niveles_relativos = True

    def otra_variante(self, c: _Ejercicio, desplazamiento: int) -> _Generado | None:
        """Una variante concreta más (relleno de capítulos con pocos ejercicios)."""
        if c.algebra is not None:
            v = AL.variante(c.algebra, desplazamiento, c.instruccion)
            if v is None:
                return None
            v.contexto = c.algebra.contexto
            return _Generado(c, None, v.katex, v.respuesta, algebra=v)
        if c.ecuacion is not None:
            v = EC.variante(c.ecuacion, desplazamiento)
            return _Generado(c, None, v[0], A.formatear(v[1]), EC.analizar(v[0])) if v else None
        if c.nodo is not None:
            v = A.variar(c.nodo, desplazamiento, enteros=False)
            if v is not None and _fracciones_reducidas(A.a_katex(v)):
                return _Generado(c, None, A.a_katex(v), A.formatear(A.valor(v)), nodo=v)
        return None

    def banco(self, candidatos: list[_Ejercicio]) -> list[_Generado]:
        """Hasta 12 ítems generados, repartidos en los tres niveles."""
        generados: list[_Generado] = []
        del_libro = {_compacto(c.katex) for c in candidatos}
        vistos: set[str] = set()
        for c in candidatos:
            g = self.generado(c)
            if g is not None and g.plantilla is None and _compacto(g.enunciado) in del_libro:
                g = None  # la variante coincide con otro ejercicio del libro
            if g is None:
                self.descartar(c.pagina, "ejercicio", "no admite una variante propia con respuesta exacta: "
                               "el enunciado del libro no se copia (sólo sirve de molde)", c.katex)
                continue
            clave = _compacto(g.enunciado)
            if clave in vistos:
                self.descartar(c.pagina, "ejercicio", "da la misma plantilla que otro ejercicio del libro", c.katex)
                continue
            vistos.add(clave)
            generados.append(g)
        objetivo = EJERCICIOS_MAX // len(NIVELES)
        elegidos: list[_Generado] = []
        for n in NIVELES:
            elegidos.extend([g for g in generados if g.molde.dificultad == n][:objetivo])
        for g in generados:
            if len(elegidos) >= EJERCICIOS_MAX:
                break
            if g not in elegidos:
                elegidos.append(g)
        # Capítulo con pocos ejercicios (p. ej. de teoría): más variantes de
        # los mismos moldes hasta el mínimo del banco (decisión del cliente).
        desplazamiento = 2
        while len(elegidos) < EJERCICIOS_FIJOS and desplazamiento <= 6:
            for c in candidatos:
                if len(elegidos) >= EJERCICIOS_FIJOS:
                    break
                g = self.otra_variante(c, desplazamiento)
                if g is None or _compacto(g.enunciado) in vistos or _compacto(g.enunciado) in del_libro:
                    continue
                vistos.add(_compacto(g.enunciado))
                generados.append(g)
                elegidos.append(g)
            desplazamiento += 1
        elegidos.sort(key=lambda g: generados.index(g))
        for g in generados:
            if g not in elegidos:
                self.descartar(g.molde.pagina, "ejercicio", f"sobra: el banco usa {EJERCICIOS_MAX} ejercicios generados",
                               g.molde.katex)
        return elegidos

    def con_tres_huecos(self, elegidos: list[_Generado], ejemplos: list[_Ejercicio]) -> None:
        """El cliente pide al menos una plantilla con {a}, {b}, {c} (T23). Si
        ninguna la tiene, se busca entre los ejemplos resueltos del libro
        (cap. 4: «5^{x-1} = 5^{6}» → «{a}^{x-{c}} = {a}^{{b}}»)."""
        if any(g.plantilla is not None and _abc(g.plantilla) for g in elegidos):
            return
        for c in ejemplos:
            p = (EC.plantilla(c.ecuacion, sin_original=True) if c.ecuacion is not None else
                 AL.plantilla(c.algebra) if c.algebra is not None else
                 A.plantilla(c.nodo, sin_original=True) if c.nodo is not None else None)
            if p is None or not _abc(p) or any(_compacto(p.enunciado) == _compacto(g.enunciado) for g in elegidos):
                continue
            nuevo = _Generado(c, p, None, None)
            if len(elegidos) >= EJERCICIOS_MAX or not elegidos:
                # Reemplaza un ítem concreto del mismo nivel (o el último).
                k = next((i for i, g in reversed(list(enumerate(elegidos)))
                          if g.plantilla is None and g.molde.dificultad == c.dificultad), len(elegidos) - 1)
                if elegidos:
                    del elegidos[k]
            elegidos.append(nuevo)
            return

    def propios(self, bloques: list[_Bloque], elegidos: list[_Generado], candidatos: list[_Ejercicio]) -> list[_Ejercicio]:
        """Capítulo de teoría con menos del mínimo de ejercicios (cliente: «derivar
        métodos desde las definiciones y generar su propia combinación de
        ejercicios verificables»): completa el banco con igualdades de exponentes
        escritas por el sistema, repartidas en los tres niveles. Devuelve todos
        los moldes propios (sirven también para las plantillas)."""
        if not _capitulo_de_terminos(bloques):
            return []
        ocupados = {_compacto(g.enunciado) for g in elegidos} | {_compacto(c.katex) for c in candidatos}
        moldes = [_Ejercicio(0, item.katex, None, item.respuesta, nivel, [], algebra=item, propio=True)
                  for nivel, item in AL.ejercicios_de_definicion() if _compacto(item.katex) not in ocupados]
        while len(elegidos) < EJERCICIOS_FIJOS:
            libres = [m for m in moldes if all(g.molde is not m for g in elegidos)]
            if not libres:
                break
            cuenta = {n: sum(g.dificultad == n for g in elegidos) for n in NIVELES}
            m = min(libres, key=lambda m: (cuenta[m.dificultad], NIVELES.index(m.dificultad)))
            elegidos.append(_Generado(m, None, m.katex, m.respuesta, algebra=m.algebra, nivel=m.dificultad))
        return moldes

    def mas_plantillas(self, elegidos: list[_Generado], fuentes: list[_Ejercicio]) -> None:
        """El IC pide al menos 3 plantillas: si faltan, se sacan de moldes no
        usados o de ejemplos resueltos y reemplazan un ítem concreto (del mismo
        nivel si lo hay); con espacio libre, se agregan."""
        for c in fuentes:
            if sum(g.plantilla is not None for g in elegidos) >= PLANTILLAS:
                return
            p = (EC.plantilla(c.ecuacion, sin_original=True) if c.ecuacion is not None else
                 AL.plantilla(c.algebra) if c.algebra is not None else
                 A.plantilla(c.nodo, sin_original=True) if c.nodo is not None else None)
            if p is None or any(_compacto(p.enunciado) == _compacto(g.enunciado) for g in elegidos):
                continue
            nuevo = _Generado(c, p, None, None)
            if len(elegidos) >= EJERCICIOS_MAX:
                concretos = [i for i, g in enumerate(elegidos) if g.plantilla is None]
                if not concretos:
                    return
                k = next((i for i in reversed(concretos) if elegidos[i].molde.dificultad == c.dificultad), concretos[-1])
                del elegidos[k]
            elegidos.append(nuevo)

    def ejemplos_ecuacion(self, bloques: list[_Bloque]) -> list[_Ejercicio]:
        """Ecuaciones de los ejemplos resueltos (sólo como fuente de plantillas)."""
        salida = []
        for b in bloques:
            if b.tipo != "ejemplo_resuelto" or not b.katex:
                continue
            limpio = sanear_katex(b.katex) or ""
            primero = _RE_IMPLICA.split(limpio)[0].strip()
            if not (_parece_ecuacion(limpio) and _exponencial(primero)):
                # Ejemplo algebraico (sólo como molde de plantillas).
                try:
                    item = AL.analizar(A.sin_nombre(_dividir_igualdades(primero)[0] if "=" in primero and not
                                                    _parece_ecuacion(primero) else primero), b.texto)
                except (AL.NoAlgebraico, IndexError):
                    continue
                salida.append(_Ejercicio(b.pagina, item.katex, None, item.respuesta, AL.dificultad(item), [], None, None,
                                         item, b.texto))
                continue
            try:
                ec = EC.analizar(primero)
                x = EC.resolver(ec)
            except (EC.NoEsEcuacion, EC.SinSolucion):
                continue
            salida.append(_Ejercicio(b.pagina, EC.katex(ec), None, A.formatear(x), EC.dificultad(ec), [], None, ec))
        return salida

    def ejercicios(self, bloques: list[_Bloque], capacidad: str) -> tuple[list[dict], list[_Ejercicio]]:
        candidatos = self.candidatos(bloques)
        self.nivelar(candidatos)
        elegidos = self.banco(candidatos)
        propios = self.propios(bloques, elegidos, candidatos)
        ejemplos = self.ejemplos_ecuacion(bloques)
        self.con_tres_huecos(elegidos, [c for c in candidatos if all(g.molde is not c for g in elegidos)] + ejemplos
                             + propios)
        self.mas_plantillas(elegidos, [c for c in candidatos if all(g.molde is not c for g in elegidos)] + ejemplos
                            + propios)
        self.nivelar_banco(elegidos)
        # Primero los concretos y luego las plantillas, cada grupo por nivel.
        elegidos.sort(key=lambda g: (g.plantilla is not None, NIVELES.index(g.dificultad)))
        lista: list[dict] = []
        for g in elegidos:
            lista.append(self.ejercicio_dict(g, capacidad, len(lista) + 1))
        todos = candidatos + propios
        self._estado_ejercicios = {
            "moldes": [c for c in todos if c.algebra is not None or c.ecuacion is not None or c.nodo is not None],
            "capacidad": capacidad,
            "vistos": {_compacto(g.enunciado) for g in elegidos} | {_compacto(c.katex) for c in todos},
        }
        return lista, todos

    def reponer_ejercicios(self, lista: list[dict], niveles: list[str]) -> int:
        """El validador retiró ejercicios y el banco quedó bajo el mínimo (9) o
        sin alguno de los tres niveles: se reponen variantes concretas nuevas
        (moldes del libro o propios, revisión humana pendiente), primero del
        nivel retirado. Devuelve cuántas añadió."""
        est = getattr(self, "_estado_ejercicios", None)
        if not est:
            return 0

        def falta() -> list[str]:
            hay = {e.get("dificultad") for e in lista}
            sin_nivel = [n for n in niveles if n not in hay]
            if sin_nivel:
                return sin_nivel
            return list(niveles) if len(lista) < EJERCICIOS_FIJOS else []
        añadidos = 0
        for desplazamiento in range(7, 13):
            for c in sorted(est["moldes"], key=lambda c: c.dificultad not in falta()):
                pedidos = falta()
                if not pedidos:
                    return añadidos
                if c.dificultad not in pedidos:
                    continue
                g = self.otra_variante(c, desplazamiento)
                if g is None or _compacto(g.enunciado) in est["vistos"]:
                    continue
                est["vistos"].add(_compacto(g.enunciado))
                lista.append(self.ejercicio_dict(g, est["capacidad"], len(lista) + 1))
                añadidos += 1
        return añadidos

    def ejercicio_dict(self, g: _Generado, capacidad: str, orden: int) -> dict:
        c = g.molde
        nivel = g.dificultad
        origen = ("Ejercicio propio del sistema, derivado de la definición del capítulo (el libro no trae "
                  "suficientes ejercicios que se puedan calcular): " if c.propio else
                  f"Generado a partir de un ejercicio del libro (pág. {c.pagina}), que sólo sirvió de molde: "
                  if c.pagina else "Generado a partir de un ejemplo del libro, que sólo sirvió de molde: ")
        motivos = [m for m in c.motivos if not m.startswith(("Se corrigió", "Enunciado parafraseado", "La respuesta impresa"))]
        if c.grafico:
            motivos.append("El ejercicio del libro tenía un gráfico: añade uno con los nuevos números si hace falta.")
        if g.plantilla is not None:
            p = g.plantilla
            return {
                "orden": orden,
                "dificultad": nivel,
                "capacidad_asociada": capacidad,
                "es_plantilla": True,
                "enunciado_katex": p.enunciado,
                "grafico_svg": None,
                "variables": p.variables,
                "formula_respuesta": p.formula,
                "verificado_sympy": True,
                "pistas": (EC.pistas(c.ecuacion) if c.ecuacion is not None else
                           AL.pistas(c.algebra) if c.algebra is not None else list(PISTAS_PLANTILLA)),
                "formula_katex": p.enunciado,
                "locucion_avatar": ("Resuelve la ecuación de la pizarra con los números que te tocaron."
                                    if c.ecuacion is not None else
                                    _locucion_plantilla(c.algebra) if c.algebra is not None else
                                    "Calcula la expresión de la pizarra con los números que te tocaron."),
                "revision_humana": {"pendiente": True, "motivos": [
                    origen + "revisa los valores de " + ", ".join("{" + n + "}" for n in p.variables)
                    + " (ninguno es el del libro) y la clave."] + motivos},
            }
        return {
            "orden": orden,
            "dificultad": nivel,
            "capacidad_asociada": capacidad,
            "es_plantilla": False,
            "enunciado_katex": g.enunciado,
            "grafico_svg": None,
            "respuesta_correcta": g.respuesta,
            "verificado_sympy": True,
            "pistas": (EC.pistas(g.ecuacion) if g.ecuacion is not None else
                       AL.pistas(g.algebra) if g.algebra is not None else pistas_aritmeticas(g.nodo)),
            "formula_katex": g.enunciado,
            "locucion_avatar": (f"Resuelve: {EC.voz(g.ecuacion)}." if g.ecuacion is not None else
                                AL.locucion(g.algebra) if g.algebra is not None else _voz_ejercicio(g.nodo)),
            "revision_humana": {"pendiente": True, "motivos": [
                origen + "esta variante usa otros números; revisa la clave."] + motivos},
        }


def _fracciones_reducidas(katex: str) -> bool:
    """«\\frac{2}{14}» no lo escribiría un docente: la variante se descarta."""
    from math import gcd
    return all(gcd(int(a), int(b)) == 1 for a, b in re.findall(r"\\frac\{(\d+)\}\{(\d+)\}", katex))


def _compacto(texto: str) -> str:
    t = texto.replace("−", "-").replace("\\left", "").replace("\\right", "")
    t = re.sub(r"(=\s*)+$", "", t.strip())
    return re.sub(r"\s+", "", t)


def ajustar_voz(texto: str, maximo: int) -> str:
    """T34: un texto para leer en voz alta que quepa en `maximo` caracteres.
    Se quitan oraciones enteras del final; si la primera ya no cabe, se corta
    en un espacio y se cierra con punto (nunca a media palabra)."""
    texto = texto.strip()
    if len(texto) <= maximo:
        return texto
    partes = re.split(r"(?<=[.!?])\s+", texto)
    salida = ""
    for parte in partes:
        candidato = f"{salida} {parte}".strip()
        if len(candidato) > maximo:
            break
        salida = candidato
    if salida:
        return salida
    corte = texto[: maximo - 1].rsplit(" ", 1)[0].rstrip(" ,;:")
    return f"{corte}."


def ajustar_a_la_app(paquete: dict[str, Any]) -> int:
    """T34: los textos LEÍDOS (locuciones, explicaciones, pistas) y los títulos
    se acortan a lo que la app guarda (`contrato.limites_app`). Las fórmulas no
    se tocan: si una no cabe, el validador la marca y el ítem se retira y se
    repone. Devuelve cuántos textos se acortaron."""
    hechos = 0

    def ajustar(objeto: Any, clave: str, maximo: int) -> None:
        nonlocal hechos
        if isinstance(objeto, dict) and isinstance(objeto.get(clave), str) and len(objeto[clave].strip()) > maximo:
            objeto[clave] = ajustar_voz(objeto[clave], maximo)
            hechos += 1

    ajustar(paquete.get("unidad"), "tema", LA.TITULO_TEMA)
    for m in paquete.get("metodos") or []:
        ajustar(m, "titulo", LA.TITULO_PROCEDIMIENTO)
        ajustar(m, "explicacion_avatar", LA.DESCRIPCION_PROCEDIMIENTO)
        ajustar(m, "locucion_avatar", LA.PASO_EXPLICA)
    for p in paquete.get("procedimientos") or []:
        ajustar(p, "titulo", LA.TITULO_PROCEDIMIENTO)
        ajustar(p, "introduccion_avatar", LA.DESCRIPCION_PROCEDIMIENTO)
        for paso in p.get("pasos") or []:
            ajustar(paso, "locucion_avatar", LA.PASO_EXPLICA)
        ajustar(p.get("ahora_tu"), "pista", LA.PISTA)
    for e in paquete.get("ejercicios") or []:
        if isinstance(e.get("pistas"), list):
            e["pistas"] = [ajustar_voz(x, LA.PISTA) if isinstance(x, str) else x
                           for x in e["pistas"][: LA.MAX_PISTAS_EJERCICIO]]
    return hechos


def _renumerar(lista: list[dict]) -> None:
    for k, item in enumerate(lista, start=1):
        item["orden"] = k


_RE_RUTA_ITEM = re.compile(r"^\$\.(metodos|procedimientos|ejercicios)\[(\d+)\]")


def armar_capitulo(
    paginas: list[dict],
    datos: DatosCapitulo,
    catalogo: CatalogoCNEB | None = None,
    politica: Politica | None = None,
    validar: bool = True,
) -> Borrador:
    """Arma el borrador del capítulo y lo valida (SymPy, KaTeX, catálogo)."""
    datos.comprobar()
    e = _Ensamblador(datos, catalogo)
    bloques = _bloques(paginas)
    e.factorizacion = bool(re.search(r"factoriz", " ".join([datos.tema or ""] + [b.texto or "" for b in bloques
                                                                             if b.tipo == "titulo"]), re.I))

    # Capacidad para los ítems: la de «estrategias y procedimientos» si existe.
    unidad_previa = e.unidad(bloques, 0, 0, 0)
    capacidad = e.capacidad(unidad_previa["capacidades_minedu"]) or "Capacidad por definir"

    if RE.es_capitulo(bloques, datos.tema):
        # T36: producto cartesiano y relaciones. Las respuestas del libro son listas
        # de pares y diagramas; el capítulo se arma desde sus definiciones.
        metodos, procedimientos, ejercicios = RE.armar(bloques, capacidad)
    else:
        ejercicios, candidatos = e.ejercicios(bloques, capacidad)
        banco = [c for c in candidatos]
        metodos = e.metodos(bloques)
        procedimientos = e.procedimientos(bloques, capacidad, banco)
    unidad = e.unidad(bloques, len(metodos), len(procedimientos), len(ejercicios))

    grado = re.match(r"^(\d)", datos.grado)
    codigo = datos.codigo_paquete or f"SEC-{grado.group(1) if grado else 1}-{CODIGO_RAMA[datos.rama]}-CAP{datos.numero:02d}-V2_2"
    paquete: dict[str, Any] = {
        "metadata_catalogo": {
            "es_catalogo_maestro": True,
            "institucion_id": None,
            "codigo_paquete": codigo,
            "version": "2.2",
            "marco_curricular": catalogo.marco_curricular if catalogo is not None else "CNEB - MINEDU",
        },
        "unidad": unidad,
        "metodos": metodos,
        "procedimientos": procedimientos,
        "ejercicios": ejercicios,
    }

    informe = None
    if validar:
        p = politica or Politica()
        # Pasadas: lo que no supera la validación (SymPy/KaTeX) se retira y se
        # informa; si deja el capítulo bajo los mínimos del IC, se repone.
        niveles_iniciales = {x.get("dificultad") for x in paquete["ejercicios"]}
        for _ in range(3):
            ajustar_a_la_app(paquete)  # T34: también lo repuesto en la pasada anterior
            resultado = validar_paquete(paquete, catalogo, p).a_dict()
            malos: dict[str, set[int]] = {}
            for h in resultado["hallazgos"]:
                if h.get("severidad") != "error" or h.get("codigo") == "revision_humana_pendiente":
                    continue
                m = _RE_RUTA_ITEM.match(h.get("ruta") or "")
                if m:
                    malos.setdefault(m.group(1), set()).add(int(m.group(2)))
            if not malos:
                informe = resultado
                break
            for clave, indices in malos.items():
                lista = paquete[clave]
                for i in sorted(indices, reverse=True):
                    motivo = next((h.get("mensaje") for h in resultado["hallazgos"]
                                   if (h.get("ruta") or "").startswith(f"$.{clave}[{i}]") and h.get("severidad") == "error"
                                   and h.get("codigo") != "revision_humana_pendiente"),
                                  "no supera la validación")
                    item = lista[i]
                    e.descartar(0, clave[:-1] if clave != "procedimientos" else "procedimiento",
                                f"retirado por el validador: {motivo}",
                                str(item.get("titulo") or item.get("enunciado_katex") or "") if isinstance(item, dict) else None)
                    del lista[i]
                if clave == "procedimientos":
                    # Lo retirado se repone (si se puede) y se valida en la pasada siguiente.
                    e.reponer_procedimientos(lista)
                elif clave == "ejercicios":
                    e.reponer_ejercicios(lista, [n for n in NIVELES if n in niveles_iniciales])
                _renumerar(lista)
        else:
            ajustar_a_la_app(paquete)
            informe = validar_paquete(paquete, catalogo, p).a_dict()
    else:
        ajustar_a_la_app(paquete)

    revision = []
    if isinstance(unidad.get("revision_humana"), dict):
        revision.append({"ruta": "$.unidad", "motivos": unidad["revision_humana"]["motivos"]})
    for clave in ("metodos", "procedimientos", "ejercicios"):
        for i, item in enumerate(paquete[clave]):
            marca = item.get("revision_humana")
            if isinstance(marca, dict) and marca.get("pendiente"):
                revision.append({"ruta": f"$.{clave}[{i}]", "motivos": marca.get("motivos", [])})

    ejercicios_finales = paquete["ejercicios"]
    resumen = {
        "paginas": sorted({b.pagina for b in bloques}),
        "bloques": len(bloques),
        "metodos": len(metodos),
        "procedimientos": len(paquete["procedimientos"]),
        "procedimientos_con_ahora_tu": sum(1 for p in paquete["procedimientos"] if p.get("ahora_tu")),
        "ejercicios": len(ejercicios_finales),
        "ejercicios_por_nivel": {n: sum(1 for x in ejercicios_finales if x["dificultad"] == n) for n in NIVELES},
        "niveles_relativos": e.niveles_relativos,
        "plantillas": sum(1 for x in ejercicios_finales if x["es_plantilla"]),
        "ejercicios_con_3_pistas": sum(1 for x in ejercicios_finales if len(x["pistas"]) == 3),
        "pendientes_de_revision": len(revision),
        "descartes": len(e.descartes),
    }
    return Borrador(paquete, revision, e.descartes, resumen, informe)


def marcar_revisado(paquete: dict[str, Any], rutas: list[str] | None = None) -> int:
    """Marca como revisados los ítems indicados (o todos). Devuelve cuántos."""
    hechos = 0
    objetivos = [("$.unidad", paquete.get("unidad"))]
    for clave in ("metodos", "procedimientos", "ejercicios"):
        objetivos.extend((f"$.{clave}[{i}]", item) for i, item in enumerate(paquete.get(clave) or []))
    for ruta, item in objetivos:
        if not isinstance(item, dict) or (rutas is not None and ruta not in rutas):
            continue
        marca = item.get("revision_humana")
        if isinstance(marca, dict) and marca.get("pendiente"):
            marca["pendiente"] = False
            hechos += 1
    return hechos
