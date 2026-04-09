"""Reader (Live Consumer) — live data consumer.

Opens a Ken memory and reads lines as they appear.
Blocks until new data is available (live pipe).
"""

from __future__ import annotations

import sys
from pathlib import Path

from ..core.memory import KenMemory


class KenReader:
    """Read-only interface — live consumer."""

    def __init__(self, path: str | Path) -> None:
        self._mem = KenMemory(path)

    def read_all(self) -> list[str]:
        """Read all lines written so far."""
        return [line.decode("utf-8") for line in self._mem.read_all()]

    def read_live(self):
        """Block and yield new lines as they appear (live pipe)."""
        for line in self._mem.read_live():
            yield line.decode("utf-8")

    def close(self) -> None:
        self._mem.close()

    def __enter__(self) -> "KenReader":
        return self

    def __exit__(self, *args) -> None:
        self.close()


def main() -> None:
    """CLI reader: reads from Ken memory, prints to stdout."""
    if len(sys.argv) < 2:
        print("Usage: python -m ken.io.reader <path>")
        sys.exit(1)

    path = sys.argv[1]
    with KenReader(path) as reader:
        for line in reader.read_live():
            print(line, flush=True)


if __name__ == "__main__":
    main()
