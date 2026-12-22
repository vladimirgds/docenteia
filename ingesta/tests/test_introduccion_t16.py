"""T16 — `unidad.introduccion` (decisión del cliente, 13-12-2026).

«Una introducción descriptiva de 3 a 5 oraciones en español natural sin LaTeX
antes de los métodos, procedimientos y ejercicios», guardada en la
descripción del tema. Clave OPCIONAL: los paquetes que ya existen siguen
validando igual. Sólo datos sintéticos.
"""

from __future__ import annotations

from contrato import ADVERTENCIA, ERROR
from contrato.esquema import PAQUETE, recorrer_campos
from test_contrato_t3 import catalogo, codigos, hallazgo, paquete, validar  # noqa: F401  (fixture)

BUENA = (
    "En este tema vamos a trabajar con las potencias. "
    "Una potencia es una forma corta de escribir una multiplicación repetida. "
    "Primero veremos las reglas y después las practicaremos con ejemplos. "
    "Al final resolverás ejercicios por tu cuenta."
)


def con_introduccion(texto):
    p = paquete()
    p["unidad"]["introduccion"] = texto
    return p


def test_el_campo_esta_en_el_esquema_y_es_opcional():
    campos = {ruta: campo for ruta, campo in recorrer_campos(PAQUETE)}
    campo = campos["$.unidad.introduccion"]
    assert campo.requerido is False and campo.nulable is True


def test_sin_introduccion_nada_cambia(catalogo):
    informe = validar(paquete(), catalogo)
    assert informe.hallazgos == []


def test_introduccion_buena_sin_hallazgos(catalogo):
    informe = validar(con_introduccion(BUENA), catalogo)
    assert informe.ok and informe.hallazgos == [], [(h.codigo, h.ruta) for h in informe.hallazgos]
    assert "campo_desconocido" not in codigos(informe)


def test_null_admitido(catalogo):
    assert validar(con_introduccion(None), catalogo).hallazgos == []


def test_pocas_o_demasiadas_oraciones_advierte(catalogo):
    corta = validar(con_introduccion("Vamos a estudiar potencias. Es fácil."), catalogo)
    h = hallazgo(corta, "conteo_insuficiente", "$.unidad.introduccion")
    assert h.severidad == ADVERTENCIA and corta.ok
    larga = validar(con_introduccion(" ".join(["Esta es una oración."] * 6)), catalogo)
    assert hallazgo(larga, "conteo_excesivo", "$.unidad.introduccion").severidad == ADVERTENCIA


def test_latex_en_la_introduccion_lo_juzga_t2(catalogo):
    informe = validar(con_introduccion(BUENA + r" Usaremos $x^2$ y \frac{1}{2}."), catalogo)
    assert any(h.ruta == "$.unidad.introduccion" for h in informe.hallazgos)


def test_tipo_y_longitud(catalogo):
    assert hallazgo(validar(con_introduccion(5), catalogo), "tipo_invalido", "$.unidad.introduccion").severidad == ERROR
    largo = validar(con_introduccion("a" * 1201), catalogo)
    assert any(h.ruta == "$.unidad.introduccion" and h.severidad == ERROR for h in largo.hallazgos)
