import sys
import pathlib
import pytest

# Garantir que o diretório do projeto está no sys.path para importar PorP8_authors
repo_root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root))

from PorP8_authors import sanitize_filename, get_doi_from_title


def test_sanitize_filename_removes_bad_chars():
    name = 'A:/bad*name?<>|'
    clean = sanitize_filename(name)
    assert ':/*?<>|' not in clean
    assert clean.endswith('.pdf')


class DummyResponse:
    def __init__(self, status_code, json_data):
        self.status_code = status_code
        self._json = json_data

    def json(self):
        return self._json


def test_get_doi_from_title_monkeypatch(monkeypatch):
    sample = {'message': {'items': [{'DOI': '10.1234/abcd'}]}}

    def fake_get(url, params=None, timeout=None):
        return DummyResponse(200, sample)

    monkeypatch.setattr('PorP8_authors.requests.get', fake_get)
    doi = get_doi_from_title('Some title')
    assert doi == '10.1234/abcd'
