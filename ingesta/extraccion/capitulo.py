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

from contrato.catalogo import CatalogoCNEB
from contrato.esquema import RAMAS
from contrato.validar import Politica, validar_paquete
from graficos import EspecificacionNoValida, generar

from . import aritmetica as A
from .saneo import como_oracion, oraciones, sanear_katex, sanear_voz, tipo_oracion

VERSION_ENSAMBLADO = "capitulo-v1"

MAX_METODOS = 5
MAX_PROCEDIMIENTOS = 5
MIN_PROCEDIMIENTOS = 3
EJERCICIOS_FIJOS = 9   # ejercicios del libro en el banco (3 por nivel si hay)
PLANTILLAS = 3         # plantillas parametrizadas, además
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
            salida.append(_Bloque(
                numero, b.get("tipo", ""), b.get("texto"), b.get("katex"),
                [p for p in (b.get("pasos") or []) if isinstance(p, dict)],
                b.get("respuesta"), b.get("parafraseado") is True, b.get("alternativas_omitidas") is True,
                b.get("grafico") if isinstance(b.get("grafico"), dict) else None,
            ))
    return salida


_RE_INSTRUCCION = re.compile(r"^\s*(efect[uú]a|calcula|reduce|resuelve|simplifica|halla|ejemplos?|determina)\s*:?\s*$", re.I)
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
    """Al menos dos palabras de verdad y sin cortes a media frase."""
    return len(re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{3,}", titulo)) >= 2 and not titulo.endswith("…")


def _numeros_mencionados(texto: str) -> set[int]:
    """Números que la regla nombra en palabras («potencias de siete»)."""
    return {n for p, n in _NUMEROS_EN_PALABRAS.items()
            if re.search(rf"\b{p}\b", texto, re.IGNORECASE) and n >= 2}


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


@dataclass
class _Ensamblador:
    datos: DatosCapitulo
    catalogo: CatalogoCNEB | None
    revision: list[dict] = field(default_factory=list)
    descartes: list[dict] = field(default_factory=list)
    niveles_relativos: bool = False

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

    def metodos(self, bloques: list[_Bloque]) -> list[dict]:
        candidatos: list[tuple[_Bloque, list[_Bloque]]] = []
        actual: tuple[_Bloque, list[_Bloque]] | None = None
        abierta = False  # la regla anterior terminaba en «:» y anuncia una lista
        for b in bloques:
            if b.tipo in ("regla", "definicion") and b.texto:
                if actual is not None and abierta and not actual[1] and len(b.texto) <= 160:
                    actual[0].texto = (actual[0].texto or "").rstrip() + " " + b.texto.strip()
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
            igualdades: list[tuple[str, str, str]] = []
            for b in ejemplos:
                if b.tipo == "ejemplo_resuelto":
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
            texto = _RE_VINETA.sub("", (regla.texto or "").strip())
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
            if len(igualdades) == 1:
                # Una sola igualdad: el ejemplo es una variante calculada, para
                # que la pizarra no repita la fórmula (informe del cliente).
                try:
                    variante = A.variar(A.analizar(igualdades[0][0].rsplit("=", 1)[0]), 1)
                    if (variante is not None and _igualdad(variante)[0] != igualdades[0][0]
                            and (not mencionados or mencionados & _numeros_en(_igualdad(variante)[0]))):
                        igualdades.append(_igualdad(variante))
                except A.ExpresionNoAritmetica:
                    pass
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
                "locucion_avatar": f"Por ejemplo, {voz_ejemplo} da {A.numero_en_voz(ejemplo_valor)}.",
                "grafico_svg": None,
                "revision_humana": {"pendiente": True, "motivos": motivos},
            })
            if len(metodos) >= MAX_METODOS:
                break
        return metodos

    # ── procedimientos ──

    def procedimientos(self, bloques: list[_Bloque], capacidad: str, banco: list[_Ejercicio]) -> list[dict]:
        cadenas = []
        for b in bloques:
            if b.tipo != "ejemplo_resuelto":
                continue
            r = self.cadena(b)
            if r is None:
                self.descartar(b.pagina, "ejemplo resuelto", "no se pudo leer como una cadena de pasos que cuadre",
                               b.katex or b.texto)
                continue
            cadenas.append((b, *r))
        # Los más completos primero, sin perder el orden del libro entre iguales.
        elegidas = sorted(cadenas, key=lambda c: -len(c[1]))[:MAX_PROCEDIMIENTOS]
        elegidas.sort(key=lambda c: cadenas.index(c))
        for c in cadenas:
            if c not in elegidas:
                self.descartar(c[0].pagina, "ejemplo resuelto", f"sobra: el capítulo usa {MAX_PROCEDIMIENTOS} procedimientos",
                               c[1][0][1])

        usados_en_ahora: set[str] = set()
        procedimientos: list[dict] = []
        titulos: dict[str, int] = {}
        for b, pasos, motivos in elegidas:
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
                misma = [e for e in banco if e.nodo is not None and e.dificultad == A.dificultad(nodo0)
                         and e.katex not in usados_en_ahora]
                if misma:
                    ahora = (misma[0].nodo, True)
                    usados_en_ahora.add(misma[0].katex)
            if ahora is None:
                self.descartar(b.pagina, "ejemplo resuelto", "no se encontró un «Ahora tú» con respuesta exacta", pasos[0][1])
                continue
            variante, de_banco = ahora
            motivos = list(motivos)
            if de_banco:
                motivos.append("El «Ahora tú» es un ejercicio del banco: cámbialo si prefieres uno nuevo.")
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
            limpio = sanear_katex(A.sin_nombre(crudo))
            if limpio is None:
                self.descartar(b.pagina, "ejercicio", "la fórmula no es KaTeX válido después de sanearla", crudo)
                continue
            if limpio in vistos:
                continue
            vistos.add(limpio)
            motivos: list[str] = []
            try:
                nodo = A.analizar(limpio)
                v = A.valor(nodo)
            except A.ExpresionNoAritmetica as e:
                self.descartar(b.pagina, "ejercicio", f"no se pudo calcular de forma exacta ({e})", limpio)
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
        medibles = [c for c in candidatos if c.nodo is not None]
        objetivo = EJERCICIOS_FIJOS // len(NIVELES)
        cuenta = {n: sum(1 for c in medibles if c.dificultad == n) for n in NIVELES}
        if len(medibles) < len(NIVELES) * objetivo or all(cuenta[n] >= objetivo for n in NIVELES):
            return
        orden = sorted(medibles, key=lambda c: (A.puntaje(c.nodo), medibles.index(c)))
        tercio = len(orden) // 3
        cortes = (tercio, len(orden) - tercio)
        for i, c in enumerate(orden):
            c.dificultad = "Básico" if i < cortes[0] else "Intermedio" if i < cortes[1] else "Avanzado"
        self.niveles_relativos = True

    def banco(self, candidatos: list[_Ejercicio]) -> tuple[list[_Ejercicio], list[_Ejercicio]]:
        por_nivel = {n: [c for c in candidatos if c.dificultad == n] for n in NIVELES}
        elegidos: list[_Ejercicio] = []
        objetivo = EJERCICIOS_FIJOS // len(NIVELES)
        for n in NIVELES:
            elegidos.extend(por_nivel[n][:objetivo])
        for c in candidatos:
            if len(elegidos) >= EJERCICIOS_FIJOS:
                break
            if c not in elegidos:
                elegidos.append(c)
        elegidos.sort(key=lambda c: candidatos.index(c))
        sobrantes = [c for c in candidatos if c not in elegidos]
        return elegidos, sobrantes

    def plantillas(self, sobrantes: list[_Ejercicio], elegidos: list[_Ejercicio]) -> list[tuple[A.Plantilla, str, int]]:
        salida: list[tuple[A.Plantilla, str, int]] = []
        niveles_usados: list[str] = []
        fuente = sobrantes + elegidos
        # Primero una por nivel; después, las que falten.
        for pasada in (0, 1):
            for c in fuente:
                if len(salida) >= PLANTILLAS:
                    return salida
                if c.nodo is None or (pasada == 0 and c.dificultad in niveles_usados):
                    continue
                p = A.plantilla(c.nodo)
                if p is None or any(p.enunciado == s[0].enunciado for s in salida):
                    continue
                salida.append((p, c.dificultad, c.pagina))
                niveles_usados.append(c.dificultad)
        return salida

    def ejercicios(self, bloques: list[_Bloque], capacidad: str) -> tuple[list[dict], list[_Ejercicio]]:
        candidatos = self.candidatos(bloques)
        self.nivelar(candidatos)
        elegidos, sobrantes = self.banco(candidatos)
        for c in sobrantes:
            self.descartar(c.pagina, "ejercicio", "sobra: el banco usa 9 ejercicios del libro y 3 plantillas", c.katex)
        lista: list[dict] = []
        for c in elegidos:
            ej = {
                "orden": len(lista) + 1,
                "dificultad": c.dificultad,
                "capacidad_asociada": capacidad,
                "es_plantilla": False,
                "enunciado_katex": c.katex,
                "grafico_svg": c.grafico,
                "respuesta_correcta": c.respuesta,
                "verificado_sympy": True,
                "pistas": pistas_aritmeticas(c.nodo) if c.nodo is not None else list(PISTAS_GENERALES),
                "formula_katex": c.katex,
                "locucion_avatar": _voz_ejercicio(c.nodo) if c.nodo is not None else "Resuelve el ejercicio de la pizarra.",
            }
            if c.motivos:
                ej["revision_humana"] = {"pendiente": True, "motivos": c.motivos}
            lista.append(ej)
        for p, nivel, _pagina in self.plantillas(sobrantes, elegidos):
            lista.append({
                "orden": len(lista) + 1,
                "dificultad": nivel,
                "capacidad_asociada": capacidad,
                "es_plantilla": True,
                "enunciado_katex": p.enunciado,
                "grafico_svg": None,
                "variables": p.variables,
                "formula_respuesta": p.formula,
                "verificado_sympy": True,
                "pistas": list(PISTAS_PLANTILLA),
                "formula_katex": p.enunciado,
                "locucion_avatar": "Calcula la expresión de la pizarra con los números que te tocaron.",
                "revision_humana": {"pendiente": True, "motivos": [
                    "Plantilla generada a partir de un ejercicio del libro: revisa los valores de "
                    + ", ".join("{" + n + "}" for n in p.variables) + "."]},
            })
        return lista, candidatos


def _compacto(texto: str) -> str:
    t = texto.replace("−", "-").replace("\\left", "").replace("\\right", "")
    t = re.sub(r"(=\s*)+$", "", t.strip())
    return re.sub(r"\s+", "", t)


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

    # Capacidad para los ítems: la de «estrategias y procedimientos» si existe.
    unidad_previa = e.unidad(bloques, 0, 0, 0)
    capacidad = e.capacidad(unidad_previa["capacidades_minedu"]) or "Capacidad por definir"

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
        # Dos pasadas: lo que no supera la validación (SymPy/KaTeX) se retira y se informa.
        for _ in range(2):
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
                _renumerar(lista)
        else:
            informe = validar_paquete(paquete, catalogo, p).a_dict()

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
