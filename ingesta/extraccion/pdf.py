"""Páginas de un PDF como imagen PNG (IC: «renderizado de PDFs por página como imagen»).

Se usa pypdfium2 (licencia BSD-3/Apache-2.0) y Pillow. NO PyMuPDF: su licencia
AGPL obligaría a publicar el código de un producto comercial.

El PDF del libro es material con copyright del cliente: se lee del disco local
o del servidor del piloto y NUNCA se copia al repositorio ni a los informes.
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

#: Lado mayor de la imagen enviada al modelo. Una página A4 a ~150 ppp. Más
#: píxeles = más fichas de imagen = más coste, sin mejorar la lectura de
#: fórmulas impresas.
LADO_MAXIMO = 1600
MAX_BYTES_PDF = 200 * 1024 * 1024


class PdfNoValido(ValueError):
    """El archivo no es un PDF legible (el mensaje no copia su contenido)."""


def huella(ruta: str | Path) -> str:
    """sha256 del archivo: identifica el PDF en el estado del piloto."""
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _abrir(ruta: str | Path):
    import pypdfium2 as pdfium  # importación diferida: las pruebas sin PDF no la necesitan

    ruta = Path(ruta)
    if not ruta.is_file():
        raise PdfNoValido("el PDF no existe")
    if ruta.stat().st_size > MAX_BYTES_PDF:
        raise PdfNoValido("el PDF supera el tamaño máximo")
    with open(ruta, "rb") as f:
        if f.read(5) != b"%PDF-":
            raise PdfNoValido("el archivo no es un PDF")
    try:
        return pdfium.PdfDocument(str(ruta))
    except Exception as e:  # pypdfium2 lanza PdfiumError
        raise PdfNoValido("el PDF no se puede abrir (¿dañado o protegido?)") from e


def contar_paginas(ruta: str | Path) -> int:
    doc = _abrir(ruta)
    try:
        return len(doc)
    finally:
        doc.close()


def renderizar_pagina(ruta: str | Path, numero: int, lado_maximo: int = LADO_MAXIMO) -> bytes:
    """PNG de la página `numero` (1 = primera), con el lado mayor ≤ `lado_maximo`."""
    doc = _abrir(ruta)
    try:
        if not 1 <= numero <= len(doc):
            raise PdfNoValido(f"la página {numero} no existe (el PDF tiene {len(doc)})")
        pagina = doc[numero - 1]
        ancho, alto = pagina.get_size()  # en puntos (1/72 pulgada)
        escala = lado_maximo / max(ancho, alto)
        imagen = pagina.render(scale=escala).to_pil().convert("RGB")
        salida = io.BytesIO()
        imagen.save(salida, format="PNG", optimize=True)
        return salida.getvalue()
    finally:
        doc.close()
