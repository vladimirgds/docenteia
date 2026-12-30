"""T16 — ruta protegida `POST /extraer` del servicio (una página por llamada)
y su cliente `ModeloRemoto`. Sin red: la ruta se llama como app WSGI y el
modelo de Gemini es falso. PDF sintético, sin material del cliente.
"""

from __future__ import annotations

import io
import json
from datetime import date

import pytest
from PIL import Image, ImageDraw

import servicio
from extraccion.modelo import ErrorModelo, ModeloRemoto, Respuesta, Uso
from extraccion.pagina import instrucciones_para
from extraccion.piloto import procesar
from extraccion.servicio import ContadorDiario, extraer

TOKEN = "t" * 40
CLAVE_GEMINI = "g" * 39


def png(ancho=600, alto=800) -> bytes:
    im = Image.new("RGB", (ancho, alto), "white")
    ImageDraw.Draw(im).text((20, 20), "2x + 3 = 7", fill="black")
    salida = io.BytesIO()
    im.save(salida, format="PNG")
    return salida.getvalue()


@pytest.fixture()
def pdf(tmp_path):
    paginas = [Image.new("RGB", (595, 842), "white") for _ in range(4)]
    ruta = tmp_path / "sintetico.pdf"
    paginas[0].save(ruta, save_all=True, append_images=paginas[1:])
    return ruta


def pagina_ok(n):
    return json.dumps({"pagina": n, "tipo_pagina": "contenido", "descartado": [],
                       "bloques": [{"tipo": "ejercicio", "katex": "2x + 3 = 7", "alternativas_omitidas": True}]})


class GeminiFalso:
    def __init__(self, texto=None, error=None):
        self.texto, self.error, self.vistas = texto, error, []

    def leer_pagina(self, imagen, instrucciones):
        self.vistas.append((imagen, instrucciones))
        if self.error:
            raise self.error
        return Respuesta(texto=self.texto, uso=Uso(1300, 650, 50), modelo="gemini-falso", fin="STOP")


def entorno(**extra):
    base = {"INGESTA_PILOTO_HABILITADO": "1", "INGESTA_VALIDADOR_TOKEN": TOKEN,
            "GEMINI_API_KEY": CLAVE_GEMINI, "GEMINI_MODEL": "gemini-prueba"}
    base.update(extra)
    return base


def environ(cuerpo=b"", query="pagina=4", token=TOKEN, longitud=None):
    e = {"REQUEST_METHOD": "POST", "PATH_INFO": "/extraer", "QUERY_STRING": query,
         "CONTENT_LENGTH": str(len(cuerpo)) if longitud is None else longitud, "wsgi.input": io.BytesIO(cuerpo)}
    if token is not None:
        e["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    return e


def llamar(cuerpo=b"", modelo=None, contador=None, env=None, **kw):
    estado, _, crudo = extraer(environ(cuerpo, **kw), env or entorno(), contador or ContadorDiario(),
                               crear_modelo=(lambda e: modelo) if modelo else None)
    return int(estado.split()[0]), json.loads(crudo)


# ─── la ruta ────────────────────────────────────────────────────────────────


def wsgi(env, cuerpo=b"", metodo="POST"):
    capturado = {}
    e = environ(cuerpo)
    e["REQUEST_METHOD"] = metodo
    respuesta = b"".join(servicio.crear_app(env)(e, lambda s, c: capturado.update(estado=s, cabeceras=dict(c))))
    return int(capturado["estado"].split()[0]), json.loads(respuesta), capturado["cabeceras"]


def test_apagada_por_defecto_y_enrutada():
    sin = {"INGESTA_VALIDADOR_TOKEN": TOKEN, "GEMINI_API_KEY": CLAVE_GEMINI, "GEMINI_MODEL": "m"}
    estado, datos, cabeceras = wsgi(sin, png())
    assert estado == 503 and datos == {"error": "piloto_deshabilitado"} and cabeceras["Cache-Control"] == "no-store"
    assert wsgi(sin, metodo="GET")[0] == 405


@pytest.mark.parametrize("kw,estado,error", [
    ({"token": "otro" * 10}, 401, "no_autorizado"),
    ({"token": None}, 401, "no_autorizado"),
    ({"query": "pagina=0"}, 400, "pagina_no_valida"),
    ({"query": "pagina=abc"}, 400, "pagina_no_valida"),
    ({"query": "pagina=1&pagina=2"}, 400, "pagina_no_valida"),
    ({"query": ""}, 400, "pagina_no_valida"),
    ({"longitud": ""}, 411, "longitud_requerida"),
    ({"longitud": str(81 * 1024 * 1024)}, 413, "entrada_demasiado_grande"),
])
def test_controles_de_entrada(kw, estado, error):
    modelo = GeminiFalso(pagina_ok(4))
    s, datos = llamar(png(), modelo, **kw)
    assert (s, datos["error"]) == (estado, error) and modelo.vistas == []


def test_sin_token_o_sin_clave_de_gemini_en_el_servidor():
    assert llamar(png(), env=entorno(INGESTA_VALIDADOR_TOKEN="corto")) == (503, {"error": "sin_token"})
    assert llamar(png(), env=entorno(GEMINI_API_KEY="")) == (503, {"error": "sin_clave"})
    assert llamar(png(), env=entorno(GEMINI_MODEL="")) == (503, {"error": "sin_modelo"})


@pytest.mark.parametrize("cuerpo", [b"hola", b"\x89PNG\r\n\x1a\nroto", png(2500, 100)])
def test_cuerpo_no_valido(cuerpo):
    modelo = GeminiFalso(pagina_ok(4))
    s, datos = llamar(cuerpo, modelo)
    assert s == 400 and datos["error"] == "cuerpo_no_valido" and modelo.vistas == []


def test_png_ok_con_instrucciones_del_servidor(capsys):
    modelo = GeminiFalso(pagina_ok(4))
    s, datos = llamar(png(), modelo)
    assert s == 200 and datos["uso"] == {"entrada": 1300, "salida": 650, "razonamiento": 50, "total": 2000}
    assert datos["contenido"]["bloques"][0]["alternativas_omitidas"] is True and datos["modelo"] == "gemini-falso"
    assert modelo.vistas[0][1] == instrucciones_para(4)  # las instrucciones las pone el servidor
    log = capsys.readouterr().err
    assert '"total": 2000' in log and '"resultado": "ok"' in log and "2x + 3" not in log  # fichas sí, contenido no


def test_pdf_entero_se_renderiza_la_pagina_pedida(pdf):
    modelo = GeminiFalso(pagina_ok(3))
    s, datos = llamar(pdf.read_bytes(), modelo, query="pagina=3")
    assert s == 200 and modelo.vistas[0][0].startswith(b"\x89PNG") and datos["pagina"] == 3
    s, datos = llamar(pdf.read_bytes(), GeminiFalso(pagina_ok(9)), query="pagina=9")
    assert s == 400 and datos["error"] == "cuerpo_no_valido"


def test_tope_diario_en_el_servidor():
    contador = ContadorDiario(hoy=lambda: date(2026, 12, 14))
    env = entorno(INGESTA_PILOTO_MAX_PAGINAS_DIA="2")
    modelo = GeminiFalso(pagina_ok(4))
    assert [llamar(png(), modelo, contador=contador, env=env)[0] for _ in range(3)] == [200, 200, 429]
    assert len(modelo.vistas) == 2
    otro_dia = ContadorDiario(hoy=iter([date(2026, 12, 14)] * 2 + [date(2026, 12, 15)]).__next__)
    assert [llamar(png(), modelo, contador=otro_dia, env=entorno(INGESTA_PILOTO_MAX_PAGINAS_DIA="1"))[0] for _ in range(3)] == [200, 429, 200]


def test_error_del_modelo_y_respuesta_no_valida(capsys):
    s, datos = llamar(png(), GeminiFalso(error=ErrorModelo("cuota_o_servicio", "HTTP 429", reintentable=True)))
    assert s == 502 and datos == {"error": "modelo", "codigo": "cuota_o_servicio", "reintentable": True}
    s, datos = llamar(png(), GeminiFalso("esto no es json"))
    assert s == 200 and datos["error"] == "respuesta_no_valida" and datos["contenido"] is None and datos["uso"]["total"] == 2000
    assert "esto no es json" not in capsys.readouterr().err


# ─── cliente remoto ─────────────────────────────────────────────────────────


def test_remoto_valida_url_y_token():
    for url in ("http://servidor.com", "https://a.com?x=1", "https://u:p@a.com", "ftp://a.com"):
        with pytest.raises(ErrorModelo):
            ModeloRemoto(url, TOKEN)
    with pytest.raises(ErrorModelo) as e:
        ModeloRemoto("https://a.com", "corto")
    assert e.value.codigo == "sin_token"
    ModeloRemoto("http://localhost:8000", TOKEN)


def test_remoto_peticion_y_respuesta():
    vistas = []

    def pedir(url, cabeceras, cuerpo, tiempo):
        vistas.append((url, cabeceras))
        return 200, json.dumps({"pagina": 4, "modelo": "gemini-x", "uso": {"entrada": 10, "salida": 5, "razonamiento": 1}, "texto": "{}", "fin": "STOP"}).encode()

    m = ModeloRemoto("https://serv.example.com/", TOKEN, pedir=pedir)
    m.preparar(4)
    r = m.leer_pagina(b"\x89PNG", "ignoradas")
    assert vistas[0][0] == "https://serv.example.com/extraer?pagina=4" and TOKEN not in vistas[0][0]
    assert vistas[0][1]["Authorization"] == f"Bearer {TOKEN}"
    assert r.uso == Uso(10, 5, 1) and r.modelo == "gemini-x"


@pytest.mark.parametrize("estado,datos,codigo", [
    (429, {"error": "tope_diario"}, "tope_diario_servidor"),
    (401, {"error": "no_autorizado"}, "no_autorizado"),
    (503, {"error": "piloto_deshabilitado"}, "piloto_deshabilitado"),
    (502, {"error": "modelo", "codigo": "no_autorizado", "reintentable": False}, "modelo_no_autorizado"),
])
def test_remoto_errores_sin_reintento(estado, datos, codigo):
    llamadas = []
    m = ModeloRemoto("https://a.com", TOKEN, pedir=lambda *a: (llamadas.append(1), (estado, json.dumps(datos).encode()))[1], dormir=lambda s: None)
    with pytest.raises(ErrorModelo) as e:
        m.leer_pagina(b"\x89PNG", "")
    assert e.value.codigo == codigo and not e.value.reintentable and len(llamadas) == 1


def test_remoto_reintenta_502_reintentable():
    respuestas = iter([
        (502, json.dumps({"error": "modelo", "codigo": "cuota_o_servicio", "reintentable": True}).encode()),
        (200, json.dumps({"texto": "{}", "uso": {}}).encode()),
    ])
    esperas = []
    m = ModeloRemoto("https://a.com", TOKEN, pedir=lambda *a: next(respuestas), dormir=esperas.append)
    assert m.leer_pagina(b"\x89PNG", "").texto == "{}" and esperas == [5.0]


# ─── de punta a punta: piloto local → ruta del servicio → Gemini falso ──────


def test_piloto_contra_la_ruta(pdf, tmp_path):
    gemini = GeminiFalso(pagina_ok(1))
    contador = ContadorDiario()

    def pedir(url, cabeceras, cuerpo, tiempo):
        query = url.split("?", 1)[1]
        e = environ(cuerpo, query=query, token=cabeceras["Authorization"].split(" ", 1)[1])
        estado, _, crudo = extraer(e, entorno(INGESTA_PILOTO_MAX_PAGINAS_DIA="3"), contador, crear_modelo=lambda _e: gemini)
        return int(estado.split()[0]), crudo

    salida = tmp_path / "piloto"
    remoto = ModeloRemoto("https://serv.example.com", TOKEN, pedir=pedir, dormir=lambda s: None)
    r = procesar(pdf, "1-4", salida, remoto, max_paginas=10)
    # El servidor admite 3 al día: la 4.ª se para con el tope del servidor, sin reintentos.
    assert r.procesadas == [1, 2, 3] and r.parada == "error:tope_diario_servidor" and len(gemini.vistas) == 3
    consumo = [json.loads(l) for l in (salida / "consumo.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [c["total"] for c in consumo] == [2000, 2000, 2000, 0] and consumo[0]["modelo"] == "gemini-falso"
    # Re-ejecutar no reenvía las páginas hechas.
    r2 = procesar(pdf, "1-3", salida, remoto)
    assert r2.omitidas_ya_hechas == [1, 2, 3] and len(gemini.vistas) == 3
