"""Cliente del modelo multimodal (Gemini) para leer una página.

* La clave y el modelo vienen SÓLO del entorno: `GEMINI_API_KEY` y
  `GEMINI_MODEL` (los del tutor, decisión del cliente). `INGESTA_GEMINI_MODEL`
  permite otro modelo sólo para extracción; el cliente pidió que se le avise
  antes de usarlo.
* La clave va en la cabecera `x-goog-api-key`, nunca en la URL, y ningún
  mensaje de error la copia (ni copia el cuerpo de la respuesta).
* Sin dependencias: `urllib` de la biblioteca estándar. La función que hace
  la petición se inyecta, así que las pruebas no usan red.
* Cada llamada devuelve el USO de fichas (entrada, salida, razonamiento) que
  informa Gemini: es lo que se registra para el informe de consumo.
"""

from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

URL_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_BYTES_RESPUESTA = 4 * 1024 * 1024
TIEMPO_MAXIMO = 180.0
REINTENTOS = 3


class ErrorModelo(RuntimeError):
    """Fallo al llamar al modelo. `codigo` es estable; el mensaje no lleva secretos."""

    def __init__(self, codigo: str, mensaje: str, reintentable: bool = False):
        super().__init__(mensaje)
        self.codigo = codigo
        self.reintentable = reintentable


@dataclass(frozen=True)
class Uso:
    entrada: int = 0
    salida: int = 0
    razonamiento: int = 0

    @property
    def total(self) -> int:
        return self.entrada + self.salida + self.razonamiento


@dataclass(frozen=True)
class Respuesta:
    texto: str
    uso: Uso
    modelo: str
    fin: str = ""


@dataclass(frozen=True)
class ConfigModelo:
    clave: str = field(repr=False)
    modelo: str
    origen_modelo: str  # qué variable dio el modelo (para el informe; nunca la clave)
    max_salida: int = 8192
    presupuesto_razonamiento: int | None = None


def configuracion_desde_entorno(entorno: Mapping[str, str]) -> ConfigModelo:
    clave = (entorno.get("GEMINI_API_KEY") or "").strip()
    if not clave:
        raise ErrorModelo("sin_clave", "falta GEMINI_API_KEY en el entorno")
    if any(c.isspace() for c in clave) or not clave.isprintable():
        raise ErrorModelo("clave_no_valida", "GEMINI_API_KEY contiene caracteres no válidos")
    especifico = (entorno.get("INGESTA_GEMINI_MODEL") or "").strip()
    general = (entorno.get("GEMINI_MODEL") or "").strip()
    modelo, origen = (especifico, "INGESTA_GEMINI_MODEL") if especifico else (general, "GEMINI_MODEL")
    if not modelo:
        raise ErrorModelo("sin_modelo", "falta GEMINI_MODEL en el entorno")
    if not all(c.isalnum() or c in "-._" for c in modelo):
        raise ErrorModelo("modelo_no_valido", f"{origen} no es un nombre de modelo válido")
    presupuesto = (entorno.get("INGESTA_GEMINI_RAZONAMIENTO") or "").strip()
    return ConfigModelo(
        clave=clave,
        modelo=modelo,
        origen_modelo=origen,
        presupuesto_razonamiento=int(presupuesto) if presupuesto.isdigit() else None,
    )


#: (url, cabeceras, cuerpo, tiempo) → (estado HTTP, cuerpo de la respuesta)
Pedir = Callable[[str, dict, bytes, float], "tuple[int, bytes]"]


def _pedir_urllib(url: str, cabeceras: dict, cuerpo: bytes, tiempo: float) -> tuple[int, bytes]:
    solicitud = urllib.request.Request(url, data=cuerpo, headers=cabeceras, method="POST")
    try:
        with urllib.request.urlopen(solicitud, timeout=tiempo) as r:  # noqa: S310 (URL fija https)
            return r.status, r.read(MAX_BYTES_RESPUESTA + 1)
    except urllib.error.HTTPError as e:
        return e.code, e.read(MAX_BYTES_RESPUESTA + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErrorModelo("red", "no se pudo contactar con el modelo", reintentable=True) from e


class ModeloGemini:
    def __init__(self, config: ConfigModelo, pedir: Pedir = _pedir_urllib, dormir: Callable[[float], None] = time.sleep):
        self.config = config
        self._pedir = pedir
        self._dormir = dormir

    @property
    def nombre(self) -> str:
        return self.config.modelo

    def _cuerpo(self, png: bytes, instrucciones: str) -> bytes:
        generacion: dict[str, Any] = {
            "temperature": 0.1,
            "responseMimeType": "application/json",
            "maxOutputTokens": self.config.max_salida,
        }
        if self.config.presupuesto_razonamiento is not None:
            generacion["thinkingConfig"] = {"thinkingBudget": self.config.presupuesto_razonamiento}
        return json.dumps({
            "contents": [{"role": "user", "parts": [
                {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(png).decode("ascii")}},
                {"text": instrucciones},
            ]}],
            "generationConfig": generacion,
        }).encode("utf-8")

    def leer_pagina(self, png: bytes, instrucciones: str) -> Respuesta:
        url = f"{URL_BASE}/{self.config.modelo}:generateContent"
        cabeceras = {"Content-Type": "application/json", "x-goog-api-key": self.config.clave}
        cuerpo = self._cuerpo(png, instrucciones)
        ultimo: ErrorModelo | None = None
        for intento in range(REINTENTOS):
            if intento:
                self._dormir(min(60.0, 5.0 * 2 ** (intento - 1)))
            try:
                estado, crudo = self._pedir(url, cabeceras, cuerpo, TIEMPO_MAXIMO)
            except ErrorModelo as e:
                ultimo = e
                continue
            if len(crudo) > MAX_BYTES_RESPUESTA:
                raise ErrorModelo("respuesta_grande", "la respuesta del modelo supera el tamaño máximo")
            if estado == 200:
                return self._interpretar(crudo)
            if estado in (429, 500, 502, 503, 504):
                ultimo = ErrorModelo("cuota_o_servicio" if estado == 429 else "servicio", f"el modelo respondió HTTP {estado}", reintentable=True)
                continue
            if estado in (401, 403):
                raise ErrorModelo("no_autorizado", f"el modelo rechazó la clave (HTTP {estado})")
            if estado == 404:
                raise ErrorModelo("modelo_inexistente", f"el modelo «{self.config.modelo}» no existe (HTTP 404)")
            raise ErrorModelo("http", f"el modelo respondió HTTP {estado}")
        assert ultimo is not None
        raise ultimo

    def _interpretar(self, crudo: bytes) -> Respuesta:
        try:
            datos = json.loads(crudo)
        except ValueError as e:
            raise ErrorModelo("respuesta_no_json", "la respuesta del modelo no es JSON") from e
        uso = datos.get("usageMetadata") or {}
        consumo = Uso(
            entrada=int(uso.get("promptTokenCount") or 0),
            salida=int(uso.get("candidatesTokenCount") or 0),
            razonamiento=int(uso.get("thoughtsTokenCount") or 0),
        )
        candidatos = datos.get("candidates") or []
        if not candidatos:
            bloqueo = (datos.get("promptFeedback") or {}).get("blockReason") or "sin candidatos"
            raise ErrorModelo("sin_respuesta", f"el modelo no devolvió contenido ({bloqueo})")
        c = candidatos[0]
        partes = (c.get("content") or {}).get("parts") or []
        texto = "".join(p.get("text", "") for p in partes if isinstance(p, dict) and not p.get("thought"))
        fin = str(c.get("finishReason") or "")
        if fin == "MAX_TOKENS":
            raise ErrorModelo("salida_truncada", "la respuesta se cortó por el límite de fichas de salida")
        if not texto.strip():
            raise ErrorModelo("sin_respuesta", f"el modelo no devolvió texto ({fin or 'sin motivo'})")
        return Respuesta(texto=texto, uso=consumo, modelo=str(datos.get("modelVersion") or self.config.modelo), fin=fin)


class ModeloFalso:
    """Para pruebas y ensayos sin coste: devuelve respuestas fijas por página.

    `respuestas` es {número de página: texto JSON | ErrorModelo}. Registra las
    llamadas para comprobar que no se reprocesa nada.
    """

    nombre = "modelo-falso"

    def __init__(self, respuestas: Mapping[int, Any], uso: Uso = Uso(1290, 600, 0)):
        self._respuestas = dict(respuestas)
        self._uso = uso
        self.llamadas: list[int] = []
        self._pagina_actual = 0

    def preparar(self, pagina: int) -> None:
        self._pagina_actual = pagina

    def leer_pagina(self, png: bytes, instrucciones: str) -> Respuesta:
        assert png.startswith(b"\x89PNG"), "se esperaba una imagen PNG"
        self.llamadas.append(self._pagina_actual)
        r = self._respuestas.get(self._pagina_actual)
        if isinstance(r, ErrorModelo):
            raise r
        if r is None:
            r = json.dumps({"pagina": self._pagina_actual, "tipo_pagina": "otro", "descartado": [], "bloques": []})
        return Respuesta(texto=r if isinstance(r, str) else json.dumps(r, ensure_ascii=False), uso=self._uso, modelo=self.nombre, fin="STOP")
