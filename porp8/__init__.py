"""Pacote porp8 — wrapper mínimo para compatibilidade enquanto fazemos refactor.

Este arquivo expõe utilitários principais do script monolítico `PorP8_authors.py`.
"""

try:
	# tenta import absoluto (quando o repositório está no sys.path)
	from PorP8_authors import sanitize_filename, get_doi_from_title
except Exception:
	# fallback relativo (caso o pacote seja usado de outra forma)
	try:
		from ..PorP8_authors import sanitize_filename, get_doi_from_title
	except Exception:
		sanitize_filename = None
		get_doi_from_title = None

__all__ = ["sanitize_filename", "get_doi_from_title"]
