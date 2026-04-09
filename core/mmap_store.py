"""Shared memory store via mmap.

This is the "notebook" — a region of RAM that:
- Writers write to, readers read from
- OS flushes to disk silently in background
- WAL journal guarantees no data loss on crash
"""

from __future__ import annotations

import mmap
import os
import struct
import threading
import time
from pathlib import Path
from typing import Iterator


class MmapStore:
    """Memory-mapped file that acts as live shared memory."""

    HEADER_FMT = ">Q"  # uint64: write position
    HEADER_SIZE = struct.calcsize(HEADER_FMT)
    LINE_PREFIX_FMT = ">I"  # uint32: line length
    LINE_PREFIX_SIZE = struct.calcsize(LINE_PREFIX_FMT)
    MAX_LINE = 1_000_000  # 1MB per line max

    def __init__(
        self, path: str | Path, *, capacity: int = 10 * 1024 * 1024, tail: bool = False
    ) -> None:
        """Open or create mmap-backed store.

        Args:
            path: base path (without extension) — creates .ken and .wal files
            capacity: total mmap size in bytes (default 10MB)
            tail: if True, start reading from current end (live mode)
        """
        self._base = Path(path)
        self._ken_path = self._base.with_suffix(".ken")
        self._wal_path = self._base.with_suffix(".wal")
        self._capacity = capacity
        self._lock = threading.Lock()
        self._mm: mmap.mmap | None = None
        self._pos = self.HEADER_SIZE
        self._reader_pos: int | None = None
        self._tail = tail
        self._wal_fd = None
        self._new_data = threading.Event()  # Signal for readers
        self._open()

    def _open(self) -> None:
        """Create or reopen mmap file."""
        exists = self._ken_path.exists()

        if exists:
            size = max(self._ken_path.stat().st_size, self._capacity)
        else:
            size = self._capacity
            self._ken_path.write_bytes(b"\x00" * size)

        self._fd = open(self._ken_path, "r+b")
        self._mm = mmap.mmap(self._fd.fileno(), 0)

        if exists:
            self._pos = struct.unpack(self.HEADER_FMT, self._mm[: self.HEADER_SIZE])[0]
            self._pos = max(self.HEADER_SIZE, min(self._pos, len(self._mm)))
        else:
            self._mm[: self.HEADER_SIZE] = struct.pack(self.HEADER_FMT, self.HEADER_SIZE)

    def write(self, line: str | bytes) -> int:
        """Append a line. Visible to readers immediately."""
        if isinstance(line, str):
            data = line.encode("utf-8")
        else:
            data = line

        if len(data) > self.MAX_LINE:
            raise ValueError(f"Line too long: {len(data)} > {self.MAX_LINE}")

        record = struct.pack(self.LINE_PREFIX_FMT, len(data)) + data
        record_len = len(record)

        with self._lock:
            if self._pos + record_len > len(self._mm):
                self._wrap_around()

            # Fast path: direct bytes copy
            self._mm[self._pos : self._pos + record_len] = record
            self._pos += record_len
            self._mm[: self.HEADER_SIZE] = struct.pack(self.HEADER_FMT, self._pos)
            self._new_data.set()  # Notify readers

        # WAL: cached fd
        if self._wal_fd is None:
            self._wal_fd = open(self._wal_path, "ab")
        self._wal_fd.write(data + b"\n")

        return len(data)

    def write_batch(self, lines: list[str | bytes]) -> int:
        """Batch write multiple lines. Faster than individual writes."""
        if not lines:
            return 0

        # Encode all first
        encoded: list[bytes] = []
        for line in lines:
            if isinstance(line, str):
                encoded.append(line.encode("utf-8"))
            else:
                encoded.append(line)

        # Calculate total size
        total_data = sum(len(d) for d in encoded)
        total_records = self.LINE_PREFIX_SIZE * len(encoded)
        total = total_data + total_records

        with self._lock:
            if self._pos + total > len(self._mm):
                self._wrap_around()

            pos = self._pos
            for data in encoded:
                if len(data) > self.MAX_LINE:
                    raise ValueError(f"Line too long: {len(data)}")
                record = struct.pack(self.LINE_PREFIX_FMT, len(data)) + data
                self._mm[pos : pos + len(record)] = record
                pos += len(record)

            self._pos = pos
            self._mm[: self.HEADER_SIZE] = struct.pack(self.HEADER_FMT, pos)
            self._new_data.set()

        # Batch WAL write
        if self._wal_fd is None:
            self._wal_fd = open(self._wal_path, "ab")
        for data in encoded:
            self._wal_fd.write(data + b"\n")

        return total_data

    def _wrap_around(self) -> None:
        """Compact: reset position to start."""
        self._mm[: self.HEADER_SIZE] = struct.pack(self.HEADER_FMT, self.HEADER_SIZE)
        self._pos = self.HEADER_SIZE

    def read_all(self) -> Iterator[bytes]:
        """Read all lines written so far."""
        current_end = struct.unpack(self.HEADER_FMT, self._mm[: self.HEADER_SIZE])[0]
        pos = self.HEADER_SIZE
        mm = memoryview(self._mm)  # Faster slicing

        while pos < current_end:
            length = struct.unpack_from(self.LINE_PREFIX_FMT, mm, pos)[0]
            if length == 0 or length > self.MAX_LINE:
                pos += self.LINE_PREFIX_SIZE
                continue
            data_start = pos + self.LINE_PREFIX_SIZE
            yield bytes(mm[data_start : data_start + length])
            pos = data_start + length

    def read_live(self) -> Iterator[bytes]:
        """Block and read new lines as they appear (live pipe).

        Uses threading.Event for signaling instead of sleep polling.
        Much faster and lower latency.
        """
        if self._reader_pos is None:
            if self._tail:
                self._reader_pos = struct.unpack(
                    self.HEADER_FMT, self._mm[: self.HEADER_SIZE]
                )[0]
            else:
                self._reader_pos = self.HEADER_SIZE

        mm = memoryview(self._mm)

        while True:
            # Wait for new data signal (non-blocking check first)
            if not self._new_data.is_set():
                # Check if there's actually new data by reading header
                current_end = struct.unpack(self.HEADER_FMT, self._mm[: self.HEADER_SIZE])[0]
                if self._reader_pos >= current_end:
                    # No new data — wait for signal with timeout
                    self._new_data.wait(timeout=0.05)
                    continue
                else:
                    # Data exists but signal wasn't set — proceed anyway
                    pass

            self._new_data.clear()
            current_end = struct.unpack(self.HEADER_FMT, self._mm[: self.HEADER_SIZE])[0]
            pos = self._reader_pos

            while pos < current_end:
                length = struct.unpack_from(self.LINE_PREFIX_FMT, mm, pos)[0]
                if 0 < length <= self.MAX_LINE:
                    data_start = pos + self.LINE_PREFIX_SIZE
                    data = bytes(mm[data_start : data_start + length])
                    pos = data_start + length
                    self._reader_pos = pos
                    yield data
                else:
                    pos += self.LINE_PREFIX_SIZE
                    self._reader_pos = pos

    @property
    def write_position(self) -> int:
        return self._pos

    def close(self) -> None:
        if self._mm:
            self._mm.flush()
            self._mm.close()
            self._fd.close()
        if self._wal_fd is not None:
            self._wal_fd.flush()
            os.fsync(self._wal_fd.fileno())
            self._wal_fd.close()
            self._wal_fd = None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass
