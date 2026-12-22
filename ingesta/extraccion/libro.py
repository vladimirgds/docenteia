"""Rutas del servicio para la pantalla «Subir libro (PDF)» (T23).

El navegador del administrador habla DIRECTAMENTE con este servicio, porque el
PDF de un libro (12 MB el de Álgebra 1.º) no cabe en una función de Vercel
(4,5 MB por petición). Para eso:

* **Ticket firmado y de vida corta.** La aplicación (sólo SUPERADMIN) firma un
  ticket con `INGESTA_VALIDADOR_TOKEN` (HMAC-SHA256, 15 minutos) y se lo da al
  navegador; el token nunca sale del servidor de la aplicación. Cabecera:
  `Authorization: Ticket v1.<expira>.<nonce>.<firma>`.
* **CORS sólo para los orígenes de la aplicación** (`INGESTA_ORIGENES_PERMITIDOS`,
  separados por comas). Sin esa variable, el navegador no puede llamar.
* **Apagado por defecto**, igual que `/extraer`: `INGESTA_PILOTO_HABILITADO=1`.

Rutas (todas `POST`, más el `OPTIONS` del navegador):

    /libro/recortar?desde=D&hasta=H   cuerpo: el PDF del libro (≤ 80 MB).
        Devuelve un PDF sólo con esas páginas (≤ 12): el navegador ya no vuelve
        a subir el libro entero. Cabecera `X-Paginas-Libro`: total del libro.
    /libro/pagina?pagina=K&numero=N   cuerpo: ese PDF recortado (o un PNG).
        Lee la página K del recorte con el modelo (instrucciones del servidor;
        `numero` = número de página en el libro). Igual que `/extraer`: tope
        diario, registro de fichas, la clave no sale del servidor.
    /libro/armar                      cuerpo: {"capitulo": {...}, "paginas": [...]}
        Ensambla el capítulo (contrato v2.2) y lo valida con SymPy, KaTeX y el
        catálogo CNEB del servicio. Determinista: no llama al modelo.

Para ensayos locales sin clave de Gemini:

* `INGESTA_EXTRACCION_REMOTA` (+ `INGESTA_EXTRACCION_REMOTA_TOKEN`): la página
  se lee a través del `/extraer` de OTRO servicio (el de Render), con su token.
* `INGESTA_EXTRACCION_GRABADA=<carpeta>`: SÓLO PRUEBAS. Devuelve lo grabado
  en `<carpeta>/paginas/pNNNN.json` (el formato del piloto) en lugar de llamar
  al modelo; sin coste y sin red.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import json
import os
import re
import secrets
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs

from .modelo import ErrorModelo, ModeloGemini, ModeloRemoto, Respuesta, Uso, configuracion_desde_entorno
from .pagina import PaginaNoValida, instrucciones_para, validar_pagina
from .pdf import PdfNoValido
from .servicio import MAX_BYTES_PDF, MAX_PAGINA, TIEMPO_MODELO, TOPE_DIARIO_DEFECTO, ContadorDiario, _pagina_como_png

MIN_TOKEN = 32
VIDA_TICKET = 15 * 60
MAX_PAGINAS_RECORTE = 12
MAX_BYTES_ARMAR = 2 * 1024 * 1024

RespuestaHttp = tuple[str, list[tuple[str, str]], bytes]


def _json(estado: str, datos: dict) -> RespuestaHttp:
    return estado, [("Content-Type", "application/json; charset=utf-8")], json.dumps(datos, ensure_ascii=False).encode("utf-8")


# ── Ticket ───────────────────────────────────────────────────────────────────

def _firma(token: str, expira: int, nonce: str) -> str:
    return hmac.new(token.encode("utf-8"), f"libro|v1|{expira}|{nonce}".encode("utf-8"), hashlib.sha256).hexdigest()


def emitir_ticket(token: str, ahora: float | None = None, vida: int = VIDA_TICKET) -> str:
    """Lo mismo que hace la aplicación (`lib/ingesta/libro.ts`); sirve a las pruebas."""
    expira = int(ahora if ahora is not None else time.time()) + vida
    nonce = secrets.token_hex(8)
    return f"v1.{expira}.{nonce}.{_firma(token, expira, nonce)}"


_RE_TICKET = re.compile(r"^Ticket v1\.(\d{10})\.([0-9a-f]{16})\.([0-9a-f]{64})$")


def ticket_valido(cabecera: str, token: str, ahora: float | None = None) -> bool:
    m = _RE_TICKET.match(cabecera or "")
    if not m or len(token) < MIN_TOKEN:
        return False
    expira, nonce, firma = int(m.group(1)), m.group(2), m.group(3)
    t = ahora if ahora is not None else time.time()
    if not (t < expira <= t + VIDA_TICKET + 60):
        return False
    return hmac.compare_digest(firma, _firma(token, expira, nonce))


# ── CORS ─────────────────────────────────────────────────────────────────────

def origen_permitido(environ: dict, entorno: dict) -> str | None:
    origen = environ.get("HTTP_ORIGIN", "")
    permitidos = {o.strip().rstrip("/") for o in entorno.get("INGESTA_ORIGENES_PERMITIDOS", "").split(",") if o.strip()}
    return origen if origen and origen in permitidos else None


def cabeceras_cors(origen: str | None) -> list[tuple[str, str]]:
    if not origen:
        return []
    return [
        ("Access-Control-Allow-Origin", origen),
        ("Vary", "Origin"),
        ("Access-Control-Expose-Headers", "X-Paginas-Libro"),
    ]


def preflight(environ: dict, entorno: dict) -> RespuestaHttp:
    origen = origen_permitido(environ, entorno)
    if not origen:
        return "403 Forbidden", [], b""
    return "204 No Content", [
        *cabeceras_cors(origen),
        ("Access-Control-Allow-Methods", "POST"),
        ("Access-Control-Allow-Headers", "Authorization, Content-Type"),
        ("Access-Control-Max-Age", "600"),
    ], b""


# ── Comunes ──────────────────────────────────────────────────────────────────

def _autorizar(environ: dict, entorno: dict, exigir_piloto: bool) -> RespuestaHttp | None:
    if exigir_piloto and entorno.get("INGESTA_PILOTO_HABILITADO", "").strip() != "1":
        return _json("503 Service Unavailable", {"error": "piloto_deshabilitado"})
    token = entorno.get("INGESTA_VALIDADOR_TOKEN", "")
    if len(token) < MIN_TOKEN:
        return _json("503 Service Unavailable", {"error": "sin_token"})
    if not ticket_valido(environ.get("HTTP_AUTHORIZATION", ""), token):
        return _json("401 Unauthorized", {"error": "no_autorizado"})
    return None


def _cuerpo(environ: dict, maximo: int) -> bytes | RespuestaHttp:
    longitud = environ.get("CONTENT_LENGTH", "")
    if not longitud.isdigit() or int(longitud) == 0:
        return _json("411 Length Required", {"error": "longitud_requerida"})
    if int(longitud) > maximo:
        return _json("413 Payload Too Large", {"error": "entrada_demasiado_grande"})
    return environ["wsgi.input"].read(int(longitud))


def _entero(environ: dict, nombre: str, minimo: int, maximo: int) -> int | None:
    valores = parse_qs(environ.get("QUERY_STRING", "")).get(nombre, [])
    if len(valores) != 1 or not valores[0].isdigit():
        return None
    n = int(valores[0])
    return n if minimo <= n <= maximo else None


# ── /libro/recortar ──────────────────────────────────────────────────────────

def recortar_pdf(datos: bytes, desde: int, hasta: int) -> tuple[bytes, int]:
    """PDF con las páginas [desde, hasta] (1 = primera) y el total del original."""
    import pypdfium2 as pdfium

    if not datos.startswith(b"%PDF-"):
        raise PdfNoValido("el cuerpo no es un PDF")
    fd, ruta = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(datos)
        try:
            origen = pdfium.PdfDocument(ruta)
        except Exception as e:
            raise PdfNoValido("el PDF no se puede abrir (¿dañado o protegido?)") from e
        try:
            total = len(origen)
            if not 1 <= desde <= hasta <= total:
                raise PdfNoValido(f"el libro tiene {total} páginas")
            nuevo = pdfium.PdfDocument.new()
            try:
                nuevo.import_pages(origen, list(range(desde - 1, hasta)))
                salida = io.BytesIO()
                nuevo.save(salida)
                return salida.getvalue(), total
            finally:
                nuevo.close()
        finally:
            origen.close()
    finally:
        os.unlink(ruta)


def recortar(environ: dict, entorno: dict) -> RespuestaHttp:
    if (r := _autorizar(environ, entorno, exigir_piloto=True)) is not None:
        return r
    desde = _entero(environ, "desde", 1, MAX_PAGINA)
    hasta = _entero(environ, "hasta", 1, MAX_PAGINA)
    if desde is None or hasta is None or hasta < desde or hasta - desde + 1 > MAX_PAGINAS_RECORTE:
        return _json("400 Bad Request", {"error": "paginas_no_validas", "maximo": MAX_PAGINAS_RECORTE})
    cuerpo = _cuerpo(environ, MAX_BYTES_PDF)
    if isinstance(cuerpo, tuple):
        return cuerpo
    try:
        pdf, total = recortar_pdf(cuerpo, desde, hasta)
    except PdfNoValido as e:
        return _json("400 Bad Request", {"error": "cuerpo_no_valido", "detalle": str(e)})
    print(f"[libro] recortar {json.dumps({'desde': desde, 'hasta': hasta, 'total': total, 'bytes': len(pdf)})}",
          file=sys.stderr)
    return "200 OK", [("Content-Type", "application/pdf"), ("X-Paginas-Libro", str(total))], pdf


# ── /libro/pagina ────────────────────────────────────────────────────────────

class ModeloGrabado:
    """SÓLO PRUEBAS: lee `<carpeta>/paginas/pNNNN.json` (formato del piloto)."""

    def __init__(self, carpeta: str):
        self._carpeta = Path(carpeta)
        self._pagina = 0
        self.nombre = "grabado"

    def preparar(self, pagina: int) -> None:
        self._pagina = pagina

    def leer_pagina(self, png: bytes, instrucciones: str) -> Respuesta:
        ruta = self._carpeta / "paginas" / f"p{self._pagina:04d}.json"
        if not ruta.is_file():
            raise ErrorModelo("sin_grabacion", "no hay grabación para esa página")
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        contenido = datos.get("contenido") if isinstance(datos, dict) and "contenido" in datos else datos
        uso = datos.get("uso") or {} if isinstance(datos, dict) else {}
        self.nombre = str(datos.get("modelo") or "grabado") if isinstance(datos, dict) else "grabado"
        return Respuesta(texto=json.dumps(contenido, ensure_ascii=False),
                         uso=Uso(int(uso.get("entrada") or 0), int(uso.get("salida") or 0), int(uso.get("razonamiento") or 0)),
                         modelo=self.nombre, fin="STOP")


def crear_modelo(entorno: dict):
    grabada = entorno.get("INGESTA_EXTRACCION_GRABADA", "").strip()
    if grabada:
        return ModeloGrabado(grabada)
    remota = entorno.get("INGESTA_EXTRACCION_REMOTA", "").strip()
    if remota:
        return ModeloRemoto(remota, entorno.get("INGESTA_EXTRACCION_REMOTA_TOKEN", "").strip())
    return ModeloGemini(configuracion_desde_entorno(entorno), reintentos=1, tiempo=TIEMPO_MODELO)


def pagina(environ: dict, entorno: dict, contador: ContadorDiario,
           fabrica: Callable[[dict], object] | None = None, reloj: Callable[[], float] = time.monotonic) -> RespuestaHttp:
    if (r := _autorizar(environ, entorno, exigir_piloto=True)) is not None:
        return r
    k = _entero(environ, "pagina", 1, MAX_PAGINAS_RECORTE)
    numero = _entero(environ, "numero", 1, MAX_PAGINA)
    if k is None or numero is None:
        return _json("400 Bad Request", {"error": "pagina_no_valida"})
    try:
        modelo = (fabrica or crear_modelo)(entorno)
    except ErrorModelo as e:
        return _json("503 Service Unavailable", {"error": e.codigo})
    cuerpo = _cuerpo(environ, MAX_BYTES_PDF)
    if isinstance(cuerpo, tuple):
        return cuerpo
    try:
        png = _pagina_como_png(cuerpo, k)
    except PdfNoValido as e:
        return _json("400 Bad Request", {"error": "cuerpo_no_valido", "detalle": str(e)})
    tope = entorno.get("INGESTA_PILOTO_MAX_PAGINAS_DIA", "").strip()
    if not contador.reservar(int(tope) if tope.isdigit() else TOPE_DIARIO_DEFECTO):
        return _json("429 Too Many Requests", {"error": "tope_diario"})

    inicio = reloj()
    registro: dict = {"pagina": numero}
    if hasattr(modelo, "preparar"):
        modelo.preparar(numero)
    try:
        r = modelo.leer_pagina(png, instrucciones_para(numero))
    except ErrorModelo as e:
        registro.update({"resultado": f"error:{e.codigo}", "segundos": round(reloj() - inicio, 1)})
        fallo: dict = {"error": "modelo", "codigo": e.codigo, "reintentable": e.reintentable}
        if getattr(e, "motivo", None):
            registro["motivo"] = fallo["motivo"] = e.motivo
        print(f"[libro] pagina {json.dumps(registro)}", file=sys.stderr)
        return _json("502 Bad Gateway", fallo)
    uso = {"entrada": r.uso.entrada, "salida": r.uso.salida, "razonamiento": r.uso.razonamiento, "total": r.uso.total}
    registro.update({"modelo": r.modelo, **uso, "segundos": round(reloj() - inicio, 1)})
    datos: dict = {"pagina": numero, "modelo": r.modelo, "uso": uso, "segundos": registro["segundos"]}
    try:
        datos["contenido"], datos["avisos"] = validar_pagina(r.texto, numero)
        registro["resultado"] = "ok"
    except PaginaNoValida:
        datos.update({"contenido": None, "avisos": [], "error": "respuesta_no_valida"})
        registro["resultado"] = "error:respuesta_no_valida"
    print(f"[libro] pagina {json.dumps(registro)}", file=sys.stderr)
    return _json("200 OK", datos)


# ── /libro/armar ─────────────────────────────────────────────────────────────

_CAMPOS_CAPITULO = {"numero", "rama", "grado", "tema", "competencia", "capacidades", "desempeno", "codigo_paquete"}


def armar(environ: dict, entorno: dict) -> RespuestaHttp:
    if (r := _autorizar(environ, entorno, exigir_piloto=False)) is not None:
        return r
    ruta_catalogo = entorno.get("INGESTA_CATALOGO_CNEB")
    if not ruta_catalogo:
        return _json("503 Service Unavailable", {"error": "catalogo_no_configurado"})
    cuerpo = _cuerpo(environ, MAX_BYTES_ARMAR)
    if isinstance(cuerpo, tuple):
        return cuerpo
    try:
        datos = json.loads(cuerpo.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return _json("400 Bad Request", {"error": "json_invalido"})
    if not isinstance(datos, dict) or not isinstance(datos.get("capitulo"), dict) or not isinstance(datos.get("paginas"), list):
        return _json("400 Bad Request", {"error": "cuerpo_no_valido"})
    if not 1 <= len(datos["paginas"]) <= MAX_PAGINAS_RECORTE:
        return _json("400 Bad Request", {"error": "paginas_no_validas", "maximo": MAX_PAGINAS_RECORTE})

    from contrato.catalogo import ErrorCatalogo, cargar_catalogo

    from .capitulo import DatosCapitulo, DatosNoValidos, armar_capitulo

    capitulo = {k: v for k, v in datos["capitulo"].items() if k in _CAMPOS_CAPITULO}
    paginas = []
    for p in datos["paginas"]:
        # Cada página se vuelve a limpiar aquí: lo que llega del navegador no es de fiar.
        if not isinstance(p, dict) or not isinstance(p.get("pagina"), int):
            return _json("400 Bad Request", {"error": "cuerpo_no_valido"})
        try:
            limpia, _ = validar_pagina(json.dumps(p, ensure_ascii=False), p["pagina"])
        except PaginaNoValida:
            return _json("400 Bad Request", {"error": "pagina_no_valida", "pagina": p["pagina"]})
        paginas.append(limpia)
    try:
        catalogo = cargar_catalogo(ruta_catalogo)
    except ErrorCatalogo:
        return _json("503 Service Unavailable", {"error": "catalogo_no_valido"})
    try:
        d = DatosCapitulo(**capitulo)
        borrador = armar_capitulo(paginas, d, catalogo)
    except (DatosNoValidos, TypeError) as e:
        return _json("400 Bad Request", {"error": "capitulo_no_valido", "detalle": str(e)[:200]})
    resumen = borrador.resumen
    print(f"[libro] armar {json.dumps({'capitulo': d.numero, **{k: resumen[k] for k in ('metodos', 'procedimientos', 'ejercicios', 'plantillas', 'pendientes_de_revision')}})}",
          file=sys.stderr)
    return _json("200 OK", borrador.a_dict())


RUTAS = ("/libro/recortar", "/libro/pagina", "/libro/armar")
