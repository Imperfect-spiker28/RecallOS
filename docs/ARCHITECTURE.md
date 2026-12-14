# RecallOS Architecture

## Source Modules

- `src/recallos/__init__.py`
- `src/recallos/cli.py`
- `src/recallos/index.py`
- `src/recallos/ingest.py`

## Design Principles
- Zero external runtime dependencies (Python standard library only where applicable).
- Deterministic exit codes (`0` pass, non-zero fail) for CI/CD integration.
- Machine-readable JSON output alongside human-readable terminal summaries.
