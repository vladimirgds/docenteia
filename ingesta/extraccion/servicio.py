"""Ruta protegida del servicio de Render para el piloto: UNA página por llamada.

Decisión del cliente (14-12-2026): ruta del servicio actual, con el mismo
token, una página por llamada (sin Shell ni Jobs, sin cortes por tiempo).

    POST /extraer?pagina=N
    Authorization: Bearer <INGESTA_VALIDADOR_TOKEN>
    Cuerpo: la imagen PNG de la página, o el PDF entero (se renderiza la página N).

Garantías:

* **Apagada por defecto**: sólo responde si `INGESTA_PILOTO_HABILITADO=1`.
* **La clave de Gemini no sale del servidor** y las INSTRUCCIONES las pone el
  servidor: con el token no se puede usar el modelo para otra cosa.
* **Tope diario de páginas** en el servidor (`INGESTA_PILOTO_MAX_PAGINAS_DIA`,
  30 por defecto), además de los topes de quien llama. Es por proceso: con
  2 workers de gunicorn, el máximo real es el doble.
* **Registro de fichas**: cada llamada deja una línea en el log de Render
  (página, resultado, fichas, segundos, modelo), sin contenido.
* Un intento por llamada y tiempo acotado: reintenta quien llama.
* Sin estado en disco: el PDF se renderiza en un temporal que se borra.
"""

from __future__ import annotations

import hmac
import io
import json
import os
import sys
import tempfile
import threading
import time
from datetime import date
from typing import Callable

from .modelo import ErrorModelo, ModeloGemini, configuracion_desde_entorno
from .pagina import PaginaNoValida, instrucciones_para, validar_pagina
from .pdf import PdfNoValido, renderizar_pagina

MIN_TOKEN = 32
MAX_BYTES_PNG = 8 * 1024 * 1024
MAX_BYTES_PDF = 80 * 1024 * 1024
MAX_LADO_PNG = 2400
MAX_PAGINA = 2000
TOPE_DIARIO_DEFECTO = 30
TIEMPO_MODELO = 120.0  # < --timeout 180 de gunicorn

Respuesta = tuple[str, list[tuple[str, str]], bytes]


def _json(estado: str, datos: dict) -> Respuesta:
    return estado, [("Content-Type", "application/json; charset=utf-8")], json.dumps(datos, ensure_ascii=False).encode("utf-8")


class ContadorDiario:
    """Páginas enviadas al modelo hoy (por proceso). Hilo-seguro."""

    def __init__(self, hoy: Callable[[], date] = date.today):
        self._hoy = hoy
        self._dia: date | None = None
        self._usadas = 0
        self._cerrojo = threading.Lock()

    def reservar(self, tope: int) -> bool:
        with self._cerrojo:
            dia = self._hoy()
            if dia != self._dia:
                self._dia, self._usadas = dia, 0
            if self._usadas >= tope:
                return False
            self._usadas += 1
            return True


def _png_valido(datos: bytes) -> bool:
    from PIL import Image

    if not datos.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    try:
        with Image.open(io.BytesIO(datos)) as im:
            if im.format != "PNG" or max(im.size) > MAX_LADO_PNG:
                return False
            im.verify()
        return True
    except Exception:
        return False


def _pagina_como_png(cuerpo: bytes, pagina: int) -> bytes:
    if cuerpo.startswith(b"%PDF-"):
        fd, ruta = tempfile.mkstemp(suffix=".pdf")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(cuerpo)
            return renderizar_pagina(ruta, pagina)
        finally:
            os.unlink(ruta)
    if len(cuerpo) <= MAX_BYTES_PNG and _png_valido(cuerpo):
        return cuerpo
    raise PdfNoValido("el cuerpo debe ser un PNG (≤ 8 MiB, lado ≤ 2400 px) o un PDF")


def extraer(environ: dict, entorno: dict, contador: ContadorDiario,
            crear_modelo: Callable[[dict], object] | None = None, reloj: Callable[[], float] = time.monotonic) -> Respuesta:
    if entorno.get("INGESTA_PILOTO_HABILITADO", "").strip() != "1":
        return _json("503 Service Unavailable", {"error": "piloto_deshabilitado"})
    token = entorno.get("INGESTA_VALIDADOR_TOKEN", "")
    if len(token) < MIN_TOKEN:
        return _json("503 Service Unavailable", {"error": "sin_token"})
    if not hmac.compare_digest(environ.get("HTTP_AUTHORIZATION", "").encode("utf-8"), f"Bearer {token}".encode("utf-8")):
        return _json("401 Unauthorized", {"error": "no_autorizado"})

    from urllib.parse import parse_qs

    valores = parse_qs(environ.get("QUERY_STRING", "")).get("pagina", [])
    if len(valores) != 1 or not valores[0].isdigit() or not 1 <= int(valores[0]) <= MAX_PAGINA:
        return _json("400 Bad Request", {"error": "pagina_no_valida"})
    pagina = int(valores[0])
    longitud = environ.get("CONTENT_LENGTH", "")
    if not longitud.isdigit() or int(longitud) == 0:
        return _json("411 Length Required", {"error": "longitud_requerida"})
    if int(longitud) > MAX_BYTES_PDF:
        return _json("413 Payload Too Large", {"error": "entrada_demasiado_grande"})

    try:
        modelo = (crear_modelo or (lambda e: ModeloGemini(configuracion_desde_entorno(e), reintentos=1, tiempo=TIEMPO_MODELO)))(entorno)
    except ErrorModelo as e:
        return _json("503 Service Unavailable", {"error": e.codigo})

    try:
        png = _pagina_como_png(environ["wsgi.input"].read(int(longitud)), pagina)
    except PdfNoValido as e:
        return _json("400 Bad Request", {"error": "cuerpo_no_valido", "detalle": str(e)})

    tope = entorno.get("INGESTA_PILOTO_MAX_PAGINAS_DIA", "").strip()
    if not contador.reservar(int(tope) if tope.isdigit() else TOPE_DIARIO_DEFECTO):
        return _json("429 Too Many Requests", {"error": "tope_diario"})

    inicio = reloj()
    registro = {"pagina": pagina}
    try:
        r = modelo.leer_pagina(png, instrucciones_para(pagina))
    except ErrorModelo as e:
        registro.update({"resultado": f"error:{e.codigo}", "segundos": round(reloj() - inicio, 1)})
        print(f"[extraer] {json.dumps(registro)}", file=sys.stderr)
        return _json("502 Bad Gateway", {"error": "modelo", "codigo": e.codigo, "reintentable": e.reintentable})

    uso = {"entrada": r.uso.entrada, "salida": r.uso.salida, "razonamiento": r.uso.razonamiento, "total": r.uso.total}
    registro.update({"modelo": r.modelo, **uso, "segundos": round(reloj() - inicio, 1)})
    datos = {"pagina": pagina, "modelo": r.modelo, "uso": uso, "fin": r.fin, "texto": r.texto}
    try:
        datos["contenido"], datos["avisos"] = validar_pagina(r.texto, pagina)
        registro["resultado"] = "ok"
    except PaginaNoValida:
        # Las fichas se gastaron: se informan igual, para el registro de consumo.
        datos.update({"contenido": None, "avisos": [], "error": "respuesta_no_valida"})
        registro["resultado"] = "error:respuesta_no_valida"
    print(f"[extraer] {json.dumps(registro)}", file=sys.stderr)
    return _json("200 OK", datos)
