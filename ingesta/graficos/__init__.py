"""Generador vectorial propio: especificación JSON → SVG determinista (< 5 KB)."""

from .generador import TIPOS, EspecificacionNoValida, generar

__all__ = ["EspecificacionNoValida", "TIPOS", "generar"]
