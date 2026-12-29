"""T34 · El paquete que arma «Subir libro» cabe en la app; la lectura de una
página densa no pierde bloques.

Kim (29-12-2026, cap. 7 «Multiplicación algebraica»): la vista previa rechazó el
paquete entero por `$.procedimientos[3].pasos[0].locucion_avatar · excede_limite_app`.
El contrato admite locuciones de 2000 caracteres; la app guarda cada paso con
400 como máximo. La locución de un paso juntaba la explicación del libro (larga
en la lectura de Gemini) y la lectura de la pizarra paréntesis a paréntesis.

Además, la lectura de las págs. 21–22 avisó «más de 40 bloques: se ignoran los
sobrantes» y «tipo de bloque no válido, se descarta».

Los ejemplos de estas pruebas son propios (no son del libro).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from contrato import limites_app as LA
from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica, validar_paquete
from extraccion.capitulo import DatosCapitulo, ajustar_a_la_app, ajustar_voz, armar_capitulo, marcar_revisado
from extraccion.pagina import MAX_BLOQUES, validar_pagina

RAIZ = Path(__file__).resolve().parent.parent
APP = RAIZ.parent
CATALOGO = RAIZ / "demo-catalogo-sintetico.json"
POLITICA = Politica()

LARGA = ("Para hacerlo bien, primero miramos con mucha atención cada uno de los factores que intervienen, "
         "separamos los coeficientes numéricos de las partes literales y recordamos que el orden de los factores "
         "no altera el producto, así que podemos reagruparlos antes de operar con ellos sin cambiar el resultado.")


def bloque(tipo, texto=None, katex=None, pasos=None, respuesta=None, nivel=None):
    return {"tipo": tipo, "texto": texto, "katex": katex, "respuesta": respuesta, "nivel": nivel,
            "parafraseado": False, "alternativas_omitidas": False, "pasos": pasos or [], "grafico": None}


def paginas_multiplicacion() -> list[dict]:
    """Un capítulo de multiplicación con explicaciones de paso muy largas."""
    def ej(katex, *pasos):
        return bloque("ejemplo_resuelto", "Multiplica.", katex,
                      [{"katex": k, "explicacion": f"{e}. {LARGA}"} for k, e in pasos])
    return [{"pagina": 30, "tipo_pagina": "contenido", "descartado": [], "bloques": [
        bloque("titulo", "Multiplicación algebraica"),
        bloque("regla", "Ley de signos en la multiplicación: signos iguales dan positivo y signos distintos, negativo.",
               "(+)(+) = (+);\\ (-)(-) = (+);\\ (+)(-) = (-)"),
        bloque("ejemplo_resuelto", "Multiplica.", "(-8)(-3)", [{"katex": "(-8)(-3) = 24", "explicacion": "Signos iguales."}]),
        bloque("ejemplo_resuelto", "Multiplica.", "(+6)(-2)", [{"katex": "(+6)(-2) = -12", "explicacion": "Signos distintos."}]),
        bloque("regla", "Producto de potencias de igual base: se suman los exponentes.", "a^{m} \\cdot a^{n} = a^{m+n}"),
        ej("(4x^{2}y^{5})(-3x^{7}y^{3})",
           ("= (4)(-3)(x^{2})(x^{7})(y^{5})(y^{3})", "Se aplica la propiedad conmutativa"),
           ("= -12x^{2+7}y^{5+3}", "Se multiplican coeficientes y se suman exponentes"),
           ("= -12x^{9}y^{8}", "Se simplifican los exponentes")),
        ej("-2x^{3}(4x^{2} - 7x^{6})",
           ("= (-2x^{3})(4x^{2}) + (-2x^{3})(-7x^{6})", "Se aplica la propiedad distributiva"),
           ("= -8x^{5} + 14x^{9}", "Se multiplican los monomios")),
        ej("(2x^{3} - 5x^{4})(-3x^{2} + 6x^{5})",
           ("= (2x^{3})(-3x^{2} + 6x^{5}) + (-5x^{4})(-3x^{2} + 6x^{5})", "Se aplica la propiedad distributiva"),
           ("= -6x^{5} + 12x^{8} + 15x^{6} - 30x^{9}", "Se multiplica cada término")),
    ]}, {"pagina": 31, "tipo_pagina": "evaluacion", "descartado": [], "bloques": [
        bloque("ejercicio", "Multiplica.", "(6x^{4})(-2x^{3})"),
        bloque("ejercicio", "Multiplica.", "-3x^{2}(4x^{3} - 5x)"),
        bloque("ejercicio", "Multiplica.", "(x^{2} + 3x)(2x - 1)"),
    ]}]


# ── 1. El validador conoce los límites de la app ────────────────────────────

def _paquete_valido() -> dict:
    b = armar_capitulo(paginas_multiplicacion(), DatosCapitulo(numero=7), cargar_catalogo(CATALOGO), POLITICA)
    return b.paquete


def _limites(paquete) -> list[dict]:
    informe = validar_paquete(paquete, cargar_catalogo(CATALOGO), POLITICA).a_dict()
    return [h for h in informe["hallazgos"] if h["codigo"] == "excede_limite_app"]


def test_validador_marca_una_locucion_de_paso_que_no_cabe_en_la_app():
    paquete = _paquete_valido()
    paso = paquete["procedimientos"][0]["pasos"][0]
    paso["locucion_avatar"] = "a" * LA.PASO_EXPLICA
    assert _limites(paquete) == []
    paso["locucion_avatar"] = "a" * (LA.PASO_EXPLICA + 1)
    hallados = _limites(paquete)
    assert [h["ruta"] for h in hallados] == ["$.procedimientos[0].pasos[0].locucion_avatar"]
    assert hallados[0]["severidad"] == "error"


@pytest.mark.parametrize("ruta, valor", [
    (("ejercicios", 0, "enunciado_katex"), "x + " * 80 + "1"),
    (("procedimientos", 0, "enunciado_katex"), "x + " * 60 + "1"),
    (("procedimientos", 0, "ahora_tu", "pista"), "pista " * 50),
    (("metodos", 0, "locucion_avatar"), "voz " * 120),
])
def test_validador_marca_otros_campos_que_no_caben(ruta, valor):
    paquete = _paquete_valido()
    objeto = paquete
    for clave in ruta[:-1]:
        objeto = objeto[clave]
    objeto[ruta[-1]] = valor
    esperada = "$." + ".".join(f"{c}" if isinstance(c, str) else f"[{c}]" for c in ruta).replace(".[", "[")
    assert esperada in [h["ruta"] for h in _limites(paquete)]


def test_las_cifras_coinciden_con_los_esquemas_de_la_app():
    """Si alguien cambia un `.max()` en la app, este test lo avisa."""
    proc = (APP / "lib" / "docente" / "procedimientos.ts").read_text(encoding="utf-8")
    curr = (APP / "lib" / "docente" / "curriculo.ts").read_text(encoding="utf-8")

    def tope(texto, patron):
        m = re.search(patron, texto)
        assert m, patron
        return int(m.group(1))

    assert tope(proc, r"explica: z\.string\(\)\.trim\(\)\.min\(1, \"Cada paso[^)]*\)\.max\((\d+)\)") == LA.PASO_EXPLICA
    assert tope(proc, r"escribe: z\.string\(\)\.trim\(\)\.min\(1, \"Cada paso[^)]*\)\.max\((\d+)\)") == LA.PASO_ESCRIBE
    assert tope(proc, r"MAX_PASOS = (\d+)") == LA.MAX_PASOS
    assert tope(proc, r"ejemplo: z\.string\(\)\.trim\(\)\.min\(1, \"Falta el ejemplo[^)]*\)\.max\((\d+)\)") == LA.EJEMPLO_PROCEDIMIENTO
    assert tope(proc, r"descripcion: z\.string\(\)\.trim\(\)\.max\((\d+)\)") == LA.DESCRIPCION_PROCEDIMIENTO
    assert tope(proc, r"enunciado: z\.string\(\)\.trim\(\)\.min\(1, \"La pregunta[^)]*\)\.max\((\d+)\)") == LA.PREGUNTA_ENUNCIADO
    assert tope(proc, r"pistas: z\.array\(z\.string\(\)\.trim\(\)\.min\(1\)\.max\((\d+)\)\)\.max\(4\)") == LA.PISTA
    assert tope(curr, r"enunciado: z\.string\(\)\.trim\(\)\.min\(1, \"Falta el enunciado\"\)\.max\((\d+)\)") == LA.ENUNCIADO_EJERCICIO
    assert tope(curr, r"respuestaCorrecta: textoCorto\((\d+)\)") == LA.RESPUESTA_EJERCICIO
    assert tope(curr, r"pistas: z\.array\(z\.string\(\)\.trim\(\)\.min\(1\)\.max\(\d+\)\)\.max\((\d+)\)") == LA.MAX_PISTAS_EJERCICIO
    assert tope(curr, r"parametros: z\.array\(parametroSchema\)\.max\((\d+)\)") == LA.MAX_PARAMETROS


# ── 2. El capítulo armado cabe en la app ────────────────────────────────────

def test_capitulo_con_explicaciones_largas_cabe_en_la_app_y_se_importa():
    b = armar_capitulo(paginas_multiplicacion(), DatosCapitulo(numero=7), cargar_catalogo(CATALOGO), POLITICA)
    assert b.resumen["procedimientos"] >= 3
    for p in b.paquete["procedimientos"]:
        for paso in p["pasos"]:
            assert len(paso["locucion_avatar"]) <= LA.PASO_EXPLICA, paso
            assert not re.search(r"\w$", paso["locucion_avatar"]), "la locución termina en una oración completa"
    assert not [h for h in b.informe["hallazgos"] if h["codigo"] == "excede_limite_app"]
    marcar_revisado(b.paquete)
    informe = validar_paquete(b.paquete, cargar_catalogo(CATALOGO), POLITICA).a_dict()
    assert informe["ok"] and informe["importable"], [h for h in informe["hallazgos"] if h["severidad"] == "error"]


def test_paso_largo_conserva_la_explicacion_y_no_lee_la_pizarra():
    b = armar_capitulo(paginas_multiplicacion(), DatosCapitulo(numero=7), cargar_catalogo(CATALOGO), POLITICA)
    largos = [paso["locucion_avatar"] for p in b.paquete["procedimientos"] for paso in p["pasos"]
              if "lo que ves en la pizarra" in paso["locucion_avatar"]]
    assert largos, "con explicaciones tan largas algún paso debe decirse sin leer la pizarra"
    assert all("abre paréntesis" not in x for x in largos)
    assert all(x.startswith("Se ") for x in largos), largos


def test_ajustar_voz_corta_por_oraciones_y_nunca_a_media_palabra():
    assert ajustar_voz("Uno dos tres. Cuatro cinco seis.", 20) == "Uno dos tres."
    assert ajustar_voz("Corto.", 20) == "Corto."
    corto = ajustar_voz("palabra " * 20, 30)
    assert len(corto) <= 30 and corto.endswith("palabra.")


def test_ajustar_a_la_app_acota_pistas_y_textos_leidos():
    paquete = _paquete_valido()
    paquete["ejercicios"][0]["pistas"] = ["Pista. " * 60] * 7
    paquete["procedimientos"][0]["introduccion_avatar"] = "Una oración más. " * 100
    assert ajustar_a_la_app(paquete) >= 1
    assert len(paquete["ejercicios"][0]["pistas"]) == LA.MAX_PISTAS_EJERCICIO
    assert all(len(x) <= LA.PISTA for x in paquete["ejercicios"][0]["pistas"])
    assert len(paquete["procedimientos"][0]["introduccion_avatar"]) <= LA.DESCRIPCION_PROCEDIMIENTO
    assert _limites(paquete) == []


# ── 3. Lectura de una página densa ──────────────────────────────────────────

def _pagina(bloques) -> str:
    return json.dumps({"pagina": 21, "tipo_pagina": "contenido", "descartado": [], "bloques": bloques}, ensure_ascii=False)


def test_pagina_densa_conserva_mas_de_40_bloques():
    bloques = [{"tipo": "ejercicio", "texto": "Multiplica.", "katex": f"({k}x)(2x)"} for k in range(1, 61)]
    contenido, avisos = validar_pagina(_pagina(bloques), 21)
    assert len(contenido["bloques"]) == 60 and avisos == []
    assert MAX_BLOQUES >= 100


def test_tipos_con_otro_nombre_se_reconocen():
    nombres = {"ejercicio_resuelto": "ejemplo_resuelto", "Ejemplo": "ejemplo_resuelto", "propiedad": "regla",
               "Fórmula": "regla", "subtítulo": "titulo", "nota": "introduccion", "problema": "problema_verbal"}
    bloques = [{"tipo": t, "texto": "Texto.", "katex": "x + 1 = 2"} for t in nombres]
    contenido, avisos = validar_pagina(_pagina(bloques), 21)
    assert [b["tipo"] for b in contenido["bloques"]] == list(nombres.values()) and avisos == []


def test_un_tipo_desconocido_sigue_descartandose():
    contenido, avisos = validar_pagina(_pagina([{"tipo": "imagen_decorativa", "texto": "x"}]), 21)
    assert contenido["bloques"] == [] and "tipo de bloque no válido" in avisos[0]


def test_pasos_como_texto_y_respuesta_numerica_no_descartan_el_bloque():
    bloques = [
        {"tipo": "ejemplo_resuelto", "texto": "Multiplica.", "katex": "(2x)(3x)",
         "pasos": ["(2x)(3x) = (2)(3)(x)(x)", {"formula": "(2)(3)(x)(x) = 6x^{2}", "texto": "Se multiplica."}]},
        {"tipo": "ejercicio", "texto": "Calcula.", "katex": "(-2)(-6)", "respuesta": 12},
    ]
    contenido, avisos = validar_pagina(_pagina(bloques), 21)
    assert avisos == []
    ej, ex = contenido["bloques"]
    assert [p["katex"] for p in ej["pasos"]] == ["(2x)(3x) = (2)(3)(x)(x)", "(2)(3)(x)(x) = 6x^{2}"]
    assert ej["pasos"][1]["explicacion"] == "Se multiplica."
    assert ex["respuesta"] == "12"


def test_ejemplo_con_demasiados_pasos_se_conserva_sin_pasos():
    pasos = [{"katex": f"x = {k}", "explicacion": "Paso."} for k in range(15)]
    contenido, avisos = validar_pagina(_pagina([{"tipo": "ejemplo_resuelto", "texto": "Resuelve.", "katex": "x = 1",
                                                 "pasos": pasos}]), 21)
    assert len(contenido["bloques"]) == 1 and contenido["bloques"][0]["pasos"] == []
    assert "se conserva el ejemplo sin sus pasos" in avisos[0]
