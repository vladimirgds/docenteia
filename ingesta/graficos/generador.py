"""Generador vectorial propio (IC «Generación Vectorial Propia», Hito 1/2).

Convierte una ESPECIFICACIÓN pequeña en JSON en un SVG determinista:

    {"tipo": "recta_numerica", "min": -3, "max": 5, "intervalos": [...]}
        → '<svg xmlns="http://www.w3.org/2000/svg" ...>...</svg>'

Por qué así y no "que el modelo escriba el SVG":

* El modelo (Gemini) sólo describe QUÉ dibujar con números y etiquetas cortas;
  el trazado lo hace este código. Mismo JSON → mismos bytes, siempre.
* Nada del texto de entrada llega al SVG sin escapar, y lo que sale cumple la
  lista blanca de `contrato/svg.py` (< 5 KB, sin scripts, eventos ni
  referencias). Se comprueba al final de `generar`: si no la cumpliera, se
  lanza error en lugar de devolver un SVG dudoso.
* Sin dependencias: sólo la biblioteca estándar.

Tipos admitidos (ver `ingesta/T16_GENERADOR_SVG.md` para cada campo):

* ``recta_numerica`` — recta con marcas, puntos e intervalos (abiertos,
  cerrados o infinitos). Cubre «intervalos» y soluciones de inecuaciones.
* ``conjuntos`` — diagrama de Venn de 2 o 3 conjuntos con elementos por región.
* ``plano_cartesiano`` — ejes, cuadrícula, puntos, rectas (y = m·x + b,
  x = c) y parábolas (y = a·x² + b·x + c).
* ``poligono`` — figura geométrica con vértices, longitudes de lados y marca
  de ángulo recto.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

# `contrato` vive al lado (ingesta/contrato); se importa igual que en las pruebas.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from contrato.svg import MAX_BYTES_SVG, problemas_svg  # noqa: E402

TIPOS = ("recta_numerica", "conjuntos", "plano_cartesiano", "poligono")

# Paleta neutra (contraste AA sobre blanco). El color de marca del colegio se
# aplica en la app, no aquí: el catálogo maestro es el mismo para todos.
TINTA = "#1F2937"
SUAVE = "#9CA3AF"
REJILLA = "#E5E7EB"
ACENTO = "#2563EB"
ACENTO_2 = "#DC2626"
FUENTE = "font-family=\"sans-serif\""

MAX_ETIQUETA = 24
MAX_TITULO = 120


class EspecificacionNoValida(ValueError):
    """La especificación no se puede dibujar. El mensaje no copia el contenido."""


class SvgFueraDeContrato(EspecificacionNoValida):
    """El SVG resultante no pasaría `problemas_svg` (p. ej. > 5 KB).

    Con los límites de cada tipo no debería ocurrir: las pruebas lo exigen.
    Hereda de `EspecificacionNoValida` para que quien llame trate igual ambos
    casos (no hay gráfico), pero las pruebas lo distinguen.
    """


# ─── Validación de la especificación ────────────────────────────────────────


def _num(spec: dict, clave: str, *, defecto: Any = ..., minimo: float = -1e4, maximo: float = 1e4) -> float:
    # ±10 000 sobra para Secundaria y acota la longitud de cada número del SVG.
    if clave not in spec or spec[clave] is None:
        if defecto is ...:
            raise EspecificacionNoValida(f"falta «{clave}»")
        return defecto
    valor = spec[clave]
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise EspecificacionNoValida(f"«{clave}» debe ser un número")
    if not minimo <= valor <= maximo:
        raise EspecificacionNoValida(f"«{clave}» fuera de rango")
    return float(valor)


def _bool(spec: dict, clave: str, defecto: bool) -> bool:
    valor = spec.get(clave, defecto)
    if not isinstance(valor, bool):
        raise EspecificacionNoValida(f"«{clave}» debe ser true o false")
    return valor


def _texto(valor: Any, campo: str, maximo: int = MAX_ETIQUETA) -> str:
    if valor is None:
        return ""
    if isinstance(valor, bool):
        raise EspecificacionNoValida(f"«{campo}» debe ser texto")
    if isinstance(valor, (int, float)):
        valor = _fmt(float(valor))
    if not isinstance(valor, str):
        raise EspecificacionNoValida(f"«{campo}» debe ser texto")
    valor = valor.strip()
    if len(valor) > maximo:
        raise EspecificacionNoValida(f"«{campo}» supera {maximo} caracteres")
    if any(ord(c) < 32 or 0x7F <= ord(c) < 0xA0 for c in valor):
        raise EspecificacionNoValida(f"«{campo}» contiene caracteres de control")
    return valor


def _lista(spec: dict, clave: str, maximo: int) -> list:
    valor = spec.get(clave) or []
    if not isinstance(valor, list):
        raise EspecificacionNoValida(f"«{clave}» debe ser una lista")
    if len(valor) > maximo:
        raise EspecificacionNoValida(f"«{clave}» admite como mucho {maximo} elementos")
    for i, elemento in enumerate(valor):
        if not isinstance(elemento, dict):
            raise EspecificacionNoValida(f"«{clave}[{i}]» debe ser un objeto")
    return valor


def _sin_claves_extra(spec: dict, admitidas: set[str], donde: str) -> None:
    extra = sorted(set(spec) - admitidas)
    if extra:
        raise EspecificacionNoValida(f"{donde}: clave no admitida «{extra[0]}»")


# ─── Utilidades de dibujo ───────────────────────────────────────────────────


def _fmt(v: float) -> str:
    """Número corto y estable: 2 decimales como mucho, sin «-0»."""
    r = round(v, 2)
    if r == 0:
        r = 0.0
    texto = f"{r:.2f}".rstrip("0").rstrip(".")
    return texto


def _p(v: float) -> str:
    """Coordenada en píxeles: 1 decimal basta y acorta el SVG."""
    r = round(v, 1)
    if r == 0:
        r = 0.0
    return f"{r:.1f}".rstrip("0").rstrip(".")


def _txt(x: float, y: float, contenido: str, *, tam: int = 12, ancla: str = "middle", color: str = TINTA, peso: str | None = None) -> str:
    # Fuente, tamaño 12, centrado y color de tinta los hereda del <svg> raíz:
    # sólo se escribe lo que cambia (cada byte cuenta con el límite de 5 KB).
    extra = ""
    if tam != 12:
        extra += f' font-size="{tam}"'
    if ancla != "middle":
        extra += f' text-anchor="{ancla}"'
    if color != TINTA:
        extra += f' fill="{color}"'
    if peso:
        extra += f' font-weight="{peso}"'
    return f'<text x="{_p(x)}" y="{_p(y)}"{extra}>{escape(contenido)}</text>'


def _flecha(x: float, y: float, dx: float, dy: float, color: str = TINTA, tam: float = 7) -> str:
    """Punta de flecha en (x, y) apuntando en la dirección (dx, dy)."""
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    px, py = -uy, ux
    a = (x - ux * tam + px * tam * 0.5, y - uy * tam + py * tam * 0.5)
    b = (x - ux * tam - px * tam * 0.5, y - uy * tam - py * tam * 0.5)
    return f'<polygon points="{_p(x)},{_p(y)} {_p(a[0])},{_p(a[1])} {_p(b[0])},{_p(b[1])}" fill="{color}"/>'


def _envolver(ancho: int, alto: int, titulo: str, cuerpo: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" '
        # <title> como primer hijo = nombre accesible. Sin `role` ni
        # `aria-label`: la lista blanca del importador de la app
        # (lib/ingesta/svg.ts) no los admite, y no se amplía por esto.
        f'width="{ancho}" height="{alto}" '
        f'{FUENTE} font-size="12" text-anchor="middle" fill="{TINTA}">'
        f"<title>{escape(titulo)}</title>" + "".join(cuerpo) + "</svg>"
    )


def _marcas(minimo: float, maximo: float, paso: float, limite: int, campo: str) -> list[float]:
    if paso <= 0:
        raise EspecificacionNoValida(f"«{campo}» debe ser positivo")
    n = (maximo - minimo) / paso
    if n > limite + 1e-9:
        raise EspecificacionNoValida(f"demasiadas marcas: aumenta «{campo}» (máximo {limite})")
    valores = []
    k = math.ceil(minimo / paso - 1e-9)
    while k * paso <= maximo + 1e-9:
        valores.append(round(k * paso, 10))
        k += 1
    return valores


# ─── recta_numerica ─────────────────────────────────────────────────────────


def _recta_numerica(spec: dict) -> tuple[str, int, int, list[str]]:
    _sin_claves_extra(spec, {"tipo", "titulo", "min", "max", "paso", "puntos", "intervalos"}, "recta_numerica")
    vmin, vmax = _num(spec, "min"), _num(spec, "max")
    if vmax <= vmin:
        raise EspecificacionNoValida("«max» debe ser mayor que «min»")
    paso = _num(spec, "paso", defecto=1.0, minimo=1e-6)
    marcas = _marcas(vmin, vmax, paso, 30, "paso")
    puntos = _lista(spec, "puntos", 10)
    intervalos = _lista(spec, "intervalos", 4)

    ancho, alto = 380, 64 + 20 * len(intervalos)
    x0, x1 = 26.0, ancho - 26.0
    eje = 34.0

    def px(v: float) -> float:
        return x0 + (v - vmin) / (vmax - vmin) * (x1 - x0)

    c: list[str] = [
        f'<line x1="{_p(x0 - 14)}" y1="{_p(eje)}" x2="{_p(x1 + 14)}" y2="{_p(eje)}" stroke="{TINTA}" stroke-width="1.5"/>',
        _flecha(x1 + 18, eje, 1, 0),
        _flecha(x0 - 18, eje, -1, 0),
    ]
    salto = 1 if len(marcas) <= 16 else 2
    # Todas las marcas en UN trazo y todos los números en UN grupo: es lo que
    # mantiene la recta con 30 marcas por debajo de 5 KB.
    c.append(f'<path d="{"".join(f"M{_p(px(m))} {_p(eje - 5)}v10" for m in marcas)}" stroke="{TINTA}" fill="none"/>')
    c.append('<g font-size="11">' + "".join(_txt(px(m), eje + 19, _fmt(m)) for i, m in enumerate(marcas) if i % salto == 0) + "</g>")

    for i, iv in enumerate(intervalos):
        _sin_claves_extra(iv, {"desde", "hasta", "incluye_desde", "incluye_hasta"}, f"intervalos[{i}]")
        desde = _num(iv, "desde", defecto=None)
        hasta = _num(iv, "hasta", defecto=None)
        if desde is not None and hasta is not None and hasta < desde:
            raise EspecificacionNoValida(f"intervalos[{i}]: «hasta» es menor que «desde»")
        for extremo in (desde, hasta):
            if extremo is not None and not vmin <= extremo <= vmax:
                raise EspecificacionNoValida(f"intervalos[{i}]: un extremo queda fuera de la recta")
        color = ACENTO if i % 2 == 0 else ACENTO_2
        y = eje - 10 - 8 * i if i < 2 else eje + 30 + 18 * (i - 2)
        xa = px(desde) if desde is not None else x0 - 10
        xb = px(hasta) if hasta is not None else x1 + 10
        c.append(f'<line x1="{_p(xa)}" y1="{_p(y)}" x2="{_p(xb)}" y2="{_p(y)}" stroke="{color}" stroke-width="3"/>')
        if desde is None:
            c.append(_flecha(xa - 4, y, -1, 0, color))
        if hasta is None:
            c.append(_flecha(xb + 4, y, 1, 0, color))
        for extremo, incluye in ((desde, _bool(iv, "incluye_desde", True)), (hasta, _bool(iv, "incluye_hasta", True))):
            if extremo is not None:
                relleno = color if incluye else "#FFFFFF"
                c.append(f'<circle cx="{_p(px(extremo))}" cy="{_p(y)}" r="4.5" fill="{relleno}" stroke="{color}" stroke-width="2"/>')
        if i >= 2:
            alto = max(alto, int(y + 14))

    for i, pt in enumerate(puntos):
        _sin_claves_extra(pt, {"valor", "etiqueta", "relleno"}, f"puntos[{i}]")
        v = _num(pt, "valor")
        if not vmin <= v <= vmax:
            raise EspecificacionNoValida(f"puntos[{i}] queda fuera de la recta")
        relleno = ACENTO if _bool(pt, "relleno", True) else "#FFFFFF"
        c.append(f'<circle cx="{_p(px(v))}" cy="{_p(eje)}" r="4.5" fill="{relleno}" stroke="{ACENTO}" stroke-width="2"/>')
        etiqueta = _texto(pt.get("etiqueta"), f"puntos[{i}].etiqueta")
        if etiqueta:
            c.append(_txt(px(v), eje - 12, etiqueta, tam=12, color=ACENTO, peso="bold"))

    return "Recta numérica", ancho, alto, c


# ─── conjuntos (Venn) ───────────────────────────────────────────────────────

_REGIONES_2 = {"A": (98, 112), "B": (242, 112), "AB": (170, 112)}
_REGIONES_3 = {
    "A": (118, 92), "B": (222, 92), "C": (170, 196),
    "AB": (170, 82), "AC": (138, 148), "BC": (202, 148), "ABC": (170, 124),
}


def _conjuntos(spec: dict) -> tuple[str, int, int, list[str]]:
    _sin_claves_extra(spec, {"tipo", "titulo", "nombres", "universo", "regiones", "fuera"}, "conjuntos")
    nombres = spec.get("nombres")
    if not isinstance(nombres, list) or len(nombres) not in (2, 3):
        raise EspecificacionNoValida("«nombres» debe tener 2 o 3 conjuntos")
    nombres = [_texto(n, "nombres", 12) for n in nombres]
    if any(not n for n in nombres) or len(set(nombres)) != len(nombres):
        raise EspecificacionNoValida("los nombres de los conjuntos deben ser distintos y no vacíos")
    universo = _texto(spec.get("universo", "U"), "universo", 12)
    regiones = spec.get("regiones") or {}
    if not isinstance(regiones, dict):
        raise EspecificacionNoValida("«regiones» debe ser un objeto")
    anclas = _REGIONES_2 if len(nombres) == 2 else _REGIONES_3
    # Las regiones se nombran con las letras A, B, C (posición), no con los
    # nombres: así «AB» significa siempre «en el primero y el segundo».
    for clave in regiones:
        if clave not in anclas:
            raise EspecificacionNoValida(f"región no admitida «{clave}» (usa {', '.join(anclas)})")

    def elementos(valor: Any, campo: str) -> list[str]:
        if valor is None:
            return []
        if not isinstance(valor, list) or len(valor) > 8:
            raise EspecificacionNoValida(f"«{campo}» debe ser una lista de como mucho 8 elementos")
        return [_texto(e, campo, 8) for e in valor]

    ancho, alto = 340, 236 if len(nombres) == 3 else 200
    c: list[str] = [
        f'<rect x="4" y="4" width="{ancho - 8}" height="{alto - 8}" rx="6" fill="#FFFFFF" stroke="{TINTA}" stroke-width="1.5"/>',
        _txt(16, 22, universo, tam=13, ancla="start", peso="bold"),
    ]
    if len(nombres) == 2:
        circulos = [(135, 112, 72), (205, 112, 72)]
        posiciones = [(88, 44), (252, 44)]
    else:
        circulos = [(145, 100, 62), (195, 100, 62), (170, 146, 62)]
        posiciones = [(76, 46), (264, 46), (170, 226)]
    colores = (ACENTO, ACENTO_2, "#047857")
    for (cx, cy, r), (lx, ly), nombre, color in zip(circulos, posiciones, nombres, colores):
        c.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" fill-opacity="0.08" stroke="{color}" stroke-width="2"/>')
        c.append(_txt(lx, ly, nombre, tam=14, color=color, peso="bold"))
    for clave, (ax, ay) in anclas.items():
        lista = elementos(regiones.get(clave), f"regiones.{clave}")
        filas = [", ".join(lista[i:i + 3]) for i in range(0, len(lista), 3)]
        for j, fila in enumerate(filas):
            c.append(_txt(ax, ay + (j - (len(filas) - 1) / 2) * 14 + 4, fila, tam=12))
    fuera = elementos(spec.get("fuera"), "fuera")
    if fuera:
        c.append(_txt(ancho - 14, alto - 14, ", ".join(fuera), tam=12, ancla="end"))
    return "Diagrama de conjuntos " + ", ".join(nombres), ancho, alto, c


# ─── plano_cartesiano ───────────────────────────────────────────────────────


def _recortar(xa: float, ya: float, xb: float, yb: float, caja: tuple[float, float, float, float]):
    """Liang–Barsky: el tramo del segmento dentro de la caja, o None."""
    xmin, xmax, ymin, ymax = caja
    dx, dy = xb - xa, yb - ya
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, xa - xmin), (dx, xmax - xa), (-dy, ya - ymin), (dy, ymax - ya)):
        if p == 0:
            if q < 0:
                return None
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return xa + t0 * dx, ya + t0 * dy, xa + t1 * dx, ya + t1 * dy


def _plano_cartesiano(spec: dict) -> tuple[str, int, int, list[str]]:
    _sin_claves_extra(
        spec, {"tipo", "titulo", "xmin", "xmax", "ymin", "ymax", "paso", "puntos", "rectas", "parabolas"}, "plano_cartesiano"
    )
    xmin, xmax = _num(spec, "xmin", defecto=-5.0), _num(spec, "xmax", defecto=5.0)
    ymin, ymax = _num(spec, "ymin", defecto=-5.0), _num(spec, "ymax", defecto=5.0)
    if xmax <= xmin or ymax <= ymin:
        raise EspecificacionNoValida("el rango del plano está vacío")
    paso = _num(spec, "paso", defecto=1.0, minimo=1e-6)
    mx = _marcas(xmin, xmax, paso, 20, "paso")
    my = _marcas(ymin, ymax, paso, 20, "paso")
    puntos = _lista(spec, "puntos", 8)
    rectas = _lista(spec, "rectas", 4)
    parabolas = _lista(spec, "parabolas", 2)

    lado = 300
    m0, m1 = 24.0, lado - 24.0
    caja = (xmin, xmax, ymin, ymax)

    def px(x: float) -> float:
        return m0 + (x - xmin) / (xmax - xmin) * (m1 - m0)

    def py(y: float) -> float:
        return m1 - (y - ymin) / (ymax - ymin) * (m1 - m0)

    rejilla = "".join(f"M{_p(px(x))} {_p(m0)}V{_p(m1)}" for x in mx) + "".join(
        f"M{_p(m0)} {_p(py(y))}H{_p(m1)}" for y in my
    )
    c: list[str] = [f'<path d="{rejilla}" stroke="{REJILLA}" fill="none"/>']
    # Ejes (si el origen está a la vista) con flechas y números.
    if ymin <= 0 <= ymax:
        c.append(f'<line x1="{_p(m0)}" y1="{_p(py(0))}" x2="{_p(m1 + 8)}" y2="{_p(py(0))}" stroke="{TINTA}" stroke-width="1.5"/>')
        c.append(_flecha(m1 + 12, py(0), 1, 0))
        c.append(_txt(m1 + 10, py(0) - 8, "x", tam=12, peso="bold"))
    if xmin <= 0 <= xmax:
        c.append(f'<line x1="{_p(px(0))}" y1="{_p(m1)}" x2="{_p(px(0))}" y2="{_p(m0 - 8)}" stroke="{TINTA}" stroke-width="1.5"/>')
        c.append(_flecha(px(0), m0 - 12, 0, -1))
        c.append(_txt(px(0) + 10, m0 - 6, "y", tam=12, peso="bold"))
    salto = 1 if len(mx) <= 12 else 2
    eje_y = py(0) if ymin <= 0 <= ymax else m1
    eje_x = px(0) if xmin <= 0 <= xmax else m0
    c.append(
        '<g font-size="9" fill="#4B5563">'
        + "".join(_txt(px(x), eje_y + 13, _fmt(x)) for i, x in enumerate(mx) if i % salto == 0 and abs(x) > 1e-9)
        + '<g text-anchor="end">'
        + "".join(_txt(eje_x - 4, py(y) + 3, _fmt(y)) for i, y in enumerate(my) if i % salto == 0 and abs(y) > 1e-9)
        + "</g></g>"
    )

    colores = (ACENTO, ACENTO_2, "#047857", "#7C3AED")
    for i, r in enumerate(rectas):
        _sin_claves_extra(r, {"m", "b", "x", "etiqueta"}, f"rectas[{i}]")
        color = colores[i % len(colores)]
        if "x" in r and r["x"] is not None:
            if "m" in r or "b" in r:
                raise EspecificacionNoValida(f"rectas[{i}]: usa «x» (vertical) o «m» y «b», no ambos")
            xv = _num(r, "x")
            tramo = _recortar(xv, ymin, xv, ymax, caja)
        else:
            m, b = _num(r, "m"), _num(r, "b", defecto=0.0)
            tramo = _recortar(xmin, m * xmin + b, xmax, m * xmax + b, caja)
        if tramo is None:
            continue
        xa, ya, xb, yb = tramo
        c.append(f'<line x1="{_p(px(xa))}" y1="{_p(py(ya))}" x2="{_p(px(xb))}" y2="{_p(py(yb))}" stroke="{color}" stroke-width="2.5"/>')
        etiqueta = _texto(r.get("etiqueta"), f"rectas[{i}].etiqueta")
        if etiqueta:
            # A un 80 % del tramo visible y a la derecha de la recta: lejos del
            # borde, donde suele acabar también una parábola.
            ex = px(xa + 0.8 * (xb - xa))
            ey = py(ya + 0.8 * (yb - ya))
            c.append(_txt(min(ex + 8, m1 - 4), min(max(ey + 4, m0 + 12), m1 - 4), etiqueta, ancla="start" if ex + 8 < m1 - 60 else "end", color=color, peso="bold"))

    for i, q in enumerate(parabolas):
        _sin_claves_extra(q, {"a", "b", "c", "etiqueta"}, f"parabolas[{i}]")
        a, b, cc = _num(q, "a"), _num(q, "b", defecto=0.0), _num(q, "c", defecto=0.0)
        if a == 0:
            raise EspecificacionNoValida(f"parabolas[{i}]: «a» no puede ser 0 (eso es una recta)")
        color = colores[(len(rectas) + i) % len(colores)]
        n = 32
        xs = [xmin + (xmax - xmin) * k / n for k in range(n + 1)]
        trazo, abierto, ultimo = [], False, None
        for xa, xb in zip(xs, xs[1:]):
            tramo = _recortar(xa, a * xa * xa + b * xa + cc, xb, a * xb * xb + b * xb + cc, caja)
            if tramo is None:
                abierto = False
                continue
            p, q2, r2, s = tramo
            if not abierto:
                trazo.append(f"M{_p(px(p))} {_p(py(q2))}")
            trazo.append(f"L{_p(px(r2))} {_p(py(s))}")
            abierto, ultimo = True, (r2, s)
        if trazo:
            c.append(f'<path d="{"".join(trazo)}" stroke="{color}" stroke-width="2.5" fill="none"/>')
            etiqueta = _texto(q.get("etiqueta"), f"parabolas[{i}].etiqueta")
            if etiqueta and ultimo:
                # Al final del trazo, por fuera de la curva (a su derecha).
                lx = px(ultimo[0])
                c.append(_txt(min(lx + 6, m1 - 2), min(max(py(ultimo[1]) + 12, m0 + 12), m1 - 4), etiqueta, ancla="start" if lx + 6 < m1 - 40 else "end", color=color, peso="bold"))

    for i, pt in enumerate(puntos):
        _sin_claves_extra(pt, {"x", "y", "etiqueta"}, f"puntos[{i}]")
        x, y = _num(pt, "x"), _num(pt, "y")
        if not (xmin <= x <= xmax and ymin <= y <= ymax):
            raise EspecificacionNoValida(f"puntos[{i}] queda fuera del plano")
        c.append(f'<circle cx="{_p(px(x))}" cy="{_p(py(y))}" r="4" fill="{TINTA}"/>')
        etiqueta = _texto(pt.get("etiqueta"), f"puntos[{i}].etiqueta")
        if etiqueta:
            c.append(_txt(px(x) + 7, py(y) - 7, etiqueta, tam=12, ancla="start", peso="bold"))

    return "Plano cartesiano", lado, lado, c


# ─── poligono ───────────────────────────────────────────────────────────────


def _poligono(spec: dict) -> tuple[str, int, int, list[str]]:
    _sin_claves_extra(spec, {"tipo", "titulo", "vertices", "etiquetas_vertices", "etiquetas_lados", "angulo_recto_en"}, "poligono")
    vertices = spec.get("vertices")
    if not isinstance(vertices, list) or not 3 <= len(vertices) <= 8:
        raise EspecificacionNoValida("«vertices» debe tener entre 3 y 8 puntos [x, y]")
    pts: list[tuple[float, float]] = []
    for i, v in enumerate(vertices):
        if not isinstance(v, list) or len(v) != 2:
            raise EspecificacionNoValida(f"vertices[{i}] debe ser [x, y]")
        pts.append((_num({"x": v[0]}, "x"), _num({"y": v[1]}, "y")))
    n = len(pts)
    area2 = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    if abs(area2) < 1e-9:
        raise EspecificacionNoValida("el polígono no tiene área (vértices alineados)")

    def etiquetas(clave: str) -> list[str]:
        valor = spec.get(clave) or []
        if not isinstance(valor, list) or len(valor) > n:
            raise EspecificacionNoValida(f"«{clave}» debe ser una lista de como mucho {n} etiquetas")
        return [_texto(e, clave, 12) for e in valor] + [""] * (n - len(valor))

    ev, el = etiquetas("etiquetas_vertices"), etiquetas("etiquetas_lados")
    rectos = spec.get("angulo_recto_en")
    if rectos is None:
        rectos = []  # ¡no `or []`!: el vértice 0 es un índice válido
    if isinstance(rectos, int) and not isinstance(rectos, bool):
        rectos = [rectos]
    if not isinstance(rectos, list) or any(isinstance(k, bool) or not isinstance(k, int) or not 0 <= k < n for k in rectos):
        raise EspecificacionNoValida("«angulo_recto_en» debe ser un índice de vértice (o una lista)")

    # Margen horizontal mayor: las etiquetas de lado («12,5 cm») son anchas.
    ancho, alto, margen_x, margen_y = 320, 260, 56.0, 34.0
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    escala = min((ancho - 2 * margen_x) / ((max(xs) - min(xs)) or 1), (alto - 2 * margen_y) / ((max(ys) - min(ys)) or 1))
    ox = (ancho - (max(xs) - min(xs)) * escala) / 2
    oy = (alto - (max(ys) - min(ys)) * escala) / 2
    q = [(ox + (x - min(xs)) * escala, alto - oy - (y - min(ys)) * escala) for x, y in pts]
    cx, cy = sum(p[0] for p in q) / n, sum(p[1] for p in q) / n

    c: list[str] = [
        '<polygon points="' + " ".join(f"{_p(x)},{_p(y)}" for x, y in q)
        + f'" fill="{ACENTO}" fill-opacity="0.08" stroke="{TINTA}" stroke-width="2" stroke-linejoin="round"/>'
    ]
    for k in rectos:
        (x, y), (xa, ya), (xb, yb) = q[k], q[k - 1], q[(k + 1) % n]
        ua = ((xa - x), (ya - y)); na = math.hypot(*ua) or 1
        ub = ((xb - x), (yb - y)); nb = math.hypot(*ub) or 1
        t = 11
        a = (x + ua[0] / na * t, y + ua[1] / na * t)
        b = (x + ub[0] / nb * t, y + ub[1] / nb * t)
        d = (a[0] + ub[0] / nb * t, a[1] + ub[1] / nb * t)
        c.append(f'<polyline points="{_p(a[0])},{_p(a[1])} {_p(d[0])},{_p(d[1])} {_p(b[0])},{_p(b[1])}" fill="none" stroke="{TINTA}"/>')
    for i, (x, y) in enumerate(q):
        if ev[i]:
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy) or 1
            c.append(_txt(x + dx / d * 15, y + dy / d * 15 + 4, ev[i], tam=13, peso="bold"))
        if el[i]:
            (xa, ya), (xb, yb) = q[i], q[(i + 1) % n]
            mx_, my_ = (xa + xb) / 2, (ya + yb) / 2
            nx, ny = -(yb - ya), xb - xa
            d = math.hypot(nx, ny) or 1
            if (mx_ + nx / d - cx) ** 2 + (my_ + ny / d - cy) ** 2 < (mx_ - cx) ** 2 + (my_ - cy) ** 2:
                nx, ny = -nx, -ny
            ux = nx / d
            # Lado casi vertical: el texto se alinea HACIA FUERA para no pisarlo.
            ancla = "middle" if abs(ux) < 0.7 else ("end" if ux < 0 else "start")
            sep = 14 if ancla == "middle" else 7
            c.append(_txt(mx_ + ux * sep, my_ + ny / d * sep + 4, el[i], ancla=ancla, color=ACENTO))
    return "Figura geométrica", ancho, alto, c


# ─── API pública ────────────────────────────────────────────────────────────

_DIBUJANTES = {
    "recta_numerica": _recta_numerica,
    "conjuntos": _conjuntos,
    "plano_cartesiano": _plano_cartesiano,
    "poligono": _poligono,
}


def generar(spec: Any) -> str:
    """SVG determinista para `spec`, o `EspecificacionNoValida`.

    Lo devuelto SIEMPRE cumple `contrato.svg.problemas_svg` y queda por
    debajo de 5120 bytes (regla estricta de la app); si no, se lanza
    `SvgFueraDeContrato` en lugar de devolverlo.
    """
    if not isinstance(spec, dict):
        raise EspecificacionNoValida("la especificación debe ser un objeto JSON")
    tipo = spec.get("tipo")
    if tipo not in _DIBUJANTES:
        raise EspecificacionNoValida(f"«tipo» debe ser uno de: {', '.join(TIPOS)}")
    titulo_defecto, ancho, alto, cuerpo = _DIBUJANTES[tipo](spec)
    titulo = _texto(spec.get("titulo"), "titulo", MAX_TITULO) or titulo_defecto
    svg = _envolver(ancho, alto, titulo, cuerpo)
    problema = problemas_svg(svg)
    if problema is None and len(svg.encode("utf-8")) >= MAX_BYTES_SVG:
        # El contrato admite hasta 5120 bytes; la app (lib/ingesta/svg.ts),
        # «menos de 5 KB» ESTRICTO. Se cumple la regla más estricta.
        problema = f"el SVG no queda por debajo de {MAX_BYTES_SVG} bytes"
    if problema:
        # Con los límites de cada tipo no debería pasar nunca; si pasa, es un
        # fallo del generador y no se entrega un SVG que el contrato rechazaría.
        raise SvgFueraDeContrato(f"el SVG generado no cumple el contrato: {problema}")
    return svg


__all__ = ["EspecificacionNoValida", "MAX_BYTES_SVG", "SvgFueraDeContrato", "TIPOS", "generar"]
