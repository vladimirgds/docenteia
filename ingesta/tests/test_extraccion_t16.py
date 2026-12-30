"""T16 — piloto de extracción multimodal (`ingesta/extraccion`).

Sin red y sin material del cliente: el PDF es SINTÉTICO (generado aquí con
Pillow) y el modelo es `ModeloFalso` o `ModeloGemini` con la petición HTTP
inyectada. Se comprueban los controles de cuota que pidió el cliente: tope de
páginas, una página a la vez, sin reprocesar y registro de fichas.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from extraccion.__main__ import main as cli
from extraccion.modelo import ConfigModelo, ErrorModelo, ModeloFalso, ModeloGemini, Uso, configuracion_desde_entorno
from extraccion.pagina import PaginaNoValida, instrucciones_para, validar_pagina
from extraccion.pdf import PdfNoValido, contar_paginas, renderizar_pagina
from extraccion.piloto import ErrorPiloto, informe_consumo, procesar, rango_paginas

CLAVE = "clave-de-prueba-" + "x" * 24


@pytest.fixture()
def pdf(tmp_path) -> Path:
    paginas = []
    for i in range(6):
        im = Image.new("RGB", (595, 842), "white")
        ImageDraw.Draw(im).text((60, 80), f"Pagina sintetica {i + 1}: resuelve 2x + {i} = 10", fill="black")
        paginas.append(im)
    ruta = tmp_path / "sintetico.pdf"
    paginas[0].save(ruta, save_all=True, append_images=paginas[1:])
    return ruta


def pagina_json(n, **extra):
    base = {
        "pagina": n, "tipo_pagina": "contenido", "descartado": ["anecdota"],
        "bloques": [
            {"tipo": "ejercicio", "texto": "Resuelve la ecuación.", "katex": "2x + 3 = 7", "respuesta": "2", "nivel": "Básico"},
            {"tipo": "ejemplo_resuelto", "texto": "Despejamos x.", "katex": "x + 1 = 4",
             "pasos": [{"katex": "x = 4 - 1", "explicacion": "Restamos uno."}, {"katex": "x = 3", "explicacion": "Operamos."}]},
        ],
    }
    base.update(extra)
    return json.dumps(base, ensure_ascii=False)


# ─── PDF ────────────────────────────────────────────────────────────────────


def test_pdf_contar_y_renderizar(pdf):
    assert contar_paginas(pdf) == 6
    png = renderizar_pagina(pdf, 2)
    assert png.startswith(b"\x89PNG")
    im = Image.open(__import__("io").BytesIO(png))
    assert max(im.size) <= 1600 and max(im.size) >= 1590


def test_pdf_no_valido(tmp_path, pdf):
    falso = tmp_path / "no.pdf"
    falso.write_bytes(b"esto no es un pdf")
    with pytest.raises(PdfNoValido):
        contar_paginas(falso)
    with pytest.raises(PdfNoValido):
        contar_paginas(tmp_path / "no-existe.pdf")
    with pytest.raises(PdfNoValido):
        renderizar_pagina(pdf, 7)


def test_rango_paginas():
    assert rango_paginas("1-3, 5,3", 6) == [1, 2, 3, 5]
    for malo in ("", "0-2", "4-9", "a-b", "3-1", "x"):
        with pytest.raises(ErrorPiloto):
            rango_paginas(malo, 6)


# ─── Validación de la página ────────────────────────────────────────────────


def test_alternativas_omitidas_solo_si_es_true():
    crudo = json.dumps({"pagina": 1, "tipo_pagina": "contenido", "bloques": [
        {"tipo": "ejercicio", "katex": "-10 + 8", "alternativas_omitidas": True},
        {"tipo": "ejercicio", "katex": "64 \div 2", "alternativas_omitidas": "sí"},
    ]})
    contenido, _ = validar_pagina(crudo, 1)
    assert [b["alternativas_omitidas"] for b in contenido["bloques"]] == [True, False]
    assert all(b["respuesta"] is None for b in contenido["bloques"])


def test_pagina_valida_se_limpia():
    contenido, avisos = validar_pagina(pagina_json(3), 3)
    assert avisos == [] and contenido["descartado"] == ["anecdota"]
    assert [b["tipo"] for b in contenido["bloques"]] == ["ejercicio", "ejemplo_resuelto"]
    assert contenido["bloques"][1]["pasos"][1] == {"katex": "x = 3", "explicacion": "Operamos."}


def test_pagina_descarta_lo_que_no_encaja():
    crudo = json.dumps({
        "pagina": 9, "tipo_pagina": "rarísimo", "descartado": ["anecdota", "virus"],
        "bloques": [
            {"tipo": "script", "texto": "x"},
            {"tipo": "ejercicio", "texto": 5},
            {"tipo": "ejercicio", "texto": "a" * 1501},
            {"tipo": "regla"},
            {"tipo": "ejercicio", "texto": "Con pasos indebidos.", "pasos": [{"katex": "x=1"}]},
            {"tipo": "ejercicio", "texto": "Gráfico bueno.", "grafico": {"tipo": "recta_numerica", "min": 0, "max": 5}},
            {"tipo": "ejercicio", "texto": "Gráfico malo.", "grafico": {"tipo": "recta_numerica", "min": 0, "max": 5, "svg": "<script/>"}},
            {"tipo": "ejercicio", "texto": "SVG crudo.", "grafico": "<svg onload='x'/>"},
            "no es objeto",
        ],
    })
    contenido, avisos = validar_pagina(crudo, 3)
    assert contenido["pagina"] == 3 and contenido["tipo_pagina"] == "otro" and contenido["descartado"] == ["anecdota"]
    textos = [b["texto"] for b in contenido["bloques"]]
    assert textos == ["Con pasos indebidos.", "Gráfico bueno.", "Gráfico malo.", "SVG crudo."]
    # T35: un «ejercicio» que trae pasos es un ejemplo resuelto (antes se ignoraban los pasos).
    assert contenido["bloques"][0]["tipo"] == "ejemplo_resuelto" and contenido["bloques"][0]["pasos"] == [{"katex": "x=1", "explicacion": None}]
    assert contenido["bloques"][1]["grafico"] == {"tipo": "recta_numerica", "min": 0, "max": 5}
    assert contenido["bloques"][2]["grafico"] is None and contenido["bloques"][3]["grafico"] is None
    assert len(avisos) >= 7
    assert not any("<script" in a or "aaaa" in a for a in avisos)  # los avisos no copian contenido


@pytest.mark.parametrize("crudo", ["no es json", "[1, 2]", json.dumps({"pagina": 1})])
def test_pagina_inutilizable(crudo):
    with pytest.raises(PaginaNoValida):
        validar_pagina(crudo, 1)


def test_instrucciones_piden_lo_acordado():
    texto = instrucciones_para(7)
    for clave in ("NO copies material con derechos ajenos", "PARAFRASÉALOS", "KaTeX", "SIN símbolos LaTeX", "NUNCA escribas SVG",
                  "nunca opción múltiple", "alternativas_omitidas", "Número de página: 7"):
        assert clave in texto


# ─── Piloto: controles de cuota ─────────────────────────────────────────────


def lineas(salida: Path) -> list[dict]:
    return [json.loads(l) for l in (salida / "consumo.jsonl").read_text(encoding="utf-8").splitlines()]


def test_procesa_una_a_una_y_no_reprocesa(pdf, tmp_path):
    salida = tmp_path / "piloto"
    modelo = ModeloFalso({n: pagina_json(n) for n in range(1, 7)})
    r = procesar(pdf, "1-3", salida, modelo)
    assert r.procesadas == [1, 2, 3] and r.parada == "completado" and modelo.llamadas == [1, 2, 3]
    assert r.fichas == 3 * Uso(1290, 600, 0).total
    guardada = json.loads((salida / "paginas" / "p0002.json").read_text(encoding="utf-8"))
    assert guardada["contenido"]["bloques"][0]["katex"] == "2x + 3 = 7" and guardada["uso"]["total"] == 1890
    assert [l["pagina"] for l in lineas(salida)] == [1, 2, 3] and all(l["resultado"] == "ok" for l in lineas(salida))
    assert not (salida / ".bloqueo").exists()

    r2 = procesar(pdf, "1-4", salida, modelo)
    assert r2.omitidas_ya_hechas == [1, 2, 3] and r2.procesadas == [4]
    assert modelo.llamadas == [1, 2, 3, 4]  # 1–3 NO se volvieron a enviar
    assert len(lineas(salida)) == 4


def test_tope_de_paginas(pdf, tmp_path):
    modelo = ModeloFalso({})
    r = procesar(pdf, "1-6", tmp_path / "s", modelo, max_paginas=2)
    assert r.procesadas == [1, 2] and r.parada == "tope_paginas" and r.pendientes == [3, 4, 5, 6]
    assert modelo.llamadas == [1, 2]
    with pytest.raises(ErrorPiloto):
        procesar(pdf, "1", tmp_path / "s", modelo, max_paginas=61)


def test_tope_de_fichas(pdf, tmp_path):
    modelo = ModeloFalso({}, uso=Uso(3000, 1000, 1000))
    r = procesar(pdf, "1-6", tmp_path / "s", modelo, max_fichas=9000)
    # 5000 por página: tras 2 páginas (10 000 ≥ 9000) no se empieza otra.
    assert r.procesadas == [1, 2] and r.parada == "tope_fichas" and r.fichas == 10_000


def test_fallo_reintentable_no_marca_la_pagina(pdf, tmp_path):
    salida = tmp_path / "s"
    modelo = ModeloFalso({2: ErrorModelo("cuota_o_servicio", "HTTP 429", reintentable=True)})
    r = procesar(pdf, "1-3", salida, modelo)
    assert r.procesadas == [1, 3] and r.fallidas == {2: "cuota_o_servicio"}
    assert not (salida / "paginas" / "p0002.json").exists()
    assert [l["resultado"] for l in lineas(salida)] == ["ok", "error:cuota_o_servicio", "ok"]
    r2 = procesar(pdf, "1-3", salida, ModeloFalso({}))
    assert r2.procesadas == [2] and r2.omitidas_ya_hechas == [1, 3]


def test_error_de_clave_para_todo(pdf, tmp_path):
    modelo = ModeloFalso({1: ErrorModelo("no_autorizado", "HTTP 401")})
    r = procesar(pdf, "1-4", tmp_path / "s", modelo)
    assert r.parada == "error:no_autorizado" and modelo.llamadas == [1] and r.pendientes == [2, 3, 4]


def test_respuesta_no_valida_se_registra_con_sus_fichas(pdf, tmp_path):
    salida = tmp_path / "s"
    r = procesar(pdf, "1", salida, ModeloFalso({1: "esto no es json"}))
    assert r.fallidas == {1: "respuesta_no_valida"} and r.fichas == 1890
    assert lineas(salida)[0]["resultado"] == "error:respuesta_no_valida" and lineas(salida)[0]["total"] == 1890
    assert not (salida / "paginas" / "p0001.json").exists()


def test_carpeta_de_otro_pdf_y_bloqueo(pdf, tmp_path):
    salida = tmp_path / "s"
    procesar(pdf, "1", salida, ModeloFalso({}))
    otro = tmp_path / "otro.pdf"
    Image.new("RGB", (100, 100), "white").save(otro)
    with pytest.raises(ErrorPiloto, match="OTRO PDF"):
        procesar(otro, "1", salida, ModeloFalso({}))
    (salida / ".bloqueo").write_text("ocupado")
    with pytest.raises(ErrorPiloto, match="en curso"):
        procesar(pdf, "2", salida, ModeloFalso({}))
    assert (salida / ".bloqueo").exists()  # el de la otra ejecución no se toca


def test_informe_de_consumo(pdf, tmp_path):
    salida = tmp_path / "s"
    procesar(pdf, "1-3", salida, ModeloFalso({2: "roto"}, uso=Uso(1000, 400, 100)))
    inf = informe_consumo(salida, paginas_totales=40, precio_entrada=0.3, precio_salida=2.5)
    assert inf["llamadas"] == 3 and inf["llamadas_fallidas"] == 1 and inf["paginas_ok"] == 2
    assert inf["fichas"] == {"entrada": 3000, "salida": 1200, "razonamiento": 300, "total": 4500}
    assert inf["media_por_pagina"]["total"] == 1500
    assert inf["estimacion"]["fichas"]["total"] == 4500 * 20  # gasto real (incluye la fallida) × 40/2
    assert inf["coste_usd"]["piloto"] == round((3000 * 0.3 + 1500 * 2.5) / 1e6, 4)
    assert informe_consumo(tmp_path / "vacia")["llamadas"] == 0


# ─── Cliente de Gemini (petición inyectada, sin red) ────────────────────────


def respuesta_gemini(texto, fin="STOP", **uso):
    return json.dumps({
        "candidates": [{"content": {"parts": [{"text": "pensando…", "thought": True}, {"text": texto}]}, "finishReason": fin}],
        "usageMetadata": {"promptTokenCount": 1300, "candidatesTokenCount": 700, "thoughtsTokenCount": 250, **uso},
        "modelVersion": "gemini-x-001",
    }).encode()


def config(**kw):
    return ConfigModelo(clave=CLAVE, modelo="gemini-prueba", origen_modelo="GEMINI_MODEL", **kw)


def test_gemini_peticion_y_uso():
    vistas = []

    def pedir(url, cabeceras, cuerpo, tiempo):
        vistas.append((url, cabeceras, json.loads(cuerpo)))
        return 200, respuesta_gemini(pagina_json(1))

    r = ModeloGemini(config(presupuesto_razonamiento=0), pedir=pedir).leer_pagina(b"\x89PNGdatos", "instrucciones")
    url, cabeceras, cuerpo = vistas[0]
    assert url.startswith("https://generativelanguage.googleapis.com/") and url.endswith("/gemini-prueba:generateContent")
    assert CLAVE not in url and cabeceras["x-goog-api-key"] == CLAVE
    partes = cuerpo["contents"][0]["parts"]
    assert partes[0]["inline_data"]["mime_type"] == "image/png" and partes[1]["text"] == "instrucciones"
    assert cuerpo["generationConfig"]["responseMimeType"] == "application/json"
    assert cuerpo["generationConfig"]["thinkingConfig"] == {"thinkingBudget": 0}
    assert r.uso == Uso(1300, 700, 250) and r.uso.total == 2250 and r.modelo == "gemini-x-001"
    assert r.texto == pagina_json(1)  # sin la parte de «pensamiento»


def test_gemini_reintenta_429_y_luego_responde():
    estados = iter([(429, b"{}"), (503, b"{}"), (200, respuesta_gemini("{}"))])
    esperas = []
    m = ModeloGemini(config(), pedir=lambda *a: next(estados), dormir=esperas.append)
    assert m.leer_pagina(b"\x89PNG", "i").texto == "{}"
    assert esperas == [5.0, 10.0]


def test_gemini_agota_reintentos():
    m = ModeloGemini(config(), pedir=lambda *a: (429, b"{}"), dormir=lambda s: None)
    with pytest.raises(ErrorModelo) as e:
        m.leer_pagina(b"\x89PNG", "i")
    assert e.value.codigo == "cuota_o_servicio" and e.value.reintentable


@pytest.mark.parametrize("estado,codigo", [(401, "no_autorizado"), (403, "no_autorizado"), (404, "modelo_inexistente"), (400, "http")])
def test_gemini_errores_sin_reintento_y_sin_secretos(estado, codigo):
    llamadas = []

    def pedir(*a):
        llamadas.append(1)
        return estado, json.dumps({"error": {"message": f"API key {CLAVE} not valid"}}).encode()

    with pytest.raises(ErrorModelo) as e:
        ModeloGemini(config(), pedir=pedir, dormir=lambda s: None).leer_pagina(b"\x89PNG", "i")
    assert e.value.codigo == codigo and len(llamadas) == 1
    assert CLAVE not in str(e.value) and "not valid" not in str(e.value)


@pytest.mark.parametrize("crudo,codigo", [
    (respuesta_gemini("{}", fin="MAX_TOKENS"), "salida_truncada"),
    (json.dumps({"promptFeedback": {"blockReason": "SAFETY"}}).encode(), "sin_respuesta"),
    (b"<html>", "respuesta_no_json"),
    (respuesta_gemini("   "), "sin_respuesta"),
])
def test_gemini_respuestas_raras(crudo, codigo):
    with pytest.raises(ErrorModelo) as e:
        ModeloGemini(config(), pedir=lambda *a: (200, crudo)).leer_pagina(b"\x89PNG", "i")
    assert e.value.codigo == codigo


def test_configuracion_desde_entorno():
    c = configuracion_desde_entorno({"GEMINI_API_KEY": CLAVE, "GEMINI_MODEL": "gemini-2.5-pro"})
    assert c.modelo == "gemini-2.5-pro" and c.origen_modelo == "GEMINI_MODEL" and c.presupuesto_razonamiento is None
    assert CLAVE not in repr(c)
    c2 = configuracion_desde_entorno({"GEMINI_API_KEY": CLAVE, "GEMINI_MODEL": "gemini-2.5-pro",
                                      "INGESTA_GEMINI_MODEL": "gemini-2.5-flash", "INGESTA_GEMINI_RAZONAMIENTO": "0"})
    assert c2.modelo == "gemini-2.5-flash" and c2.origen_modelo == "INGESTA_GEMINI_MODEL" and c2.presupuesto_razonamiento == 0
    for entorno, codigo in (
        ({"GEMINI_MODEL": "m"}, "sin_clave"),
        ({"GEMINI_API_KEY": CLAVE}, "sin_modelo"),
        ({"GEMINI_API_KEY": "con espacio", "GEMINI_MODEL": "m"}, "clave_no_valida"),
        ({"GEMINI_API_KEY": CLAVE, "GEMINI_MODEL": "../../otra/ruta"}, "modelo_no_valido"),
    ):
        with pytest.raises(ErrorModelo) as e:
            configuracion_desde_entorno(entorno)
        assert e.value.codigo == codigo and CLAVE not in str(e.value)


# ─── CLI ────────────────────────────────────────────────────────────────────


def test_cli_contar_procesar_falso_y_consumo(pdf, tmp_path, capsys):
    assert cli(["contar", "--pdf", str(pdf)], entorno={}) == 0
    assert json.loads(capsys.readouterr().out) == {"paginas": 6}
    falso = tmp_path / "falso.json"
    falso.write_text(json.dumps({"1": pagina_json(1), "2": pagina_json(2)}), encoding="utf-8")
    salida = tmp_path / "s"
    assert cli(["procesar", "--pdf", str(pdf), "--paginas", "1-2", "--salida", str(salida), "--falso", str(falso)], entorno={}) == 0
    assert json.loads(capsys.readouterr().out)["procesadas"] == [1, 2]
    assert cli(["consumo", "--salida", str(salida), "--paginas-totales", "10"], entorno={}) == 0
    assert json.loads(capsys.readouterr().out)["estimacion"]["paginas"] == 10


def test_cli_sin_clave_no_llama_a_nada(pdf, tmp_path, capsys):
    assert cli(["procesar", "--pdf", str(pdf), "--paginas", "1", "--salida", str(tmp_path / "s")], entorno={"GEMINI_MODEL": "m"}) == 2
    assert "GEMINI_API_KEY" in capsys.readouterr().err
    assert not (tmp_path / "s").exists()
