"""Line-aware document loader and chunker."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence

SUPPORTED_EXTENSIONS = {".md", ".txt", ".py", ".ts", ".tsx", ".js", ".json", ".sql", ".yml", ".yaml"}


@dataclass
class TextChunk:
    chunk_index: int
    start_line: int
    end_line: int
    text: str


def sha256_text(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def collect_files(target: str | Path, extensions: Sequence[str] | None = None) -> List[Path]:
    root = Path(target)
    if not root.exists():
        raise FileNotFoundError(f"Path not found: {root}")
    allowed = {e.lower() for e in (extensions or SUPPORTED_EXTENSIONS)}
    if root.is_file():
        return [root] if root.suffix.lower() in allowed else []
    files: List[Path] = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and ".git" not in p.parts and p.suffix.lower() in allowed:
            files.append(p)
    return files


def chunk_lines(content: str, max_lines: int = 24, overlap: int = 4) -> List[TextChunk]:
    """Split text into overlapping line-indexed chunks."""
    lines = content.splitlines()
    if not lines:
        return []

    step = max(1, max_lines - overlap)
    chunks: List[TextChunk] = []
    idx = 0
    chunk_num = 0
    while idx < len(lines):
        end = min(len(lines), idx + max_lines)
        snippet = "\n".join(lines[idx:end]).strip()
        if snippet:
            chunks.append(
                TextChunk(
                    chunk_index=chunk_num,
                    start_line=idx + 1,
                    end_line=end,
                    text=snippet,
                )
            )
            chunk_num += 1
        if end == len(lines):
            break
        idx += step
    return chunks
