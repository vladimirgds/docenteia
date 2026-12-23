"""T31 · Valores condicionados (cap. «Productos notables III»).

El enunciado junta dos condiciones y lo que se pide: `a+b=5;\\ ab=6;\\ a^{2}+b^{2}`.
El verificador resuelve las condiciones con SymPy y exige que lo pedido tenga un
ÚNICO valor en todas las soluciones (si sale ±, hace falta la condición del signo,
«a > b > 0»). Los pasos del libro se usan si TODOS se comprueban; si no, los
escribe el sistema con el producto notable que relaciona los datos.
Ejemplos genéricos, no del libro.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica
from extraccion import algebra as AL
from extraccion import condicionado as CO
from extraccion.capitulo import DatosCapitulo, armar_capitulo
from verificador.condicionado import analizar_condicionado, es_condicionado, piezas
from verificador.latex import validar_latex, validar_locucion
from verificador.verificar import verificar_cadena, verificar_ejercicio

CATALOGO = Path(__file__).resolve().parents[1] / "demo-catalogo-sintetico.json"
POLITICA = Politica(aislamiento=False)


def ok(enunciado: str, respuesta: str) -> bool:
    return verificar_ejercicio({"enunciado": enunciado, "respuesta": respuesta}).ok


# ── Verificador ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("enunciado,respuesta", [
    ("p+q=5;\\ p q=6;\\ p^{2}+q^{2}", "13"),
    ("p-q=3;\\ p q=10;\\ p^{2}+q^{2}", "29"),
    ("p-q=3;\\ p q=10;\\ M=p^{2}+q^{2}", "M = 29"),
    ("p^{2}+q^{2}=29;\\ p q=10;\\ (p-q)^{2}", "9"),
    ("p^{2}+q^{2}=10;\\ p+q=4;\\ T=p q", "3"),                      # se halla el producto
    ("p^{2}+q^{2}=29;\\ p q=10;\\ D=p-q;\\ p>q>0", "3"),            # el signo lo da la condición
    ("p^{2}+q^{2}=29,\\ p q=10,\\ D=p-q\\ (p>q>0)", "3"),           # notación del modelo
    ("p+q=k;\\ p q=k^{2};\\ p^{2}+q^{2}", "-k^{2}"),                # con parámetro
    ("p+q=5 \\quad p q=6 \\quad p^{2}+q^{2}", "13"),
])
def test_valor_correcto(enunciado, respuesta):
    assert es_condicionado(enunciado)
    assert ok(enunciado, respuesta)


@pytest.mark.parametrize("enunciado,respuesta", [
    ("p+q=5;\\ p q=6;\\ p^{2}+q^{2}", "25"),          # olvida el 2pq
    ("p-q=3;\\ p q=10;\\ p^{2}+q^{2}", "-11"),        # signo del doble producto
    ("p^{2}+q^{2}=29;\\ p q=10;\\ D=p-q;\\ p>q>0", "-3"),
])
def test_valor_incorrecto_se_rechaza(enunciado, respuesta):
    assert not ok(enunciado, respuesta)


def test_valor_ambiguo_sin_condicion_del_signo():
    # p − q = ±3: sin «p > q» no hay un único valor.
    with pytest.raises(Exception, match="único valor"):
        analizar_condicionado("p^{2}+q^{2}=29;\\ p q=10;\\ D=p-q")
    assert not ok("p^{2}+q^{2}=29;\\ p q=10;\\ D=p-q", "3")


def test_piezas_y_deteccion():
    assert piezas("p+q=5, p q=6, p^{2}+q^{2}") == ["p+q=5", "p q=6", "p^{2}+q^{2}"]
    assert piezas("p^{2}+q^{2}=29;\\ D=p-q\\ (p>q>0)")[-1].strip("() ") == "p>q>0"
    assert not es_condicionado("x^2 - 5x + 6 = 0")
    assert not es_condicionado("p+q=5;\\ p^{2}+q^{2}")    # falta una condición


def test_cadena_de_pasos():
    base = "p+q=5;\\ p q=6;\\ p^{2}+q^{2}"
    bien = verificar_cadena(f"{base} \\implies (p+q)^2 = p^2 + q^2 + 2p q \\implies 25 = p^2 + q^2 + 12"
                            " \\implies p^2 + q^2 = 13")
    assert bien.ok, bien.motivo
    assert not verificar_cadena(f"{base} \\implies (p+q)^2 = p^2 + q^2 + 2p q \\implies 25 = p^2 + q^2 + 6"
                                " \\implies p^2 + q^2 = 19").ok


def test_latex():
    for t in ("p+q=5;\\ p q=6;\\ p^{2}+q^{2}", "p^{2}+q^{2}=29;\\ p q=10;\\ D=p-q;\\ p>q>0"):
        assert validar_latex(t).ok, t


# ── Ingesta ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("katex,esperado", [
    ("p+q=5,\\ p q=6,\\ p^2+q^2", "p+q=5;\\ p q=6;\\ p^2+q^2"),
    ("p+q=5 \\quad pq=6 \\quad p^{2}+q^{2}", "p+q=5;\\ p q=6;\\ p^{2}+q^{2}"),
    ("\\left\\{p-q=2\\right\\}, p q=3, \\left(p+q\\right)^{2}", None),   # se lee con las llaves
])
def test_armar_normaliza(katex, esperado):
    r = CO.armar(katex, AL.separar_letras)
    assert r is not None
    if esperado:
        assert AL._compacto(r) == AL._compacto(esperado)


def test_item_titulo_voz_y_pistas():
    it = AL.analizar("m+n=5;\\ m n=6;\\ m^{2}+n^{2}")
    assert it.tipo == "condicionado" and it.respuesta == "13"
    assert "binomio al cuadrado" in AL.titulo(it)
    voz = AL.locucion(it)
    assert validar_locucion(voz).ok and "eme por ene" in voz
    pistas = AL.pistas(it)
    assert len(pistas) == 3 and not any("^" in p or "\\" in p for p in pistas)
    # «m − n»: cuadrado de una diferencia.
    assert "diferencia" in AL.titulo(AL.analizar("m-n=1;\\ m n=6;\\ m^{2}+n^{2}"))


def test_sin_signo_se_completa_con_la_condicion():
    # El libro omite «a > b > 0» cuando el contexto lo da: el sistema la añade.
    it = AL.analizar("p^{2}+q^{2}=29;\\ p q=10;\\ D=p+q")
    assert it.tipo == "condicionado" and it.respuesta.endswith("7")
    assert "p > q > 0" in it.katex


def test_pasos_escritos_por_el_sistema():
    cad = AL.cadena([("p-q=3;\\ p q=10;\\ p^{2}+q^{2}", None)], "Calcula.")
    formulas = [f for f, _ in cad.pasos]
    assert formulas[0] == "(p - q)^2 = p^2 + q^2 - 2p q"
    assert formulas[-1].replace(" ", "").endswith("=29")
    assert cad.motivos and "sistema" in cad.motivos[0]
    # Con raíz: se pide p + q (positivos) → «S^2 = …» y luego «S = 7».
    cad = AL.cadena([("p^{2}+q^{2}=29;\\ p q=10;\\ S=p+q;\\ p>q>0", None)], "Calcula.")
    assert [f for f, _ in cad.pasos][-1].replace(" ", "") == "S=7"


def test_pasos_del_libro_si_cuadran():
    piezas_ = [("p+q=5;\\ p q=6;\\ p^{2}+q^{2}", None), ("(p+q)^2 = p^2 + q^2 + 2pq", "Binomio."),
               ("25 = p^2 + q^2 + 12", "Reemplazamos."), ("p^2 + q^2 = 13", "Despejamos.")]
    cad = AL.cadena(piezas_, "Calcula.")
    assert [f for f, _ in cad.pasos][-1] == "p^2 + q^2 = 13" and not cad.motivos
    malos = piezas_[:2] + [("25 = p^2 + q^2 + 6", "Reemplazamos."), ("p^2 + q^2 = 19", "Despejamos.")]
    cad = AL.cadena(malos, "Calcula.")
    assert cad.motivos and [f for f, _ in cad.pasos][-1].replace(" ", "").endswith("=13")


def test_variante_e_instancia_con_parametro():
    it = AL.analizar("p-q=3;\\ p q=10;\\ p^{2}+q^{2}")
    v = AL.variante(it, 1)
    assert v is not None and v.tipo == "condicionado" and AL._compacto(v.katex) != AL._compacto(it.katex)
    assert ok(v.katex, v.respuesta)
    # «12k» con k = 2 es 24 (no «1·22»).
    v = AL.variante(AL.analizar("x+y=3k;\\ x^{2}-y^{2}=12k;\\ x-y"), 1)
    assert v is not None and "24" in v.katex and "\\cdot" not in v.katex and v.respuesta == "4"
    # Con soluciones complejas no se practica (x + y = 2k, xy = 3k²).
    assert AL.variante(AL.analizar("x+y=2k;\\ x y=3k^{2};\\ x^{2}+y^{2}"), 1) is None


def test_plantilla_con_a_b_c_y_soluciones_reales():
    # Las incógnitas a, b pasan a x, y para que los huecos se llamen {a}, {b}, {c}.
    p = AL.plantilla(AL.analizar("a+b=7;\\ a b=(2)(3);\\ a^{2}+b^{2}"))
    assert p is not None and set(p.variables) == {"a", "b", "c"}, p
    assert "x" in p.enunciado and "y" in p.enunciado
    # x + y = {a}; xy = {b}·{c}: todas las combinaciones con a² ≥ 4bc (reales).
    assert all(a * a >= 4 * b * c for a in p.variables["a"] for b in p.variables["b"] for c in p.variables["c"])
    r = verificar_ejercicio({"es_plantilla": True, "enunciado": p.enunciado, "formula_respuesta": p.formula,
                             "variables": p.variables})
    assert r.ok, r.errores


def test_plantilla_no_confunde_una_letra_con_un_hueco():
    # «p = \frac{n}{q}»: la app leería «{q}» como un hueco sin declarar.
    p = AL.plantilla(AL.analizar("p-q=4;\\ p=\\frac{5}{q};\\ p^{2}+q^{2}"))
    if p is not None:
        assert set(re.findall(r"(?<!\{)\{([a-z])\}", p.enunciado)) <= set(p.variables)


# ── Capítulo completo ────────────────────────────────────────────────────────

def bloque(tipo, texto=None, katex=None, pasos=()):
    return {"tipo": tipo, "texto": texto, "katex": katex,
            "pasos": [{"katex": k, "explicacion": e} for k, e in pasos], "respuesta": None,
            "nivel": None, "parafraseado": False, "alternativas_omitidas": False, "grafico": None}


def paginas_condicionado(modelo: bool = False) -> list[dict]:
    """`modelo`: como lo lee la IA (comas y \\quad, \\left( \\right), la fórmula en el texto)."""
    def k(t: str) -> str:
        return t.replace("(", "\\left(").replace(")", "\\right)").replace(";\\ ", ", \\quad ") if modelo else t
    ejercicios = ["p+q=6;\\ p q=5;\\ p^{2}+q^{2}", "m-n=2;\\ m n=8;\\ m^{2}+n^{2}",
                  "r+s=9;\\ r s=(2)(7);\\ r^{2}+s^{2}", "p-q=5;\\ p q=-6;\\ M=p^{2}+q^{2}",
                  "u^{2}+v^{2}=20;\\ u+v=6;\\ T=u v", "p^{2}+q^{2}=34;\\ p q=15;\\ D=p-q;\\ p>q>0",
                  "p^{2}+q^{2}=5^{2};\\ p q=12;\\ S=p+q;\\ p > q > 0", "m-n=3;\\ m^{2}+n^{2}=29;\\ P=m n"]
    return [{"pagina": 28, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "Productos notables"),
        bloque("regla", "Si conoces la suma y el producto, el binomio al cuadrado da la suma de cuadrados."),
        bloque("ejemplo_resuelto", "Calcula M.", k("p+q=4;\\ p q=3;\\ M=p^{2}+q^{2}"),
               pasos=[("(p+q)^2 = p^2 + q^2 + 2pq", "Binomio."), ("16 = M + 6", "Reemplazamos."),
                      ("M = 10", "Despejamos.")]),
        bloque("ejemplo_resuelto", "Calcula N.", k("p-q=k;\\ p q=k^{2};\\ N=p^{2}+q^{2}"),
               pasos=[("(p-q)^2 = p^2 + q^2 - 2pq", "Diferencia."), ("k^2 = N - 2k^2", "Reemplazamos."),
                      ("N = 3k^2", "Despejamos.")]),
        bloque("ejemplo_resuelto", "Calcula Q.", k("m+n=7;\\ m n=-3;\\ Q=m^{2}+n^{2}"),
               pasos=[("(m+n)^2 = m^2 + n^2 + 2mn", "Binomio."), ("49 = Q - 6", "Reemplazamos."),
                      ("Q = 55", "Despejamos.")]),
        bloque("ejemplo_resuelto", "Calcula P.", k("p^{2}+q^{2}=10;\\ p-q=2;\\ P=p q"),
               pasos=[("(p-q)^2 = p^2 + q^2 - 2pq", "Diferencia."), ("4 = 10 - 2P", "Reemplazamos."),
                      ("P = 3", "Despejamos.")]),
    ]}, {"pagina": 29, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", f"Calcula: ${k(f)}$" if modelo else "Calcula.", None if modelo else f) for f in ejercicios
    ]}]


@pytest.mark.parametrize("modelo", [False, True])
def test_capitulo_de_valores_condicionados_es_importable(modelo):
    paginas = paginas_condicionado(modelo)
    b = armar_capitulo(paginas, DatosCapitulo(numero=10), cargar_catalogo(CATALOGO), POLITICA)
    r = b.resumen
    assert r["metodos"] >= 1 and r["procedimientos"] >= 3 and r["ejercicios"] >= 9, r
    assert r["procedimientos"] == r["procedimientos_con_ahora_tu"], r
    assert set(r["ejercicios_por_nivel"]) == {"Básico", "Intermedio", "Avanzado"}, r
    assert r["plantillas"] >= 3, r
    errores = [h for h in b.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    assert not errores, errores
    assert not [h for h in b.informe["hallazgos"] if h["codigo"] == "notacion_en_locucion"]
    P = b.paquete
    assert any(set(e.get("variables") or {}) == {"a", "b", "c"} for e in P["ejercicios"] if e["es_plantilla"])
    libro = {AL._compacto(CO.armar(b_["katex"] or "", AL.separar_letras) or b_["katex"] or "")
             for p in paginas_condicionado(False) for b_ in p["bloques"]}
    for e in P["ejercicios"]:
        assert es_condicionado(e["enunciado_katex"])
        assert AL._compacto(e["enunciado_katex"]) not in libro  # anti-plagio: sólo moldes
        if not e["es_plantilla"]:
            assert ok(e["enunciado_katex"], e["respuesta_correcta"])
    for p in P["procedimientos"]:
        assert AL._compacto(p["ahora_tu"]["enunciado_katex"]) not in libro
        assert all(not paso["titulo"].startswith("Paso ") for paso in p["pasos"])
