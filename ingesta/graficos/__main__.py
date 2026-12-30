"""CLI: `python -m graficos especificacion.json [salida.svg]`.

Lee una especificación (o una LISTA de especificaciones) y escribe el SVG.
Con una lista, escribe un JSON con un SVG por elemento, listo para pegar en
`grafico_svg`. Código de salida 0 si todo se generó, 2 si alguna especificación
no es válida (el mensaje dice cuál y por qué, sin copiar su contenido).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .generador import EspecificacionNoValida, generar


def main(argv: list[str]) -> int:
    if not 1 <= len(argv) <= 2:
        print("uso: python -m graficos especificacion.json [salida]", file=sys.stderr)
        return 64
    entrada = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    try:
        if isinstance(entrada, list):
            resultado = json.dumps([generar(e) for e in entrada], ensure_ascii=False, indent=2)
        else:
            resultado = generar(entrada)
    except EspecificacionNoValida as e:
        print(f"especificación no válida: {e}", file=sys.stderr)
        return 2
    if len(argv) == 2:
        Path(argv[1]).write_text(resultado, encoding="utf-8")
    else:
        sys.stdout.write(resultado + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
