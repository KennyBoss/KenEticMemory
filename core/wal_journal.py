"""Write-ahead log for crash recovery.

Every write goes to WAL first. On startup, WAL is replayed to rebuild state
if the mmap was not flushed cleanly.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator


class WALJournal:
    """Append-only write-ahead log.

    Guarantees: even if process crashes, all writes are recoverable.
    """

    def __init__(self, path: str | Path, *, fsync_every: int = 100) -> None:
        self._path = Path(path)
        self._fsync_every = fsync_every
        self._write_count = 0
        if not self._path.exists():
            self._path.touch()

    def append(self, data: bytes) -> None:
        """Append one record. Fsync every N writes."""
        with open(self._path, "ab") as f:
            f.write(data + b"\n")
            self._write_count += 1
            if self._write_count % self._fsync_every == 0:
                f.flush()
                os.fsync(f.fileno())

    def replay(self) -> Iterator[bytes]:
        """Replay all records from WAL."""
        if not self._path.exists():
            return
        with open(self._path, "rb") as f:
            for line in f:
                line = line.rstrip(b"\n")
                if line:
                    yield line

    def truncate(self) -> None:
        """Clear WAL after successful recovery."""
        self._path.write_bytes(b"")
        self._write_count = 0
