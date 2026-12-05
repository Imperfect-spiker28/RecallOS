"""Tests for RecallOS."""

from __future__ import annotations

import json
from pathlib import Path

from recallos.cli import main
from recallos.index import RecallIndex


def test_ingest_deduplication_and_cited_query(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "storage.md").write_text(
        "# Storage\nSQLite WAL mode improves concurrent read latency.\nBackups run nightly.\n",
        encoding="utf-8",
    )
    (docs / "policy.md").write_text(
        "# Policy\nProtected targets require explicit approval before deployment.\n",
        encoding="utf-8",
    )

    idx = RecallIndex(tmp_path / "recall.db")
    first = idx.ingest_path(docs)
    assert first["files_indexed"] == 2
    assert first["files_skipped"] == 0

    second = idx.ingest_path(docs)
    assert second["files_indexed"] == 0
    assert second["files_skipped"] == 2

    hits = idx.query("SQLite concurrent read latency", top_k=2)
    assert len(hits) >= 1
    assert "storage.md" in hits[0].source
    assert hits[0].start_line == 1
    assert ":1-" in hits[0].citation


def test_cli_ingest_query_stats_json(tmp_path: Path, capsys) -> None:
    notes = tmp_path / "notes"
    notes.mkdir()
    (notes / "guide.txt").write_text("Deployments verify migration safety and bundle budgets.", encoding="utf-8")
    db = tmp_path / "cli.db"

    assert main(["ingest", str(notes), "--db", str(db), "--json"]) == 0
    ing = json.loads(capsys.readouterr().out)
    assert ing["files_indexed"] == 1

    assert main(["query", "migration safety", "--db", str(db), "--json"]) == 0
    q = json.loads(capsys.readouterr().out)
    assert len(q["hits"]) == 1
    assert "guide.txt" in q["hits"][0]["citation"]

    assert main(["stats", "--db", str(db), "--json"]) == 0
    st = json.loads(capsys.readouterr().out)
    assert st["documents"] == 1
