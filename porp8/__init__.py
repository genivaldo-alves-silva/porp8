"""Pacote porp8 — wrapper mínimo para compatibilidade enquanto fazemos refactor.

Este arquivo expõe utilitários principais do script monolítico `PorP8_authors.py`.
"""

from ..PorP8_authors import sanitize_filename, get_doi_from_title  # reexport

__all__ = ["sanitize_filename", "get_doi_from_title"]
