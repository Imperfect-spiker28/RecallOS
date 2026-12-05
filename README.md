# RecallOS

Zero-dependency local document ingestion, TF-IDF ranked retrieval, and exact line-level source citation engine.

## Features

- **Line-aware chunking (`ingest`)** — Indexes Markdown, text, Python, TypeScript, and JSON files while preserving `start_line`–`end_line` spans.
- **SHA-256 deduplication** — Re-ingesting unchanged files skips redundant writes cleanly.
- **Ranked retrieval with citations (`query`)** — Scores chunks using BM25/TF-IDF weighting and returns snippets with exact `file:start-end` citations.
- **SQLite storage** — Single-file portable index (`recallos.db`) with `--json` output for agent pipelines.

## Installation

```bash
pip install -e .
```

## Usage

```bash
# Ingest a directory of notes or source files
recallos ingest examples/notes --db recallos.db

# Query with ranked source citations
recallos query "SQLite recovery and policy gates" --db recallos.db --top-k 3 --json
```

## CI Integration

A ready-to-use GitHub Actions workflow is included in [`docs/ci.yml`](docs/ci.yml).
