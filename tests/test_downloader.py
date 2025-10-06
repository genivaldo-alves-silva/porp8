import sys
import pathlib
import pytest

repo_root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root))

from porp8 import downloader


def test_sanitize_filename_basic():
    name = 'A:/bad*name?<>|'
    clean = downloader.sanitize_filename(name)
    assert ':/*?<>|' not in clean
    assert clean.endswith('.pdf')


class DummyResp:
    def __init__(self, status_code, json_data):
        self.status_code = status_code
        self._json = json_data

    def json(self):
        return self._json


def test_try_unpaywall_monkeypatch(monkeypatch):
    sample = {'best_oa_location': {'url_for_pdf': 'https://example.com/file.pdf'}}

    def fake_get(url, timeout=None):
        return DummyResp(200, sample)

    monkeypatch.setattr('porp8.downloader.requests.get', fake_get)
    res = downloader.try_unpaywall('10.1/test', contact_email='a@b.com')
    assert res[0] == 'https://example.com/file.pdf'
