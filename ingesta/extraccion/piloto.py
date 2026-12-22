"""Piloto de extracción: un PDF, página a página, con control de cuota.

Controles pedidos por el cliente (13-12-2026):

* **tope de páginas** por ejecución (`max_paginas`) y **tope de fichas**
  (`max_fichas`): al alcanzarse, se para ANTES de empezar otra página;
* **una página a la vez**: secuencial, y un archivo de bloqueo impide dos
  ejecuciones simultáneas sobre la misma carpeta;
* **sin reprocesar**: una página con resultado guardado no se vuelve a enviar
  (para rehacerla hay que borrar su archivo a mano, a propósito);
* **registro de fichas**: cada llamada (también las fallidas) se anota en
  `consumo.jsonl` con las fichas de entrada, salida y razonamiento.

Carpeta de salida (fuera del repositorio: contiene texto derivado del libro):

    estado.json          huella del PDF, nº de páginas, versión de instrucciones
    paginas/p0007.json   resultado validado de cada página
    consumo.jsonl        una línea por llamada al modelo
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Protocol

from . import pdf as pdf_mod
from .modelo import ErrorModelo, Respuesta
from .pagina import VERSION_INSTRUCCIONES, PaginaNoValida, instrucciones_para, validar_pagina

MAX_PAGINAS_ABSOLUTO = 60  # ni con parámetros se procesa más en una ejecución
MAX_PAGINAS_DEFECTO = 5
MAX_FICHAS_DEFECTO = 250_000
#: Errores que detienen la ejecución: repetir sólo gastaría o fallaría igual.
FATALES = frozenset({"no_autorizado", "modelo_inexistente", "sin_clave", "sin_modelo", "piloto_deshabilitado",
                     "sin_token", "tope_diario_servidor", "modelo_no_autorizado", "url_no_valida"})


class Modelo(Protocol):
    nombre: str

    def leer_pagina(self, png: bytes, instrucciones: str) -> Respuesta: ...


class ErrorPiloto(RuntimeError):
    pass


@dataclass
class Resumen:
    procesadas: list[int] = field(default_factory=list)
    omitidas_ya_hechas: list[int] = field(default_factory=list)
    fallidas: dict[int, str] = field(default_factory=dict)
    pendientes: list[int] = field(default_factory=list)
    fichas: int = 0
    parada: str = "completado"

    def como_dict(self) -> dict:
        return {
            "procesadas": self.procesadas,
            "omitidas_ya_hechas": self.omitidas_ya_hechas,
            "fallidas": {str(k): v for k, v in self.fallidas.items()},
            "pendientes": self.pendientes,
            "fichas": self.fichas,
            "parada": self.parada,
        }


def rango_paginas(texto: str, total: int) -> list[int]:
    """«1-5,8,10-12» → [1..5, 8, 10..12], dentro de 1..total, sin repetir."""
    paginas: list[int] = []
    for parte in texto.split(","):
        parte = parte.strip()
        if not parte:
            continue
        if "-" in parte:
            a, b = parte.split("-", 1)
            if not (a.strip().isdigit() and b.strip().isdigit()):
                raise ErrorPiloto(f"rango de páginas no válido: «{parte}»")
            desde, hasta = int(a), int(b)
        elif parte.isdigit():
            desde = hasta = int(parte)
        else:
            raise ErrorPiloto(f"rango de páginas no válido: «{parte}»")
        if not 1 <= desde <= hasta <= total:
            raise ErrorPiloto(f"páginas fuera del PDF (1–{total}): «{parte}»")
        paginas.extend(p for p in range(desde, hasta + 1) if p not in paginas)
    if not paginas:
        raise ErrorPiloto("no se indicó ninguna página")
    return paginas


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _escribir_atomico(ruta: Path, datos: dict) -> None:
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporal, ruta)


def _archivo_pagina(salida: Path, n: int) -> Path:
    return salida / "paginas" / f"p{n:04d}.json"


class _Bloqueo:
    def __init__(self, salida: Path):
        self.ruta = salida / ".bloqueo"

    def __enter__(self):
        try:
            fd = os.open(self.ruta, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as e:
            raise ErrorPiloto(
                "ya hay una ejecución en curso sobre esta carpeta (si no es así, borra el archivo .bloqueo)"
            ) from e
        with os.fdopen(fd, "w") as f:
            f.write(f"{os.getpid()} {_ahora()}\n")
        return self

    def __exit__(self, *exc):
        self.ruta.unlink(missing_ok=True)


def _preparar_estado(salida: Path, huella: str, total: int, modelo: str) -> None:
    estado_ruta = salida / "estado.json"
    if estado_ruta.exists():
        estado = json.loads(estado_ruta.read_text(encoding="utf-8"))
        if estado.get("pdf_sha256") != huella:
            raise ErrorPiloto("esta carpeta pertenece a OTRO PDF: usa una carpeta de salida distinta")
        return
    _escribir_atomico(estado_ruta, {
        "pdf_sha256": huella,
        "paginas_pdf": total,
        "modelo_inicial": modelo,
        "instrucciones": VERSION_INSTRUCCIONES,
        "creado": _ahora(),
    })


def procesar(
    ruta_pdf: str | Path,
    paginas: str,
    salida: str | Path,
    modelo: Modelo,
    *,
    max_paginas: int = MAX_PAGINAS_DEFECTO,
    max_fichas: int = MAX_FICHAS_DEFECTO,
    renderizar: Callable[[Path, int], bytes] | None = None,
    reloj: Callable[[], float] = time.monotonic,
    aviso: Callable[[str], None] = lambda _m: None,
) -> Resumen:
    if not 1 <= max_paginas <= MAX_PAGINAS_ABSOLUTO:
        raise ErrorPiloto(f"max_paginas debe estar entre 1 y {MAX_PAGINAS_ABSOLUTO}")
    if max_fichas < 1:
        raise ErrorPiloto("max_fichas debe ser positivo")
    ruta_pdf = Path(ruta_pdf)
    salida = Path(salida)
    renderizar = renderizar or (lambda r, n: pdf_mod.renderizar_pagina(r, n))

    total = pdf_mod.contar_paginas(ruta_pdf)
    lista = rango_paginas(paginas, total)
    (salida / "paginas").mkdir(parents=True, exist_ok=True)
    resumen = Resumen()

    with _Bloqueo(salida):
        _preparar_estado(salida, pdf_mod.huella(ruta_pdf), total, modelo.nombre)
        consumo = (salida / "consumo.jsonl").open("a", encoding="utf-8")
        try:
            for n in lista:
                destino = _archivo_pagina(salida, n)
                if destino.exists():
                    resumen.omitidas_ya_hechas.append(n)
                    continue
                if len(resumen.procesadas) + len(resumen.fallidas) >= max_paginas:
                    resumen.parada = "tope_paginas"
                    resumen.pendientes = [p for p in lista if p >= n and not _archivo_pagina(salida, p).exists()]
                    break
                if resumen.fichas >= max_fichas:
                    resumen.parada = "tope_fichas"
                    resumen.pendientes = [p for p in lista if p >= n and not _archivo_pagina(salida, p).exists()]
                    break

                if hasattr(modelo, "preparar"):
                    modelo.preparar(n)  # sólo el modelo falso de las pruebas
                inicio = reloj()
                registro = {"pagina": n, "modelo": modelo.nombre, "fecha": _ahora()}
                try:
                    respuesta = modelo.leer_pagina(renderizar(ruta_pdf, n), instrucciones_para(n))
                except ErrorModelo as e:
                    registro.update({"resultado": f"error:{e.codigo}", "entrada": 0, "salida": 0, "razonamiento": 0, "total": 0,
                                     "segundos": round(reloj() - inicio, 2)})
                    consumo.write(json.dumps(registro, ensure_ascii=False) + "\n")
                    consumo.flush()
                    resumen.fallidas[n] = e.codigo
                    aviso(f"página {n}: {e}")
                    if not e.reintentable and e.codigo in FATALES:
                        resumen.parada = f"error:{e.codigo}"
                        resumen.pendientes = [p for p in lista if p > n and not _archivo_pagina(salida, p).exists()]
                        break
                    continue

                uso = respuesta.uso
                resumen.fichas += uso.total
                registro.update({"modelo": respuesta.modelo, "entrada": uso.entrada, "salida": uso.salida, "razonamiento": uso.razonamiento, "total": uso.total,
                                 "segundos": round(reloj() - inicio, 2)})
                try:
                    contenido, avisos = validar_pagina(respuesta.texto, n)
                except PaginaNoValida as e:
                    # Se pagó la llamada: queda registrada, pero la página NO se da por hecha.
                    registro["resultado"] = "error:respuesta_no_valida"
                    consumo.write(json.dumps(registro, ensure_ascii=False) + "\n")
                    consumo.flush()
                    resumen.fallidas[n] = "respuesta_no_valida"
                    aviso(f"página {n}: {e}")
                    continue
                registro["resultado"] = "ok"
                consumo.write(json.dumps(registro, ensure_ascii=False) + "\n")
                consumo.flush()
                _escribir_atomico(destino, {
                    "pagina": n,
                    "modelo": respuesta.modelo,
                    "instrucciones": VERSION_INSTRUCCIONES,
                    "uso": {"entrada": uso.entrada, "salida": uso.salida, "razonamiento": uso.razonamiento, "total": uso.total},
                    "fecha": registro["fecha"],
                    "avisos": avisos,
                    "contenido": contenido,
                })
                resumen.procesadas.append(n)
        finally:
            consumo.close()
    return resumen


def informe_consumo(salida: str | Path, paginas_totales: int | None = None,
                    precio_entrada: float | None = None, precio_salida: float | None = None) -> dict:
    """Totales de `consumo.jsonl` y estimación para `paginas_totales` páginas.

    Los precios (USD por millón de fichas) son OPCIONALES y los pone quien
    ejecuta: no se fijan en el código porque cambian por modelo y por fecha.
    Las fichas de razonamiento se cobran como salida.
    """
    ruta = Path(salida) / "consumo.jsonl"
    filas = [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()] if ruta.exists() else []
    ok = [f for f in filas if f.get("resultado") == "ok"]
    suma = lambda filas_, k: sum(int(f.get(k) or 0) for f in filas_)  # noqa: E731
    total = {k: suma(filas, k) for k in ("entrada", "salida", "razonamiento", "total")}
    paginas_ok = len({f["pagina"] for f in ok})
    informe: dict = {
        "llamadas": len(filas),
        "llamadas_fallidas": len(filas) - len(ok),
        "paginas_ok": paginas_ok,
        "fichas": total,
        "modelos": sorted({f.get("modelo", "?") for f in filas}),
        "segundos_por_pagina": round(sum(float(f.get("segundos") or 0) for f in ok) / len(ok), 1) if ok else None,
    }
    if paginas_ok:
        media = {k: round(suma(ok, k) / len(ok)) for k in ("entrada", "salida", "razonamiento", "total")}
        informe["media_por_pagina"] = media
        informe["maximo_por_pagina"] = max(int(f.get("total") or 0) for f in ok)
        if paginas_totales:
            # Se estima con el gasto REAL (incluye reintentos y llamadas fallidas pagadas).
            factor = paginas_totales / paginas_ok
            estimado = {k: round(v * factor) for k, v in total.items()}
            informe["estimacion"] = {"paginas": paginas_totales, "fichas": estimado}
            if precio_entrada is not None and precio_salida is not None:
                coste = (estimado["entrada"] * precio_entrada + (estimado["salida"] + estimado["razonamiento"]) * precio_salida) / 1e6
                gasto = (total["entrada"] * precio_entrada + (total["salida"] + total["razonamiento"]) * precio_salida) / 1e6
                informe["coste_usd"] = {"piloto": round(gasto, 4), "estimado": round(coste, 2)}
    return informe
