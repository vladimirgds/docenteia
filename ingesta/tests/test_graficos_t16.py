"""T16 — generador vectorial propio (`ingesta/graficos`).

Todo lo que sale de `generar` debe pasar la MISMA comprobación que el
validador del contrato aplica a `grafico_svg` (`contrato.svg.problemas_svg`):
< 5 KB, lista blanca de elementos, sin eventos ni referencias. Se prueba con
ejemplos, con los peores casos permitidos (tamaño) y con especificaciones
aleatorias (semilla fija).
"""

from __future__ import annotations

import json
import math
import random
import xml.etree.ElementTree as ET

import pytest

from contrato.svg import MAX_BYTES_SVG, problemas_svg
from graficos import EspecificacionNoValida, TIPOS, generar
from graficos.generador import SvgFueraDeContrato
from graficos.__main__ import main as cli

EJEMPLOS = {
    "recta_numerica": {
        "tipo": "recta_numerica", "min": -4, "max": 6,
        "intervalos": [{"desde": -2, "hasta": 3, "incluye_desde": True, "incluye_hasta": False}],
        "puntos": [{"valor": 5, "etiqueta": "P"}],
    },
    "conjuntos": {
        "tipo": "conjuntos", "nombres": ["A", "B"],
        "regiones": {"A": [1, 2, 3], "AB": [4, 5], "B": [6, 7]}, "fuera": [10],
    },
    "plano_cartesiano": {
        "tipo": "plano_cartesiano",
        "rectas": [{"m": 2, "b": -1, "etiqueta": "y = 2x − 1"}, {"x": 3}],
        "parabolas": [{"a": 0.5, "c": -3, "etiqueta": "f"}],
        "puntos": [{"x": 1, "y": 1, "etiqueta": "A(1, 1)"}],
    },
    "poligono": {
        "tipo": "poligono", "vertices": [[0, 0], [4, 0], [0, 3]],
        "etiquetas_vertices": ["A", "B", "C"], "etiquetas_lados": ["4 cm", "5 cm", "3 cm"],
        "angulo_recto_en": 0,
    },
}


def _cumple(svg: str) -> ET.Element:
    assert problemas_svg(svg) is None, problemas_svg(svg)
    assert len(svg.encode("utf-8")) < MAX_BYTES_SVG  # «menos de 5 KB», como la app
    return ET.fromstring(svg)


def _textos(raiz: ET.Element) -> list[str]:
    return ["".join(e.itertext()) for e in raiz.iter() if e.tag.endswith("}text")]


@pytest.mark.parametrize("tipo", TIPOS)
def test_cada_tipo_genera_un_svg_que_cumple_el_contrato(tipo):
    raiz = _cumple(generar(EJEMPLOS[tipo]))
    assert raiz.tag == "{http://www.w3.org/2000/svg}svg"
    assert raiz.get("role") is None and raiz.get("aria-label") is None  # fuera de la lista blanca de la app
    # <title> como PRIMER hijo: es el nombre accesible del gráfico.
    assert raiz[0].tag == "{http://www.w3.org/2000/svg}title" and raiz[0].text


@pytest.mark.parametrize("tipo", TIPOS)
def test_determinista(tipo):
    assert generar(EJEMPLOS[tipo]) == generar(json.loads(json.dumps(EJEMPLOS[tipo])))


def test_titulo_propio_y_escapado():
    svg = generar({**EJEMPLOS["poligono"], "titulo": 'Triángulo "ABC" <rectángulo>'})
    raiz = _cumple(svg)
    assert raiz[0].text == 'Triángulo "ABC" <rectángulo>'
    assert "<rectángulo>" not in svg


def test_etiquetas_maliciosas_se_escapan_nunca_se_interpretan():
    svg = generar({"tipo": "recta_numerica", "min": 0, "max": 5, "puntos": [{"valor": 1, "etiqueta": "<b onload=x>"}]})
    raiz = _cumple(svg)
    assert "<b onload" not in svg and "&lt;b onload=x&gt;" in svg
    assert "<b onload=x>" in _textos(raiz)


def test_angulo_recto_en_el_vertice_0():
    raiz = _cumple(generar(EJEMPLOS["poligono"]))
    assert len(raiz.findall("{http://www.w3.org/2000/svg}polyline")) == 1
    sin = _cumple(generar({**EJEMPLOS["poligono"], "angulo_recto_en": None}))
    assert len(sin.findall("{http://www.w3.org/2000/svg}polyline")) == 0


def test_intervalo_infinito_dibuja_flecha_y_extremo_abierto_va_vacio():
    raiz = _cumple(generar({
        "tipo": "recta_numerica", "min": -5, "max": 5,
        "intervalos": [{"desde": None, "hasta": -1, "incluye_hasta": False}],
    }))
    circulos = raiz.findall("{http://www.w3.org/2000/svg}circle")
    assert [c.get("fill") for c in circulos] == ["#FFFFFF"]
    # 2 flechas del eje + 1 del intervalo hacia −∞
    assert len(raiz.findall("{http://www.w3.org/2000/svg}polygon")) == 3


def test_recta_vertical_y_recta_fuera_de_la_vista():
    raiz = _cumple(generar({"tipo": "plano_cartesiano", "rectas": [{"x": 2}, {"m": 0, "b": 50}]}))
    lineas = [l for l in raiz.findall("{http://www.w3.org/2000/svg}line") if l.get("stroke-width") == "2.5"]
    assert len(lineas) == 1 and lineas[0].get("x1") == lineas[0].get("x2")


def test_venn_de_tres_con_elementos_en_todas_las_regiones():
    raiz = _cumple(generar({
        "tipo": "conjuntos", "nombres": ["P", "Q", "R"],
        "regiones": {k: [k.lower()] for k in ("A", "B", "C", "AB", "AC", "BC", "ABC")},
    }))
    textos = _textos(raiz)
    for k in ("a", "b", "c", "ab", "ac", "bc", "abc", "P", "Q", "R", "U"):
        assert k in textos


# ─── peores casos permitidos: siguen por debajo de 5 KB ──────────────────────

ETIQ = "W" * 24


def test_peor_caso_recta_numerica():
    _cumple(generar({
        "tipo": "recta_numerica", "titulo": "T" * 120, "min": -15, "max": 15, "paso": 1,
        "puntos": [{"valor": -15 + 3 * i + 0.37, "etiqueta": ETIQ} for i in range(10)],
        "intervalos": [{"desde": -14.33, "hasta": 14.77}, {"desde": None, "hasta": 1.11},
                       {"desde": -3.33, "hasta": None}, {"desde": 2.22, "hasta": 9.99}],
    }))


def test_peor_caso_conjuntos():
    _cumple(generar({
        "tipo": "conjuntos", "titulo": "T" * 120, "nombres": ["N" * 12, "M" * 12, "O" * 12], "universo": "U" * 12,
        "regiones": {k: ["E" * 8] * 8 for k in ("A", "B", "C", "AB", "AC", "BC", "ABC")},
        "fuera": ["F" * 8] * 8,
    }))


def test_peor_caso_plano_cartesiano():
    _cumple(generar({
        "tipo": "plano_cartesiano", "titulo": "T" * 120,
        "xmin": -10.5, "xmax": 9.5, "ymin": -10.5, "ymax": 9.5, "paso": 1,
        "rectas": [{"m": 0.33 * (i + 1), "b": -1.17 * i, "etiqueta": ETIQ} for i in range(4)],
        "parabolas": [{"a": 0.13, "b": 0.71, "c": -7.77, "etiqueta": ETIQ}, {"a": -0.21, "b": -0.33, "c": 6.66, "etiqueta": ETIQ}],
        "puntos": [{"x": -9.87 + 2.3 * i, "y": 8.76 - 2.1 * i, "etiqueta": ETIQ} for i in range(8)],
    }))


def test_peor_caso_poligono():
    _cumple(generar({
        "tipo": "poligono", "titulo": "T" * 120,
        "vertices": [[round(10 * math.cos(k * math.pi / 4), 3), round(10 * math.sin(k * math.pi / 4), 3)] for k in range(8)],
        "etiquetas_vertices": ["V" * 12] * 8, "etiquetas_lados": ["L" * 12] * 8, "angulo_recto_en": list(range(8)),
    }))


# ─── especificaciones no válidas ────────────────────────────────────────────

NO_VALIDAS = [
    ("no es objeto", ["recta_numerica"]),
    ("tipo desconocido", {"tipo": "histograma"}),
    ("clave extra", {"tipo": "recta_numerica", "min": 0, "max": 1, "svg": "<script/>"}),
    ("bool como número", {"tipo": "recta_numerica", "min": True, "max": 3}),
    ("texto como número", {"tipo": "recta_numerica", "min": "0", "max": 3}),
    ("NaN", {"tipo": "recta_numerica", "min": float("nan"), "max": 3}),
    ("infinito", {"tipo": "recta_numerica", "min": 0, "max": float("inf")}),
    ("enorme", {"tipo": "recta_numerica", "min": 0, "max": 1e5}),
    ("max <= min", {"tipo": "recta_numerica", "min": 3, "max": 3}),
    ("demasiadas marcas", {"tipo": "recta_numerica", "min": 0, "max": 100}),
    ("paso negativo", {"tipo": "recta_numerica", "min": 0, "max": 5, "paso": -1}),
    ("punto fuera", {"tipo": "recta_numerica", "min": 0, "max": 5, "puntos": [{"valor": 9}]}),
    ("intervalo al revés", {"tipo": "recta_numerica", "min": 0, "max": 5, "intervalos": [{"desde": 4, "hasta": 1}]}),
    ("demasiados intervalos", {"tipo": "recta_numerica", "min": 0, "max": 5, "intervalos": [{}] * 5}),
    ("etiqueta larga", {"tipo": "recta_numerica", "min": 0, "max": 5, "puntos": [{"valor": 1, "etiqueta": "x" * 25}]}),
    ("control en etiqueta", {"tipo": "recta_numerica", "min": 0, "max": 5, "puntos": [{"valor": 1, "etiqueta": "a\u0000b"}]}),
    ("venn de uno", {"tipo": "conjuntos", "nombres": ["A"]}),
    ("venn nombres repetidos", {"tipo": "conjuntos", "nombres": ["A", "A"]}),
    ("venn región desconocida", {"tipo": "conjuntos", "nombres": ["A", "B"], "regiones": {"ABC": [1]}}),
    ("venn demasiados elementos", {"tipo": "conjuntos", "nombres": ["A", "B"], "regiones": {"A": list(range(9))}}),
    ("plano vacío", {"tipo": "plano_cartesiano", "xmin": 2, "xmax": 1}),
    ("recta x y m a la vez", {"tipo": "plano_cartesiano", "rectas": [{"x": 1, "m": 2}]}),
    ("recta sin pendiente", {"tipo": "plano_cartesiano", "rectas": [{"b": 2}]}),
    ("parábola con a = 0", {"tipo": "plano_cartesiano", "parabolas": [{"a": 0, "b": 1}]}),
    ("punto fuera del plano", {"tipo": "plano_cartesiano", "puntos": [{"x": 50, "y": 0}]}),
    ("polígono de 2", {"tipo": "poligono", "vertices": [[0, 0], [1, 1]]}),
    ("polígono alineado", {"tipo": "poligono", "vertices": [[0, 0], [1, 1], [2, 2]]}),
    ("vértice mal formado", {"tipo": "poligono", "vertices": [[0, 0], [1], [2, 2]]}),
    ("ángulo recto bool", {"tipo": "poligono", "vertices": [[0, 0], [1, 0], [0, 1]], "angulo_recto_en": True}),
    ("ángulo recto fuera", {"tipo": "poligono", "vertices": [[0, 0], [1, 0], [0, 1]], "angulo_recto_en": 3}),
    ("título largo", {"tipo": "poligono", "vertices": [[0, 0], [1, 0], [0, 1]], "titulo": "t" * 121}),
]


@pytest.mark.parametrize("nombre,spec", NO_VALIDAS, ids=[n for n, _ in NO_VALIDAS])
def test_especificaciones_no_validas(nombre, spec):
    with pytest.raises(EspecificacionNoValida):
        generar(spec)


def test_el_mensaje_de_error_no_copia_el_contenido():
    with pytest.raises(EspecificacionNoValida) as e:
        generar({"tipo": "recta_numerica", "min": 0, "max": 5, "puntos": [{"valor": 1, "etiqueta": "SECRETO" * 4}]})
    assert "SECRETO" not in str(e.value)


# ─── especificaciones aleatorias: o error controlado, o SVG que cumple ───────


def _aleatoria(r: random.Random) -> dict:
    num = lambda: r.choice([r.randint(-12, 12), round(r.uniform(-12, 12), 3), 0])
    etiq = lambda: r.choice([None, "", "A", "x²+1", "<&>\"'", "W" * r.randint(1, 24)])
    tipo = r.choice(TIPOS)
    if tipo == "recta_numerica":
        a = r.randint(-15, 5)
        return {"tipo": tipo, "min": a, "max": a + r.randint(1, 30), "paso": r.choice([1, 2, 0.5]),
                "puntos": [{"valor": num(), "etiqueta": etiq(), "relleno": r.random() < 0.5} for _ in range(r.randint(0, 10))],
                "intervalos": [{"desde": r.choice([None, num()]), "hasta": r.choice([None, num()]),
                                "incluye_desde": r.random() < 0.5, "incluye_hasta": r.random() < 0.5} for _ in range(r.randint(0, 4))]}
    if tipo == "conjuntos":
        n = r.choice([2, 3])
        claves = ["A", "B", "AB"] if n == 2 else ["A", "B", "C", "AB", "AC", "BC", "ABC"]
        return {"tipo": tipo, "nombres": ["A", "B", "C"][:n],
                "regiones": {k: [str(num()) for _ in range(r.randint(0, 8))] for k in claves if r.random() < 0.8}}
    if tipo == "plano_cartesiano":
        return {"tipo": tipo, "xmin": -r.randint(1, 10), "xmax": r.randint(1, 10), "ymin": -r.randint(1, 10), "ymax": r.randint(1, 10),
                "rectas": [r.choice([{"m": num(), "b": num(), "etiqueta": etiq()}, {"x": num()}]) for _ in range(r.randint(0, 4))],
                "parabolas": [{"a": r.choice([0.25, -1, 2, 0.1]), "b": num(), "c": num(), "etiqueta": etiq()} for _ in range(r.randint(0, 2))],
                "puntos": [{"x": num(), "y": num(), "etiqueta": etiq()} for _ in range(r.randint(0, 8))]}
    n = r.randint(3, 8)
    return {"tipo": tipo, "vertices": [[num(), num()] for _ in range(n)],
            "etiquetas_vertices": [etiq() for _ in range(r.randint(0, n))],
            "etiquetas_lados": [etiq() for _ in range(r.randint(0, n))],
            "angulo_recto_en": r.choice([None, 0, n - 1, list(range(n))])}


def test_especificaciones_aleatorias():
    r = random.Random(20261213)
    generados = 0
    for _ in range(1000):
        spec = _aleatoria(r)
        try:
            svg = generar(spec)
        except SvgFueraDeContrato:
            pytest.fail("una especificación ADMITIDA produjo un SVG fuera de contrato")
        except EspecificacionNoValida:
            continue  # rechazo controlado (p. ej. un punto aleatorio fuera de rango)
        _cumple(svg)
        generados += 1
    # Muchas aleatorias se rechazan (puntos fuera de rango, polígonos sin
    # área); aun así cientos se dibujan, así que la prueba no es trivial.
    assert generados >= 400, generados


# ─── CLI ────────────────────────────────────────────────────────────────────


def test_cli_lista_y_error(tmp_path, capsys):
    entrada = tmp_path / "specs.json"
    entrada.write_text(json.dumps(list(EJEMPLOS.values()), ensure_ascii=False), encoding="utf-8")
    salida = tmp_path / "svgs.json"
    assert cli([str(entrada), str(salida)]) == 0
    svgs = json.loads(salida.read_text(encoding="utf-8"))
    assert len(svgs) == len(TIPOS) and all(problemas_svg(s) is None for s in svgs)

    mala = tmp_path / "mala.json"
    mala.write_text(json.dumps({"tipo": "poligono", "vertices": []}), encoding="utf-8")
    assert cli([str(mala)]) == 2
    assert "no válida" in capsys.readouterr().err


def test_red_de_seguridad_si_el_svg_no_cumpliera(monkeypatch):
    import graficos.generador as g

    monkeypatch.setattr(g, "problemas_svg", lambda _svg: "el SVG supera 5120 bytes")
    with pytest.raises(SvgFueraDeContrato):
        g.generar(EJEMPLOS["poligono"])


def test_peor_caso_plano_con_numeros_largos():
    # Marcas con decimales y magnitudes en el borde del rango (±10 000):
    # cada etiqueta numérica ocupa lo máximo posible.
    _cumple(generar({
        "tipo": "plano_cartesiano", "titulo": "T" * 120,
        "xmin": -9999.99, "xmax": -9993.39, "ymin": 9993.39, "ymax": 9999.99, "paso": 0.33,
        "rectas": [{"m": -0.77 * (i + 1), "b": 9999.99 - i, "etiqueta": ETIQ} for i in range(4)],
        "parabolas": [{"a": 0.13, "b": 0.71, "c": 9996.77, "etiqueta": ETIQ}, {"a": -0.21, "b": -0.33, "c": 9997.66, "etiqueta": ETIQ}],
        "puntos": [{"x": -9999.87 + 0.8 * i, "y": 9999.76 - 0.8 * i, "etiqueta": ETIQ} for i in range(8)],
    }))
    _cumple(generar({
        "tipo": "recta_numerica", "titulo": "T" * 120, "min": -9999.99, "max": -9990.09, "paso": 0.33,
        "puntos": [{"valor": -9999.87 + 0.9 * i, "etiqueta": ETIQ} for i in range(10)],
        "intervalos": [{"desde": -9999.11, "hasta": -9990.22}] * 4,
    }))
