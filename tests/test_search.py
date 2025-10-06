import sys
import pathlib
import csv
import os
import pytest

repo_root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root))

from porp8 import search


def test_read_search_parameters_and_aggregate(tmp_path):
    # create dummy search parameters CSV
    params = tmp_path / "params.csv"
    with open(params, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["datasource", "search_type", "query", "period", "output_file"])
        writer.writerow(["--gscholar", "--title", "test query", "2020-2021", str(tmp_path / "out1.csv")])

    searches = search.read_search_parameters(params)
    assert isinstance(searches, list)
    assert searches[0]["query"] == "test query"

    # create dummy output CSV referenced by searches and aggregate
    out1 = tmp_path / "out1.csv"
    with open(out1, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["Title", "DOI"])
        writer.writerow(["Paper A", "10.1/abc"])

    master = tmp_path / "master.csv"
    search.aggregate_results(searches, master)
    assert master.exists()
    text = master.read_text(encoding='utf-8')
    assert "SearchTerm" in text


def test_execute_search_dry_run(monkeypatch, tmp_path):
    # Ensure subprocess.run is NOT called when dry_run=True
    called = {"run": False}

    def fake_run(*args, **kwargs):
        called["run"] = True

    monkeypatch.setattr("subprocess.run", fake_run)
    # call with dry_run True
    search.execute_search("--gscholar", "--title", "q", "2020-2021", str(tmp_path / "o.csv"), pop8query_path="./pop8query", dry_run=True)
    assert not called["run"]
