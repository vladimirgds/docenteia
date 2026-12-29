"""T33 · Mínimo de 3 procedimientos aunque el validador retire alguno.

Kim (29-12-2026, cap. 5 en la vista previa): «2 procedimientos paso a paso» con
el capítulo válido. Un procedimiento que no supera SymPy/KaTeX se retira del
paquete («retirado por el validador»); antes no se reponía y el capítulo podía
quedar con menos de los 3 que pide el IC. Ahora se repone con un procedimiento
escrito por el sistema (revisión humana pendiente) y se vuelve a validar.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from contrato.catalogo import cargar_catalogo
from contrato.validar import Politica
from extraccion import capitulo as C
from extraccion.capitulo import DatosCapitulo, armar_capitulo
from tests.test_algebra_t27 import paginas_teoria, paginas_teoria_como_el_modelo

CATALOGO = Path(__file__).resolve().parent.parent / "demo-catalogo-sintetico.json"
POLITICA = Politica()


def _con_fallos(monkeypatch, rutas: list[str]) -> dict:
    """La primera validación marca como erróneos los procedimientos dados."""
    real = C.validar_paquete
    estado = {"llamadas": 0}

    def falso(paquete, catalogo=None, politica=None, sha256=None):
        informe = real(paquete, catalogo, politica)
        estado["llamadas"] += 1
        if estado["llamadas"] > 1:
            return informe

        class Envoltura:
            def a_dict(self):
                d = informe.a_dict()
                d["hallazgos"] = list(d["hallazgos"]) + [
                    {"codigo": "enunciado_falso", "severidad": "error", "categoria": "contenido",
                     "ruta": ruta, "mensaje": "fallo inyectado en la prueba"} for ruta in rutas]
                return d
        return Envoltura()

    monkeypatch.setattr(C, "validar_paquete", falso)
    return estado


@pytest.mark.parametrize("paginas", [paginas_teoria, paginas_teoria_como_el_modelo])
@pytest.mark.parametrize("rutas", [["$.procedimientos[0].pasos[0]"],
                                   ["$.procedimientos[0].pasos[0]", "$.procedimientos[1].ahora_tu"]])
def test_lo_retirado_por_el_validador_se_repone(monkeypatch, paginas, rutas):
    _con_fallos(monkeypatch, rutas)
    b = armar_capitulo(paginas(), DatosCapitulo(numero=5), cargar_catalogo(CATALOGO), POLITICA)
    retirados = [d for d in b.descartes if "retirado por el validador: fallo inyectado" in d["motivo"]]
    assert len(retirados) == len(rutas), b.descartes
    procs = b.paquete["procedimientos"]
    assert b.resumen["procedimientos"] == len(procs) >= 3
    assert b.resumen["procedimientos_con_ahora_tu"] == len(procs)
    assert [p["orden"] for p in procs] == list(range(1, len(procs) + 1))
    # Lo repuesto lo escribió el sistema: queda para revisión humana.
    assert any(any("escrito por el sistema" in m for m in (p.get("revision_humana") or {}).get("motivos", []))
               for p in procs)
    errores = [h for h in b.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    assert not errores, errores


def test_sin_retiros_no_cambia_nada(monkeypatch):
    sin = armar_capitulo(paginas_teoria(), DatosCapitulo(numero=5), cargar_catalogo(CATALOGO), POLITICA)
    _con_fallos(monkeypatch, [])
    con = armar_capitulo(paginas_teoria(), DatosCapitulo(numero=5), cargar_catalogo(CATALOGO), POLITICA)
    assert sin.paquete["procedimientos"] == con.paquete["procedimientos"]


# ── Ejercicios: el mismo caso en el banco (mínimo 9, los tres niveles) ──────

def _rutas_de(paginas, cuales) -> tuple[list[str], dict]:
    b = armar_capitulo(paginas(), DatosCapitulo(numero=5), cargar_catalogo(CATALOGO), POLITICA)
    ejs = b.paquete["ejercicios"]
    return [f"$.ejercicios[{i}].respuesta_correcta" for i, e in enumerate(ejs) if cuales(i, e)], b.resumen


@pytest.mark.parametrize("paginas", [paginas_teoria, paginas_teoria_como_el_modelo])
def test_nivel_retirado_entero_se_repone(monkeypatch, paginas):
    rutas, antes = _rutas_de(paginas, lambda i, e: e["dificultad"] == "Básico" and not e["es_plantilla"])
    assert rutas
    _con_fallos(monkeypatch, rutas)
    b = armar_capitulo(paginas(), DatosCapitulo(numero=5), cargar_catalogo(CATALOGO), POLITICA)
    r = b.resumen
    assert sum("retirado por el validador: fallo inyectado" in d["motivo"] for d in b.descartes) == len(rutas)
    assert all(r["ejercicios_por_nivel"][n] >= 1 for n in ("Básico", "Intermedio", "Avanzado")), r
    assert r["ejercicios"] >= 9 and r["ejercicios_con_3_pistas"] == r["ejercicios"], r
    ejs = b.paquete["ejercicios"]
    assert [e["orden"] for e in ejs] == list(range(1, len(ejs) + 1))
    assert len({e["enunciado_katex"] for e in ejs}) == len(ejs)  # sin repetidos
    errores = [h for h in b.informe["hallazgos"] if h["severidad"] == "error" and h["codigo"] != "revision_humana_pendiente"]
    assert not errores, errores


def test_banco_bajo_el_minimo_se_repone(monkeypatch):
    rutas, antes = _rutas_de(paginas_teoria, lambda i, e: i < 5 and not e["es_plantilla"])
    _con_fallos(monkeypatch, rutas)
    b = armar_capitulo(paginas_teoria(), DatosCapitulo(numero=5), cargar_catalogo(CATALOGO), POLITICA)
    assert b.resumen["ejercicios"] >= 9, b.resumen
