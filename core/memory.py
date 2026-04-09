"""KenMemory — main entry point.

Combines mmap store + WAL journal + numeric fabric into one API.

Copyright 2025 Kanan Musaev Yagub oqli.
Licensed under Apache-2.0.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

from .mmap_store import MmapStore
from .wal_journal import WALJournal
from .fabric import MemoryFabric


class KenMemory:
    """Live shared-memory fabric with crash recovery.

    Usage:
        # Terminal 1 — writer
        mem = KenMemory("my_memory")
        mem.write("cat meows")

        # Terminal 2 — reader (blocks until new data)
        mem = KenMemory("my_memory")
        for line in mem.read_live():
            print(line.decode())
    """

    def __init__(
        self, path: str | Path, *, capacity: int = 100 * 1024 * 1024, tail: bool = False
    ) -> None:
        """Open or create Ken memory.

        Args:
            path: base path (without extension) — creates .ken and .wal
            capacity: mmap size in bytes (default 100MB)
            tail: if True, read_live() starts from current end (only new data)
        """
        self._path = Path(path)
        self._store = MmapStore(self._path, capacity=capacity, tail=tail)
        self._wal = WALJournal(self._path.with_suffix(".wal"), fsync_every=100)
        self._fabric = MemoryFabric()
        self._replay_wal()

    def _replay_wal(self) -> None:
        """Recover from WAL if mmap is behind."""
        store_pos = self._store.write_position
        count = 0
        for record in self._wal.replay():
            if count >= (store_pos - self._store.HEADER_SIZE) // 4:
                self._store.write(record)
            count += 1
        if count > 0:
            self._wal.truncate()

    def write(self, line: str | bytes) -> int:
        """Append a line. Visible to readers immediately."""
        return self._store.write(line)

    def write_batch(self, lines: list[str | bytes]) -> int:
        """Batch write multiple lines. Faster than individual writes."""
        return self._store.write_batch(lines)

    def read_all(self) -> Iterator[bytes]:
        """Read all lines written so far."""
        return self._store.read_all()

    def read_live(self) -> Iterator[bytes]:
        """Block and read new lines as they appear (live pipe)."""
        return self._store.read_live()

    @property
    def fabric(self) -> MemoryFabric:
        """Access numeric memory fabric for vector operations."""
        return self._fabric

    def close(self) -> None:
        self._store.close()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass
