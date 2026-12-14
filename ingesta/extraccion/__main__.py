"""CLI del piloto de extracción.

    # Cuántas páginas tiene el PDF (sin modelo, sin coste):
    python -m extraccion contar --pdf libro.pdf

    # Procesar páginas con Gemini (GEMINI_API_KEY y GEMINI_MODEL del entorno):
    python -m extraccion procesar --pdf libro.pdf --paginas 5-12 --salida piloto_cap01 \\
        --max-paginas 8 --max-fichas 200000

    # Vía el servicio de Render (la clave de Gemini queda en el servidor;
    # aquí sólo INGESTA_VALIDADOR_TOKEN). Una página por llamada:
    python -m extraccion procesar --pdf libro.pdf --paginas 3-5 --salida piloto_cap01 \
        --remoto https://serv-valida-docenteia.onrender.com

    # Ensayo sin coste con respuestas fijas (pruebas):
    python -m extraccion procesar ... --falso respuestas.json

    # Informe de consumo y estimación para todo el libro:
    python -m extraccion consumo --salida piloto_cap01 --paginas-totales 420 \\
        [--precio-entrada 0.30 --precio-salida 2.50]

Códigos de salida: 0 bien; 1 alguna página falló (se reintenta en la próxima
ejecución); 2 parámetros o configuración no válidos; 3 parada por error del
modelo (clave, modelo inexistente).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# `graficos` (hermano en ingesta/) se importa igual que en las pruebas.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from .modelo import ErrorModelo, ModeloFalso, ModeloGemini, ModeloRemoto, configuracion_desde_entorno  # noqa: E402
from .pdf import PdfNoValido, contar_paginas  # noqa: E402
from .piloto import MAX_FICHAS_DEFECTO, MAX_PAGINAS_DEFECTO, ErrorPiloto, informe_consumo, procesar  # noqa: E402


def _salida(datos: dict) -> None:
    sys.stdout.write(json.dumps(datos, ensure_ascii=False, indent=2) + "\n")


def main(argv: list[str], entorno: dict | None = None) -> int:
    entorno = dict(os.environ) if entorno is None else entorno
    p = argparse.ArgumentParser(prog="python -m extraccion")
    sub = p.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("contar")
    c.add_argument("--pdf", required=True)
    pr = sub.add_parser("procesar")
    pr.add_argument("--pdf", required=True)
    pr.add_argument("--paginas", required=True, help="p. ej. 5-12 o 3,5,7-9")
    pr.add_argument("--salida", required=True)
    pr.add_argument("--max-paginas", type=int, default=MAX_PAGINAS_DEFECTO)
    pr.add_argument("--max-fichas", type=int, default=MAX_FICHAS_DEFECTO)
    pr.add_argument("--falso", help="JSON {página: respuesta} para ensayar sin modelo real")
    pr.add_argument("--remoto", help="URL del servicio (POST /extraer); token en INGESTA_VALIDADOR_TOKEN")
    co = sub.add_parser("consumo")
    co.add_argument("--salida", required=True)
    co.add_argument("--paginas-totales", type=int)
    co.add_argument("--precio-entrada", type=float, help="USD por millón de fichas de entrada")
    co.add_argument("--precio-salida", type=float, help="USD por millón de fichas de salida")
    a = p.parse_args(argv)

    try:
        if a.orden == "contar":
            _salida({"paginas": contar_paginas(a.pdf)})
            return 0
        if a.orden == "consumo":
            _salida(informe_consumo(a.salida, a.paginas_totales, a.precio_entrada, a.precio_salida))
            return 0
        if a.falso and a.remoto:
            print("error: --falso y --remoto son excluyentes", file=sys.stderr)
            return 2
        if a.remoto:
            modelo = ModeloRemoto(a.remoto, entorno.get("INGESTA_VALIDADOR_TOKEN", "").strip())
            print("modelo: el del servicio remoto (GEMINI_MODEL de Render)", file=sys.stderr)
        elif a.falso:
            crudo = json.loads(Path(a.falso).read_text(encoding="utf-8"))
            modelo = ModeloFalso({int(k): v for k, v in crudo.items()})
        else:
            config = configuracion_desde_entorno(entorno)
            print(f"modelo: {config.modelo} (de {config.origen_modelo})", file=sys.stderr)
            modelo = ModeloGemini(config)
        resumen = procesar(a.pdf, a.paginas, a.salida, modelo, max_paginas=a.max_paginas, max_fichas=a.max_fichas,
                           aviso=lambda m: print(m, file=sys.stderr))
    except (ErrorPiloto, PdfNoValido) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except ErrorModelo as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    _salida(resumen.como_dict())
    if resumen.parada.startswith("error:"):
        return 3
    return 1 if resumen.fallidas else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
