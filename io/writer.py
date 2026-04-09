"""Writer (Notebook) — live data producer.

Opens a Ken memory and writes lines to it.
Data goes to shared memory (mmap), visible to readers immediately.
Also appended to WAL journal for crash recovery.
"""

from __future__ import annotations

import sys
from pathlib import Path

from ..core.memory import KenMemory


class KenWriter:
    """Write-only interface — like a notebook."""

    def __init__(self, path: str | Path) -> None:
        self._mem = KenMemory(path)

    def write(self, line: str) -> int:
        """Write a line. Readers see it immediately."""
        return self._mem.write(line)

    def write_lines(self, lines: list[str]) -> int:
        """Write multiple lines using batch API. Returns total bytes written."""
        return self._mem.write_batch(lines)

    def close(self) -> None:
        self._mem.close()

    def __enter__(self) -> "KenWriter":
        return self

    def __exit__(self, *args) -> None:
        self.close()


def main() -> None:
    """CLI writer: reads stdin, writes to Ken memory (batch)."""
    if len(sys.argv) < 2:
        print("Usage: python -m ken.io.writer <path>")
        sys.exit(1)

    path = sys.argv[1]
    with KenWriter(path) as writer:
        lines = []
        for line in sys.stdin:
            lines.append(line.rstrip("\n"))
            if len(lines) >= 1000:
                writer.write_lines(lines)
                lines = []
        if lines:
            writer.write_lines(lines)


if __name__ == "__main__":
    main()
