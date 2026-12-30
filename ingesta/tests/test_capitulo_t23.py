"""T23 — ensamblado de un capítulo (páginas → contrato v2.2), pizarra y voz
separadas, marcadores de revisión humana y rutas `/libro/*` del servicio.

Todo sin red y sin material del cliente: páginas SINTÉTICAS escritas aquí, el
catálogo sintético de demostración y un PDF generado por la prueba.
"""

from __future__ import annotations

import io
import json
import re
import time
from pathlib import Path

import pytest
from PIL import Image

import servicio
from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica, validar_paquete
from extraccion import aritmetica as A
from extraccion import libro
from extraccion.capitulo import DatosCapitulo, DatosNoValidos, armar_capitulo, marcar_revisado
from extraccion.modelo import Respuesta, Uso
from extraccion.saneo import sanear_katex, sanear_voz
from extraccion.servicio import ContadorDiario
from verificador.latex import validar_latex, validar_locucion

CATALOGO = Path(__file__).resolve().parents[1] / "demo-catalogo-sintetico.json"
TOKEN = "t" * 40
POLITICA = Politica(aislamiento=False)  # las pruebas no lanzan procesos hijos


def bloque(tipo, texto=None, katex=None, pasos=(), respuesta=None, alternativas=False, parafraseado=False, grafico=None):
    return {"tipo": tipo, "texto": texto, "katex": katex, "respuesta": respuesta, "nivel": None,
            "parafraseado": parafraseado, "alternativas_omitidas": alternativas,
            "pasos": [{"katex": k, "explicacion": e} for k, e in pasos], "grafico": grafico}


def paginas_sinteticas() -> list[dict]:
    """Un capítulo inventado de operaciones con enteros (no es texto del libro)."""
    p1 = {"pagina": 10, "tipo_pagina": "contenido", "descartado": ["logotipo"], "bloques": [
        bloque("titulo", "MATEMÁTICA"),
        bloque("titulo", "Cálculo Con Enteros"),
        bloque("introduccion", "Aquí combinamos sumas, restas, productos y cocientes de números enteros."),
        bloque("regla", "SUMA DE IGUAL SIGNO. Si dos enteros tienen el mismo signo, se suman y se conserva el signo."),
        bloque("ejercicio", "Resuelve:"),
        bloque("ejercicio", katex="-3 - 6 ="), bloque("ejercicio", katex="-7 + 2 ="), bloque("ejercicio", katex="+11 - 4 ="),
        bloque("ejemplo_resuelto", "Ejemplo:", pasos=[("-2 - 9 = -(2 + 9) = -11", "Se suman y se conserva el signo.")]),
        bloque("definicion", "El orden de las operaciones es:"),
        bloque("regla", "Primero los signos de colección: ( ), [ ], { }."),
        bloque("regla", "Luego multiplicaciones y divisiones: ×, ÷."),
        bloque("regla", "Al final sumas y restas: +, −."),
        bloque("ejemplo_resuelto", "Calcula:", pasos=[
            ("6 + 4 - 3 + 9 - 2", "Se escriben los términos."), ("(6 + 4 + 9) - (3 + 2)", "Se agrupan por signo."),
            ("19 - 5", "Se suman los grupos."), ("14", "Se restan.")]),
        bloque("ejemplo_resuelto", "Calcula:", pasos=[
            ("30 \\div 5 + 7 - 12 \\div 3 - 2 \\times 3", "Primero divisiones y multiplicaciones."),
            ("6 + 7 - 4 - 6", "Se resuelven."), ("13 - 10", "Se agrupan."), ("3", "Se resta.")]),
    ]}
    p2 = {"pagina": 11, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("ejemplo_resuelto", "Reduce:", pasos=[
            ("24 \\div (2 + 4) + 5 \\times (6 - 3) - 8", "Paréntesis primero."),
            ("24 \\div 6 + 5 \\times 3 - 8", "Se resuelven los paréntesis."), ("4 + 15 - 8", "Productos y cocientes."),
            ("11", "Sumas y restas.")]),
        # Un ejemplo con un paso mal leído (signo perdido): debe recortarse y marcarse.
        bloque("ejemplo_resuelto", "Reduce:", pasos=[
            ("40 - 3 \\times [12 - (9 - 6 \\div 2)]", "Se empieza por dentro."),
            ("40 - 3 \\times [12 - 6]", "División y resta del paréntesis."), ("40 - 3 \\times [6]", "Resta del corchete."),
            ("40 - 3[2]", "Mal leído."), ("34", "Final.")]),
        bloque("ejemplo_resuelto", "Efectúa:", pasos=[
            ("2[3(25 - (12 \\div 4)) + 4] - [(50 - 14) \\div 9 + 3(20 - 11) \\div 9]", "Paréntesis internos."),
            ("2[3(22) + 4] - [4 + 3(9) \\div 9]", "Se opera dentro."), ("2[70] - [7]", "Se reduce."),
            ("133", "Resultado.")]),
        bloque("ejemplo_resuelto", "Ejemplo:", pasos=[("7(2)3(5)", "Ilegible.")]),
    ]}
    p3 = {"pagina": 12, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Calcula:", katex=k, alternativas=True) for k in (
            "-12 + 5 - 9 + 12 - 20", "48 \\div 4 \\div 3 + 45 \\div 9 \\times 2", "72 \\div [4 \\times 4 - 3 + 2(5 - 3) + 1] + 7",
            "60 - \\{[(9 - 2) 4 \\div 7 + 6 + 3(11 - 4)]\\} - 1", "(9 - 2) - (14 - 8) + 6 - 3 + 8 - 5 + (12 - 7) - 4",
            "(17 - 5) 3 + 4(8 \\div 4) - 27 \\div (11 - 2)", "[(8 - 3) \\div 5 + 7] + 9 \\times 4 12 + 1",
            "-6 + 9 - (-10) \\cdot 3 \\div (-5)", "21 \\div [-4 + (-2 \\cdot 3 + 7)]",
        )
    ] + [bloque("ejercicio", "Un problema con figura", katex="5 + 3",
                grafico={"tipo": "recta_numerica", "min": 0, "max": 10, "puntos": [{"valor": 8, "etiqueta": "A"}]})]}
    return [p1, p2, p3]


@pytest.fixture(scope="module")
def catalogo():
    return cargar_catalogo(CATALOGO)


@pytest.fixture(scope="module")
def borrador(catalogo):
    return armar_capitulo(paginas_sinteticas(), DatosCapitulo(numero=7), catalogo, POLITICA)


# ─── aritmética exacta ──────────────────────────────────────────────────────

def test_calculo_exacto_y_jerarquia():
    assert A.calcular("27 \\div 3 + 8 - 16 \\div 4 - 4 \\times 2") == 5
    assert A.calcular("3[2(41 - (20 \\div 4)) + 9] - [(62 - 29) \\div 11 + 2(45 - 27) \\div 3]") == 228
    assert A.calcular("50 - \\{[(6 - 1) \\cdot 8 \\div 4 + 3]\\} - 5") == 32
    assert A.formatear(A.calcular("5.4 \\div 2")) == "27/10"
    assert A.calcular("+9 - 5") == 4


# «2^3» ya es aritmética (T24, potenciación); lo ambiguo es «3^2^2».
@pytest.mark.parametrize("texto", ["9 \\times 6 18", "4(5)5(7)", "2x + 1", "(3 + 4", "3 + ]", "3^2^2", ""])
def test_rechaza_lo_que_no_es_aritmetica_o_es_ambiguo(texto):
    with pytest.raises(A.ExpresionNoAritmetica):
        A.calcular(texto)


def test_division_entre_cero():
    with pytest.raises(A.ExpresionNoAritmetica):
        A.calcular("4 \\div (2 - 2)")


def test_dificultad_por_estructura():
    assert A.dificultad(A.analizar("-4 + 5 - 3")) == "Básico"
    assert A.dificultad(A.analizar("6 \\times 2 - 3")) == "Intermedio"
    assert A.dificultad(A.analizar("-5 + 7 - (-8) \\cdot 2")) == "Intermedio"  # (-8) no es un signo a resolver
    assert A.dificultad(A.analizar("20 - [15 - (7 - 2)]")) == "Avanzado"


def test_katex_uniforme_con_corchetes_que_el_verificador_entiende():
    k = A.a_katex(A.analizar("20-4×[10]-3".replace("×", "\\times ")))
    assert k == "20 - 4 \\times \\left[10\\right] - 3"
    assert validar_latex(k).ok


def test_voz_sin_simbolos():
    voz = A.a_voz(A.analizar("-12 - (4 + 3 \\div 1) \\times 2"))
    assert voz == "menos 12 menos abre paréntesis 4 más 3 entre 1 cierra paréntesis por 2"
    assert validar_locucion(voz).ok and not validar_locucion(voz).avisos
    assert A.numero_en_voz("81/2") == "81 medios" and A.numero_en_voz(-15) == "menos 15"


def test_plantilla_con_a_b_c_y_divisiones_exactas():
    p = A.plantilla(A.analizar("24 \\div 6 + 5 \\times (7 - 2)"))
    assert p is not None and set(p.variables) == {"a", "b", "c"}
    assert p.enunciado == "24 \\div 6 + {a} \\times ({b} - {c})"  # la división no se toca
    assert A.plantilla(A.analizar("5.5 + 2")) is None  # un decimal no se convierte en hueco: queda uno solo
    # Todas las combinaciones dan un entero.
    import itertools
    nodo = A.analizar(p.enunciado)
    for combinacion in itertools.product(*p.variables.values()):
        assert A.valor(nodo, dict(zip(p.variables, combinacion))).denominator == 1


def test_variante_para_ahora_tu():
    original = A.analizar("18 \\div (5 + 4) + 6 \\times (4 - 2) - 10")
    for desplazamiento in (1, 2, 3):
        v = A.variar(original, desplazamiento)
        assert v is not None and A.a_katex(v) != A.a_katex(original)
        assert A.valor(v).denominator == 1
        assert A.a_katex(v).startswith("18 \\div (5 + 4)")  # la división se conserva exacta


# ─── saneamiento: pizarra y voz ─────────────────────────────────────────────

@pytest.mark.parametrize("entrada,salida", [
    ("-4 + 5 =", "-4 + 5"),
    ("$7 − 2 × 3$", "7 - 2 \\times 3"),
    ("(6 - 1) 8 \\div 4", "(6 - 1) \\cdot 8 \\div 4"),
    ("\\left( 3 + 1 \\right) \\cdot 2", "(3 + 1) \\cdot 2"),
    ("x^{2} - 1 = 0", "x^{2} - 1 = 0"),  # no aritmética: se conserva si el linter KaTeX la acepta
])
def test_sanear_katex(entrada, salida):
    assert sanear_katex(entrada) == salida


def test_sanear_katex_rechaza_lo_irrecuperable():
    assert sanear_katex("\\foo{3}") is None
    assert sanear_katex("  ") is None


@pytest.mark.parametrize("entrada,esperado", [
    ("Operamos: x, ÷.", "Operamos: por, entre."),
    ("El resultado es -15", "El resultado es menos 15"),
    ("SIGNOS: ( ); [ ]; { }", "SIGNOS: paréntesis, corchetes y llaves"),
    ("Precedido por un signo \"+\" se suprime.", "Precedido por un signo «más» se suprime."),
    ("Vale \\frac{3}{4} y x^2.", "Vale 3 entre 4 y x al cuadrado."),
])
def test_sanear_voz(entrada, esperado):
    voz = sanear_voz(entrada)
    assert voz == esperado
    assert validar_locucion(voz).ok


def test_voz_conserva_huecos_declarados():
    assert sanear_voz("Suma {a} y {b}.", frozenset({"a", "b"})) == "Suma {a} y {b}."
    assert sanear_voz("Suma {a} y {z}.", frozenset({"a"})) == "Suma {a} y z."


# ─── ensamblado del capítulo ────────────────────────────────────────────────

def test_estructura_minima_del_capitulo(borrador):
    p, r = borrador.paquete, borrador.resumen
    assert p["metadata_catalogo"]["es_catalogo_maestro"] is True
    assert p["metadata_catalogo"]["institucion_id"] is None
    assert p["metadata_catalogo"]["codigo_paquete"] == "SEC-1-ALG-CAP07-V2_2"
    assert p["unidad"]["tema"] == "Cálculo con enteros"
    assert 3 <= len(re.findall(r"[.!?](?:\s|$)", p["unidad"]["introduccion"])) <= 5
    # Métodos con regla y ejemplo.
    assert r["metodos"] >= 1
    for m in p["metodos"]:
        assert m["formula_katex"] and m["ejemplo_katex"] and m["explicacion_avatar"]
    # 3 a 5 procedimientos, todos con «Ahora tú».
    assert 3 <= r["procedimientos"] <= 5 and r["procedimientos_con_ahora_tu"] == r["procedimientos"]
    # Banco de 9 a 12 en los tres niveles, 3 pistas cada uno, ≥ 3 plantillas con {a}, {b}, {c}.
    assert 9 <= r["ejercicios"] <= 12
    assert all(r["ejercicios_por_nivel"][n] >= 1 for n in ("Básico", "Intermedio", "Avanzado"))
    assert r["ejercicios_con_3_pistas"] == r["ejercicios"]
    plantillas = [e for e in p["ejercicios"] if e["es_plantilla"]]
    assert len(plantillas) >= 3
    assert any({"a", "b", "c"} <= set(e["variables"]) for e in plantillas)
    for e in plantillas:
        assert "respuesta_correcta" not in e and e["formula_respuesta"]
        # Notación plana: la evalúan igual SymPy y el validador de la app (sin LaTeX).
        assert "\\" not in e["formula_respuesta"] and "[" not in e["formula_respuesta"]


def test_pizarra_y_voz_separadas(borrador):
    p = borrador.paquete
    voces = [p["unidad"]["introduccion"]]
    for m in p["metodos"]:
        voces += [m["explicacion_avatar"], m["locucion_avatar"]]
    for pr in p["procedimientos"]:
        voces += [pr["introduccion_avatar"], pr["ahora_tu"]["pista"], *(x["locucion_avatar"] for x in pr["pasos"])]
    for e in p["ejercicios"]:
        huecos = frozenset(e.get("variables") or {})
        for v in [e["locucion_avatar"], *e["pistas"]]:
            assert validar_locucion(v, huecos).ok, v
    for v in voces:
        assert "\\" not in v and "{" not in v and "$" not in v and "^" not in v, v
        informe = validar_locucion(v)
        assert informe.ok and not informe.avisos, v
    for e in p["ejercicios"]:
        if not e["es_plantilla"]:
            assert validar_latex(e["formula_katex"]).ok


def test_respuestas_calculadas_y_alternativas_marcadas(borrador):
    por_enunciado = {e["enunciado_katex"]: e for e in borrador.paquete["ejercicios"] if not e["es_plantilla"]}
    for enunciado, e in por_enunciado.items():
        assert A.formatear(A.calcular(enunciado)) == e["respuesta_correcta"]
    con_alternativas = [e for e in por_enunciado.values()
                        if any("alternativas" in m for m in (e.get("revision_humana") or {}).get("motivos", []))]
    assert con_alternativas, "los ejercicios con alternativas deben quedar marcados"


def test_paso_mal_leido_se_recorta_y_se_marca(borrador):
    recortados = [p for p in borrador.paquete["procedimientos"]
                  if any("no cuadraba" in m for m in (p.get("revision_humana") or {}).get("motivos", []))]
    assert recortados
    ultimo = recortados[0]["pasos"][-1]["formula_katex"]
    assert ultimo == "x = 22"  # 40 - 3·6 = 22, calculado; no el «34» mal leído


def test_lo_ilegible_y_lo_ambiguo_se_descarta_con_motivo(borrador):
    motivos = " | ".join(d["motivo"] for d in borrador.descartes)
    assert "no se pudo leer como una cadena" in motivos  # «7(2)3(5)»
    assert "número tras otro sin operador" in motivos      # «9 × 4 12»


def test_grafico_genera_svg_y_marca(catalogo):
    paginas = paginas_sinteticas()
    paginas[2]["bloques"] = paginas[2]["bloques"][-1:]  # sólo el ejercicio con figura
    b = armar_capitulo(paginas, DatosCapitulo(numero=7), catalogo, POLITICA)
    # Anti-plagio (2026-12-21): el banco lleva una variante con otros números,
    # así que la figura del libro (con sus números) no se copia: se avisa.
    assert b.paquete["ejercicios"]
    assert all(e["grafico_svg"] is None for e in b.paquete["ejercicios"])
    assert any("tenía un gráfico" in m for e in b.paquete["ejercicios"] for m in e["revision_humana"]["motivos"])
    # El SVG sí se genera a partir de la descripción del libro (para revisarlo).
    from extraccion.capitulo import _Ensamblador, _bloques
    c = _Ensamblador(DatosCapitulo(numero=7), catalogo).candidatos(_bloques(paginas))
    con_svg = [x for x in c if x.grafico]
    assert con_svg and con_svg[0].grafico.startswith("<svg")
    assert any("Gráfico SVG" in m for m in con_svg[0].motivos)


def test_marcadores_bloquean_hasta_revisar(borrador, catalogo):
    assert borrador.revision, "un borrador automático siempre trae algo que revisar"
    informe = borrador.informe
    errores = [h for h in informe["hallazgos"] if h["severidad"] == "error"]
    assert errores and {h["codigo"] for h in errores} == {"revision_humana_pendiente"}
    assert not informe["importable"]

    paquete = json.loads(json.dumps(borrador.paquete))
    assert marcar_revisado(paquete) == len(borrador.revision)
    revisado = validar_paquete(paquete, catalogo, POLITICA).a_dict()
    assert revisado["ok"] and revisado["importable"], revisado["hallazgos"]
    assert revisado["resumen"]["errores"] == 0


def test_marcar_revisado_solo_lo_indicado(borrador):
    paquete = json.loads(json.dumps(borrador.paquete))
    ruta = borrador.revision[0]["ruta"]
    assert marcar_revisado(paquete, [ruta]) == 1
    assert marcar_revisado(paquete, [ruta]) == 0


def test_paquete_sin_marcadores_sigue_igual(catalogo):
    """Un paquete escrito a mano (sin `revision_humana`) no cambia de veredicto."""
    b = armar_capitulo(paginas_sinteticas(), DatosCapitulo(numero=7), catalogo, POLITICA)
    paquete = json.loads(json.dumps(b.paquete))
    for clave in ("metodos", "procedimientos", "ejercicios"):
        for item in paquete[clave]:
            item.pop("revision_humana", None)
    paquete["unidad"].pop("revision_humana", None)
    informe = validar_paquete(paquete, catalogo, POLITICA).a_dict()
    assert informe["ok"], informe["hallazgos"]


def test_revision_humana_mal_formada_es_error_de_contrato(catalogo):
    b = armar_capitulo(paginas_sinteticas(), DatosCapitulo(numero=7), catalogo, POLITICA)
    paquete = json.loads(json.dumps(b.paquete))
    paquete["ejercicios"][0]["revision_humana"] = {"pendiente": "sí", "motivos": [1]}
    informe = validar_paquete(paquete, catalogo, POLITICA).a_dict()
    assert any(h["codigo"] == "tipo_invalido" and "revision_humana" in h["ruta"] for h in informe["hallazgos"])


def test_datos_del_capitulo_no_validos(catalogo):
    with pytest.raises(DatosNoValidos):
        armar_capitulo([], DatosCapitulo(numero=0), catalogo, POLITICA)
    with pytest.raises(DatosNoValidos):
        armar_capitulo([], DatosCapitulo(numero=1, rama="Química"), catalogo, POLITICA)


# ─── rutas /libro/* ─────────────────────────────────────────────────────────

def entorno(**extra):
    base = {"INGESTA_PILOTO_HABILITADO": "1", "INGESTA_VALIDADOR_TOKEN": TOKEN,
            "INGESTA_CATALOGO_CNEB": str(CATALOGO), "INGESTA_ORIGENES_PERMITIDOS": "https://app.example, http://localhost:3000",
            "GEMINI_API_KEY": "g" * 39, "GEMINI_MODEL": "gemini-prueba"}
    base.update(extra)
    return base


def environ(ruta, cuerpo=b"", query="", ticket=None, origen="https://app.example", metodo="POST"):
    e = {"REQUEST_METHOD": metodo, "PATH_INFO": ruta, "QUERY_STRING": query,
         "CONTENT_LENGTH": str(len(cuerpo)), "wsgi.input": io.BytesIO(cuerpo)}
    if ticket is not False:
        e["HTTP_AUTHORIZATION"] = f"Ticket {ticket or libro.emitir_ticket(TOKEN)}"
    if origen:
        e["HTTP_ORIGIN"] = origen
    return e


def llamar_app(env, e):
    capturado = {}

    def start_response(estado, cabeceras):
        capturado["estado"], capturado["cabeceras"] = estado, dict(cabeceras)

    cuerpo = b"".join(servicio.crear_app(env)(e, start_response))
    return int(capturado["estado"].split()[0]), capturado["cabeceras"], cuerpo


@pytest.fixture()
def pdf_bytes():
    paginas = [Image.new("RGB", (595, 842), "white") for _ in range(6)]
    salida = io.BytesIO()
    paginas[0].save(salida, format="PDF", save_all=True, append_images=paginas[1:])
    return salida.getvalue()


def test_ticket_firmado_caduca_y_no_se_falsifica():
    t = libro.emitir_ticket(TOKEN, ahora=1_000_000_000)
    assert libro.ticket_valido(f"Ticket {t}", TOKEN, ahora=1_000_000_100)
    assert not libro.ticket_valido(f"Ticket {t}", TOKEN, ahora=1_000_000_000 + libro.VIDA_TICKET + 1)  # caducado
    assert not libro.ticket_valido(f"Ticket {t}", "u" * 40, ahora=1_000_000_100)  # otra clave
    partes = t.split(".")
    partes[1] = str(int(partes[1]) + 3600)  # alargar la vida invalida la firma
    assert not libro.ticket_valido("Ticket " + ".".join(partes), TOKEN, ahora=1_000_000_100)
    assert not libro.ticket_valido(f"Bearer {TOKEN}", TOKEN)  # el token no sirve como ticket
    lejano = libro.emitir_ticket(TOKEN, ahora=time.time(), vida=10 * 3600)
    assert not libro.ticket_valido(f"Ticket {lejano}", TOKEN)  # vida demasiado larga


def test_preflight_cors_solo_para_origenes_permitidos():
    estado, cab, _ = llamar_app(entorno(), environ("/libro/recortar", metodo="OPTIONS", ticket=False))
    assert estado == 204 and cab["Access-Control-Allow-Origin"] == "https://app.example"
    assert "Authorization" in cab["Access-Control-Allow-Headers"]
    estado, cab, _ = llamar_app(entorno(), environ("/libro/recortar", metodo="OPTIONS", ticket=False, origen="https://malo.example"))
    assert estado == 403 and "Access-Control-Allow-Origin" not in cab


def test_recortar_devuelve_solo_esas_paginas(pdf_bytes):
    estado, cab, cuerpo = llamar_app(entorno(), environ("/libro/recortar", pdf_bytes, "desde=2&hasta=4"))
    assert estado == 200 and cab["Content-Type"] == "application/pdf" and cab["X-Paginas-Libro"] == "6"
    assert cab["Access-Control-Allow-Origin"] == "https://app.example"
    import pypdfium2 as pdfium
    assert len(pdfium.PdfDocument(cuerpo)) == 3


@pytest.mark.parametrize("query", ["desde=4&hasta=2", "desde=1&hasta=13", "desde=0&hasta=1", "desde=1", "desde=5&hasta=9"])
def test_recortar_rangos_no_validos(pdf_bytes, query):
    estado, _, _ = llamar_app(entorno(), environ("/libro/recortar", pdf_bytes, query))
    assert estado == 400


def test_rutas_cerradas_sin_ticket_o_apagadas(pdf_bytes):
    assert llamar_app(entorno(), environ("/libro/recortar", pdf_bytes, "desde=1&hasta=2", ticket=False))[0] == 401
    assert llamar_app(entorno(), environ("/libro/recortar", pdf_bytes, "desde=1&hasta=2", ticket="v1.1.2.3"))[0] == 401
    apagado = entorno()
    del apagado["INGESTA_PILOTO_HABILITADO"]
    assert llamar_app(apagado, environ("/libro/recortar", pdf_bytes, "desde=1&hasta=2"))[0] == 503
    assert llamar_app(entorno(), environ("/libro/armar", metodo="GET"))[0] == 405


class ModeloFijo:
    def __init__(self, contenido):
        self.contenido, self.paginas = contenido, []

    def preparar(self, n):
        self.paginas.append(n)

    def leer_pagina(self, png, instrucciones):
        assert png.startswith(b"\x89PNG") and "Número de página: 11" in instrucciones
        return Respuesta(texto=json.dumps(self.contenido), uso=Uso(1200, 800, 0), modelo="gemini-falso", fin="STOP")


def test_pagina_lee_con_el_modelo_y_limpia(pdf_bytes):
    recorte, _ = libro.recortar_pdf(pdf_bytes, 2, 3)
    contenido = paginas_sinteticas()[1] | {"pagina": 11}
    modelo = ModeloFijo(contenido)
    e = environ("/libro/pagina", recorte, "pagina=2&numero=11")
    estado, cab, cuerpo = libro.pagina(e, entorno(), ContadorDiario(), fabrica=lambda _: modelo)
    datos = json.loads(cuerpo)
    assert estado.startswith("200") and datos["pagina"] == 11 and datos["uso"]["total"] == 2000
    assert len(datos["contenido"]["bloques"]) == len(contenido["bloques"])
    assert modelo.paginas == [11]


def test_pagina_clave_rechazada_devuelve_el_motivo_de_google(pdf_bytes):
    """Si Google rechaza GEMINI_API_KEY, la pantalla recibe el motivo (no el texto de Google)."""
    from extraccion.modelo import ConfigModelo, ModeloGemini

    clave = "AIza" + "x" * 35
    rechazo = json.dumps({"error": {"code": 400, "message": f"API key {clave} not valid. Please pass a valid API key.",
                                    "status": "INVALID_ARGUMENT",
                                    "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "API_KEY_INVALID"}]}})
    modelo = ModeloGemini(ConfigModelo(clave=clave, modelo="gemini-x", origen_modelo="GEMINI_MODEL"),
                          pedir=lambda *a: (403, rechazo.encode()), reintentos=1)
    recorte, _ = libro.recortar_pdf(pdf_bytes, 1, 1)
    estado, _, cuerpo = libro.pagina(environ("/libro/pagina", recorte, "pagina=1&numero=11"), entorno(), ContadorDiario(),
                                     fabrica=lambda _: modelo)
    assert estado.startswith("502")
    assert json.loads(cuerpo) == {"error": "modelo", "codigo": "no_autorizado", "reintentable": False, "motivo": "API_KEY_INVALID"}
    assert clave.encode() not in cuerpo and b"not valid" not in cuerpo


@pytest.mark.parametrize("respuesta,motivo", [
    ({"error": {"status": "PERMISSION_DENIED", "details": [{"reason": "SERVICE_DISABLED"}]}}, "SERVICE_DISABLED"),
    ({"error": {"status": "PERMISSION_DENIED", "message": "Your API key was reported as leaked."}}, "CLAVE_FILTRADA"),
    ({"error": {"status": "PERMISSION_DENIED"}}, "PERMISSION_DENIED"),
    ({"error": {"status": "texto libre <script>", "details": [{"reason": "a" * 80}]}}, None),
    ("no es json", None),
])
def test_motivo_rechazo_solo_codigos_seguros(respuesta, motivo):
    from extraccion.modelo import motivo_rechazo

    crudo = respuesta.encode() if isinstance(respuesta, str) else json.dumps(respuesta).encode()
    assert motivo_rechazo(crudo) == motivo


def test_pagina_respeta_el_tope_diario(pdf_bytes):
    recorte, _ = libro.recortar_pdf(pdf_bytes, 1, 1)
    contador = ContadorDiario()
    env = entorno(INGESTA_PILOTO_MAX_PAGINAS_DIA="1")
    modelo = ModeloFijo(paginas_sinteticas()[1] | {"pagina": 11})
    ok = libro.pagina(environ("/libro/pagina", recorte, "pagina=1&numero=11"), env, contador, fabrica=lambda _: modelo)
    otra = libro.pagina(environ("/libro/pagina", recorte, "pagina=1&numero=11"), env, contador, fabrica=lambda _: modelo)
    assert ok[0].startswith("200") and otra[0].startswith("429")


def test_pagina_grabada_para_pruebas(tmp_path, pdf_bytes):
    (tmp_path / "paginas").mkdir()
    (tmp_path / "paginas" / "p0011.json").write_text(
        json.dumps({"modelo": "gemini-x", "uso": {"entrada": 5, "salida": 6}, "contenido": paginas_sinteticas()[1] | {"pagina": 11}}),
        encoding="utf-8")
    recorte, _ = libro.recortar_pdf(pdf_bytes, 1, 1)
    estado, _, cuerpo = llamar_app(entorno(INGESTA_EXTRACCION_GRABADA=str(tmp_path)),
                                   environ("/libro/pagina", recorte, "pagina=1&numero=11"))
    datos = json.loads(cuerpo)
    assert estado == 200 and datos["modelo"] == "gemini-x" and datos["contenido"]["bloques"]


def test_armar_valida_y_no_confia_en_el_navegador():
    cuerpo = json.dumps({"capitulo": {"numero": 7, "rama": "Álgebra", "grado": "1.º Grado", "ignorado": "x"},
                         "paginas": paginas_sinteticas()}).encode("utf-8")
    estado, cab, crudo = llamar_app(entorno(), environ("/libro/armar", cuerpo))
    datos = json.loads(crudo)
    assert estado == 200 and cab["Access-Control-Allow-Origin"] == "https://app.example"
    assert datos["version"] == "capitulo-v1" and datos["resumen"]["procedimientos"] >= 3
    assert datos["informe"]["resumen"]["errores"] == len(datos["revision"])
    # Una página con forma inválida se rechaza.
    malo = json.dumps({"capitulo": {"numero": 7}, "paginas": [{"pagina": 1, "bloques": "x"}]}).encode()
    assert llamar_app(entorno(), environ("/libro/armar", malo))[0] == 400
    sin_catalogo = entorno()
    del sin_catalogo["INGESTA_CATALOGO_CNEB"]
    assert llamar_app(sin_catalogo, environ("/libro/armar", cuerpo))[0] == 503


def test_cli_armar(tmp_path, monkeypatch, capsys):
    from extraccion.__main__ import main

    (tmp_path / "paginas").mkdir()
    for p in paginas_sinteticas():
        (tmp_path / "paginas" / f"p{p['pagina']:04d}.json").write_text(json.dumps({"contenido": p}), encoding="utf-8")
    monkeypatch.setattr("extraccion.capitulo.Politica", lambda: POLITICA)
    codigo = main(["armar", "--salida", str(tmp_path), "--capitulo", "7", "--catalogo", str(CATALOGO)], {})
    assert codigo == 0
    salida = json.loads(capsys.readouterr().out)
    assert salida["procedimientos"] >= 3 and Path(salida["borrador"]).is_file()
    assert main(["armar", "--salida", str(tmp_path / "vacia"), "--capitulo", "7", "--catalogo", str(CATALOGO)], {}) == 2
