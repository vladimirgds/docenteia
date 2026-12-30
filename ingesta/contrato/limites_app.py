"""T34: los límites de la APP que el importador (T6, `lib/ingesta/mapeo.ts`)
aplica al guardar, comprobados ya en el validador.

El contrato v2.2 admite textos más largos que las columnas de la app (una
locución hasta 2000 caracteres; la app guarda cada paso con 400 como máximo).
Sin esta comprobación un paquete podía salir «válido» del servicio y la vista
previa de la app rechazarlo entero con `excede_limite_app` (caso real: capítulo 7,
`$.procedimientos[3].pasos[0].locucion_avatar`, 29-12-2026).

Las cifras copian los esquemas zod de la app y un test las compara con los
archivos TypeScript para que no se desincronicen:

- `lib/docente/procedimientos.ts`: `procedimientoSchema`, `pasoSchema`, `preguntaSchema`;
- `lib/docente/curriculo.ts`: `ejercicioSchema`, `temaSchema`.

Como en la app, se mide el texto sin espacios en los extremos (`.trim()`).
"""

from __future__ import annotations

from typing import Any

from .hallazgos import CONTRATO, ERROR

TITULO_TEMA = 160
TITULO_PROCEDIMIENTO = 160
DESCRIPCION_PROCEDIMIENTO = 1000
EJEMPLO_PROCEDIMIENTO = 200
MAX_PASOS = 12
PASO_EXPLICA = 400
PASO_ESCRIBE = 200
PREGUNTA_ENUNCIADO = 300
PREGUNTA_RESPUESTA = 200
PISTA = 240
ENUNCIADO_EJERCICIO = 300
RESPUESTA_EJERCICIO = 200
MAX_PISTAS_EJERCICIO = 5
MAX_PARAMETROS = 6

CODIGO = "excede_limite_app"


def _ya_fallo(rec: Any, ruta: str) -> bool:
    """Un campo con error (p. ej. más largo que el propio contrato) no se
    diagnostica dos veces."""
    return any(h.ruta == ruta and h.severidad == ERROR for h in rec.hallazgos)


def _texto_largo(rec: Any, valor: Any, maximo: int, ruta: str) -> None:
    if isinstance(valor, str) and len(valor.strip()) > maximo and not _ya_fallo(rec, ruta):
        rec.error(CODIGO, CONTRATO, ruta, "no cabe en los límites de la app",
                  esperado=f"≤ {maximo} caracteres", encontrado=str(len(valor.strip())))


def _largo(rec: Any, objeto: Any, clave: str, maximo: int, ruta: str) -> None:
    if isinstance(objeto, dict):
        _texto_largo(rec, objeto.get(clave), maximo, f"{ruta}.{clave}")


def _cuantos(rec: Any, lista: Any, maximo: int, ruta: str, que: str) -> None:
    if isinstance(lista, (list, dict)) and len(lista) > maximo and not _ya_fallo(rec, ruta):
        rec.error(CODIGO, CONTRATO, ruta, f"demasiados {que} para la app",
                  esperado=f"≤ {maximo}", encontrado=str(len(lista)))


def _lista(paquete: dict, clave: str) -> list:
    valor = paquete.get(clave)
    return valor if isinstance(valor, list) else []


def comprobar_limites_app(paquete: Any, rec: Any) -> None:
    """Añade un ERROR por cada campo que la app no podría guardar."""
    if not isinstance(paquete, dict):
        return
    unidad = paquete.get("unidad")
    _largo(rec, unidad, "tema", TITULO_TEMA, "$.unidad")

    for i, m in enumerate(_lista(paquete, "metodos")):
        ruta = f"$.metodos[{i}]"
        _largo(rec, m, "titulo", TITULO_PROCEDIMIENTO, ruta)
        _largo(rec, m, "explicacion_avatar", DESCRIPCION_PROCEDIMIENTO, ruta)
        _largo(rec, m, "ejemplo_katex", EJEMPLO_PROCEDIMIENTO, ruta)
        _largo(rec, m, "locucion_avatar", PASO_EXPLICA, ruta)  # se guarda como el paso 1
        _largo(rec, m, "formula_katex", PASO_ESCRIBE, ruta)

    for i, p in enumerate(_lista(paquete, "procedimientos")):
        ruta = f"$.procedimientos[{i}]"
        if not isinstance(p, dict):
            continue
        _largo(rec, p, "titulo", TITULO_PROCEDIMIENTO, ruta)
        _largo(rec, p, "introduccion_avatar", DESCRIPCION_PROCEDIMIENTO, ruta)
        _largo(rec, p, "enunciado_katex", EJEMPLO_PROCEDIMIENTO, ruta)
        pasos = p.get("pasos")
        _cuantos(rec, pasos, MAX_PASOS, f"{ruta}.pasos", "pasos")
        for k, paso in enumerate(pasos if isinstance(pasos, list) else []):
            _largo(rec, paso, "locucion_avatar", PASO_EXPLICA, f"{ruta}.pasos[{k}]")
            _largo(rec, paso, "formula_katex", PASO_ESCRIBE, f"{ruta}.pasos[{k}]")
        ahora = p.get("ahora_tu")
        _largo(rec, ahora, "enunciado_katex", PREGUNTA_ENUNCIADO, f"{ruta}.ahora_tu")
        _largo(rec, ahora, "respuesta_correcta", PREGUNTA_RESPUESTA, f"{ruta}.ahora_tu")
        _largo(rec, ahora, "pista", PISTA, f"{ruta}.ahora_tu")

    for i, e in enumerate(_lista(paquete, "ejercicios")):
        ruta = f"$.ejercicios[{i}]"
        if not isinstance(e, dict):
            continue
        _largo(rec, e, "enunciado_katex", ENUNCIADO_EJERCICIO, ruta)
        _largo(rec, e, "respuesta_correcta", RESPUESTA_EJERCICIO, ruta)
        _largo(rec, e, "formula_respuesta", RESPUESTA_EJERCICIO, ruta)
        _cuantos(rec, e.get("variables"), MAX_PARAMETROS, f"{ruta}.variables", "variables")
        pistas = e.get("pistas")
        _cuantos(rec, pistas, MAX_PISTAS_EJERCICIO, f"{ruta}.pistas", "pistas")
        for k, pista in enumerate(pistas if isinstance(pistas, list) else []):
            _texto_largo(rec, pista, PISTA, f"{ruta}.pistas[{k}]")
