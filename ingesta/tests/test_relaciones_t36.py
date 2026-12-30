"""T36 · Capítulo de producto cartesiano y relaciones («Funciones I: Relaciones»).

El capítulo salía con 0 métodos, 0 procedimientos y 0 ejercicios: sus resultados
son listas de pares, diagramas y alternativas, que el armador general no sabe
calcular. Ahora el verificador entiende conjuntos (por extensión y por
comprensión), relaciones con una regla, la igualdad de pares y el producto
cartesiano escrito con letras; el capítulo se arma desde sus definiciones.

Los enunciados de estas pruebas son propios (no son del libro).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica, validar_paquete
from extraccion.capitulo import DatosCapitulo, _bloques, armar_capitulo, marcar_revisado
from extraccion import relaciones as RE
from extraccion.pagina import validar_pagina
from verificador import relaciones as VR
from verificador.base import ErrorVerificacion
from verificador.latex import validar_latex
from verificador.verificar import verificar_cadena, verificar_ejercicio

CATALOGO = Path(__file__).resolve().parent.parent / "demo-catalogo-sintetico.json"
POLITICA = Politica()


# ── 1. Verificador ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("enunciado, respuesta", [
    (r"A=\{4;7\};\ B=\{1;2;9\};\ n(A \times B)", "6"),
    (r"A=\{p;q;r\};\ B=\{0;1\};\ n(B \times A)", "6"),  # letras como elementos
    (r"A=\{x \in \mathbb{N} / 3<x \le 6\};\ B=\{x \in \mathbb{Z} / -1 \le x \le 1\};\ n(A \times B)", "9"),
    (r"n(A)=5;\ n(B)=2;\ n(A \times B)", "10"),
    (r"n(A)=(5);\ n(B)=(2);\ n(A \times B)", "10"),  # así llega una plantilla sustituida
    (r"A=\{2;4;6\};\ B=\{1;5\};\ R=\{(x;y) \in A \times B / x+y>6\};\ n(R)", "4"),
    (r"A=\{1;2;3\};\ B=\{1;4;9\};\ R=\{(x;y) \in A \times B / y=x^{2}\};\ n(R)", "3"),
    (r"A=\{1;2;3;4\};\ B=\{2;3\};\ R=\{(x;y) \in A \times B / x<y \wedge x+y \ne 5\};\ n(R)", "2"),
    (r"(x-2;\ 11)=(6;\ y+1);\ x y", "80"),
    (r"(3m;\ n)=(12;\ m-7);\ m+n", "1"),
    (r"A \times B=\{(3;1), (6;1), (3;a), (6;8), (10;b), (10;8)\};\ a+b", "9"),
    (r"A=\{1;3\};\ B=\{2;4\};\ R=\{(x;y) \in A \times B / x<y\};\ n(R)", "n(R) = 3"),
])
def test_verifica_relaciones(enunciado, respuesta):
    assert VR.es_relacion(enunciado)
    ok, _ = VR.comprobar(enunciado, respuesta)
    assert ok
    assert verificar_ejercicio({"enunciado": enunciado, "respuesta": respuesta}).ok


def test_rechaza_una_clave_falsa():
    assert not verificar_ejercicio({"enunciado": r"A=\{4;7\};\ B=\{1;2;9\};\ n(A \times B)", "respuesta": "5"}).ok


@pytest.mark.parametrize("enunciado", [
    r"A=\{x \in \mathbb{N} / x>3\};\ B=\{1\};\ n(A \times B)",                 # infinito
    r"(x+y;\ 2)=(5;\ x+y-3);\ x",                                             # sin solución
    r"(x+y;\ 2)=(5;\ 2);\ x",                                                 # no determina x
    r"A \times B=\{(1;2), (1;a), (2;b)\};\ a+b",                              # nunca es A × B
    r"A=\{1;2\};\ R=\{(x;y) \in A \times B / x<y\};\ n(R)",                   # falta B
])
def test_rechaza_datos_que_no_bastan(enunciado):
    with pytest.raises(ErrorVerificacion):
        VR.analizar_relacional(enunciado)


@pytest.mark.parametrize("texto", [
    r"a+b=5;\ a b=6;\ a^{2}+b^{2}",          # valor numérico condicionado (T31)
    r"x \in \langle 2; 5 \rangle",            # intervalo (T32)
    r"A=\{1;2\};\ A \cup B",
    r"(x+1)(x-1)=0",
    r"x^{2}=4",
    r"\begin{cases} x+y=5 \\ x-y=1 \end{cases}",
])
def test_no_confunde_otros_temas(texto):
    assert not VR.es_relacion(texto)


def test_plantillas_con_tres_huecos():
    r = verificar_ejercicio({"es_plantilla": True, "enunciado": r"(3x-{a};\ {b})=({c};\ y+2);\ x+y",
                             "formula_respuesta": "({c}+{a})/3+{b}-2",
                             "variables": {"a": [1, 4], "b": [5, 9], "c": [2, 5]}})
    assert r.ok, r
    malo = verificar_ejercicio({"es_plantilla": True, "enunciado": r"n(A)={a};\ n(B)={b};\ n(A \times B)",
                                "formula_respuesta": "{a}+{b}", "variables": {"a": [2, 3], "b": [4]}})
    assert not malo.ok


def test_pasos_de_un_procedimiento():
    base = r"A=\{2;4;6\};\ B=\{1;5\};\ R=\{(x;y) \in A \times B / x+y>6\};\ n(R)"
    bien = (base + r" \implies A \times B=\{(2;1), (2;5), (4;1), (4;5), (6;1), (6;5)\}"
            r" \implies R=\{(2;5), (4;5), (6;1), (6;5)\} \implies n(R) = 4")
    assert verificar_cadena(bien).ok
    assert not verificar_cadena(base + r" \implies R=\{(2;5), (4;5)\}").ok
    assert not verificar_cadena(base + r" \implies n(R) = 5").ok
    pares = r"(x-2;\ 11)=(6;\ y+1);\ x y"
    assert verificar_cadena(pares + r" \implies x-2=6 \implies x=8 \implies y=10 \implies x y = 8 \cdot 10 = 80").ok
    assert not verificar_cadena(pares + r" \implies x=9").ok
    letras = r"A \times B=\{(3;1), (6;1), (3;a), (6;8), (10;b), (10;8)\};\ a+b"
    assert verificar_cadena(letras + r" \implies A=\{3;6;10\} \implies B=\{1;8\} \implies a=8 \implies b=1"
                            r" \implies a+b = 9").ok


def test_latex_de_conjuntos_y_relaciones():
    assert validar_latex(r"A=\{x \in \mathbb{N} / 1<x<5\};\ B=\{2;3\};\ "
                         r"R=\{(x;y) \in A \times B / y \ge x \wedge x \ne 3\};\ n(R)").ok
    assert not validar_latex(r"A=\{\alpha;2\};\ B=\{3\};\ n(A \times B)").ok


# ── 2. Voz ──────────────────────────────────────────────────────────────────

def test_voz_sin_simbolos():
    v = RE.voz(r"A=\{2;4\};\ B=\{1;3;5\};\ R=\{(x;y) \in A \times B / x+y \le 5\};\ n(R)")
    assert v.startswith("Si A es el conjunto formado por 2 y 4")
    assert "menor o igual que" in v and v.endswith("¿cuántos pares tiene R?")
    assert not any(c in v for c in "\\{}<>=")
    assert RE.voz(r"(2x;\ y-1)=(8;\ 3);\ x y").endswith("calcula equis por ye.")


# ── 3. Capítulo completo ────────────────────────────────────────────────────

def _paginas(con_titulo: bool = True) -> list[dict]:
    bloques_1 = ([{"tipo": "titulo", "texto": "Funciones II: relaciones entre conjuntos"}] if con_titulo else []) + [
        {"tipo": "definicion", "texto": "Dados dos conjuntos P y Q, el producto cartesiano P × Q es el conjunto de "
                                        "los pares ordenados (p; q) con p en P y q en Q."},
        {"tipo": "ejemplo_resuelto", "texto": "Sean P = {2; 8} y Q = {1; 4; 6}. Forma P × Q.", "katex": None,
         "pasos": []},
        {"tipo": "definicion", "texto": "Una relación de P en Q es un subconjunto de P × Q."},
    ]
    bloques_2 = [
        {"tipo": "ejercicio", "texto": "Halla los pares de la relación con regla x + y = 9.", "katex": None},
        {"tipo": "ejercicio", "texto": "Indica el valor de verdad de las proposiciones.", "katex": None},
    ]
    crudas = [{"pagina": 70, "tipo_pagina": "contenido", "bloques": bloques_1},
              {"pagina": 71, "tipo_pagina": "ejercicios", "bloques": bloques_2}]
    return [validar_pagina(json.dumps(p, ensure_ascii=False), p["pagina"])[0] for p in crudas]


@pytest.mark.parametrize("con_titulo", [True, False])
def test_capitulo_de_relaciones_completo_e_importable(con_titulo):
    b = armar_capitulo(_paginas(con_titulo), DatosCapitulo(numero=21), cargar_catalogo(CATALOGO), POLITICA)
    r = b.resumen
    assert r["metodos"] == 3 and r["procedimientos"] == 5 and r["procedimientos_con_ahora_tu"] == 5, r
    assert r["ejercicios"] == 12 and all(r["ejercicios_por_nivel"][n] == 4 for n in ("Básico", "Intermedio", "Avanzado"))
    assert r["plantillas"] == 3 and r["ejercicios_con_3_pistas"] == 12
    plantillas = [e for e in b.paquete["ejercicios"] if e["es_plantilla"]]
    assert any({"a", "b", "c"} <= set(e["variables"]) for e in plantillas)
    assert all(e["revision_humana"]["pendiente"] for e in b.paquete["ejercicios"])
    # el primer procedimiento usa los conjuntos de la lectura
    assert b.paquete["procedimientos"][0]["enunciado_katex"].startswith(r"A=\{2;8\};\ B=\{1;4;6\}")
    assert not [h for h in b.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    marcar_revisado(b.paquete)
    informe = validar_paquete(b.paquete, cargar_catalogo(CATALOGO), POLITICA).a_dict()
    assert informe["ok"] and informe["importable"], [h for h in informe["hallazgos"] if h["severidad"] == "error"]


def test_otro_capitulo_no_se_arma_como_relaciones():
    paginas = [{"pagina": 5, "tipo_pagina": "contenido", "bloques": [
        {"tipo": "titulo", "texto": "Productos notables"},
        {"tipo": "regla", "texto": "Binomio al cuadrado", "katex": "(a+b)^{2} = a^{2} + 2ab + b^{2}"}]}]
    contenidos = [validar_pagina(json.dumps(p, ensure_ascii=False), p["pagina"])[0] for p in paginas]
    assert not RE.es_capitulo(_bloques(contenidos))
