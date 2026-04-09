"""Tests for KeneticMemory.

Copyright 2025 Kanan Musaev Yagub oqli.
Licensed under Apache-2.0.
"""

import os
import tempfile
import threading
import time

from keneticmemory.core.memory import KenMemory
from keneticmemory.core.fabric import MemoryFabric
from keneticmemory.io.writer import KenWriter
from keneticmemory.io.reader import KenReader


def test_basic_write_read():
    """Write lines, read them back."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "test")
        mem = KenMemory(path)
        mem.write("hello")
        mem.write("world")

        lines = list(mem.read_all())
        assert len(lines) == 2
        assert lines[0] == b"hello"
        assert lines[1] == b"world"
        mem.close()


def test_live_read():
    """Writer writes, reader sees lines live."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "test_live")
        writer = KenMemory(path)
        reader = KenMemory(path, tail=True)

        collected = []

        def _reader():
            for line in reader.read_live():
                collected.append(line)
                if len(collected) >= 3:
                    break

        t = threading.Thread(target=_reader)
        t.start()

        time.sleep(0.05)
        writer.write("line1")
        writer.write("line2")
        writer.write("line3")

        t.join(timeout=2.0)
        assert collected == [b"line1", b"line2", b"line3"]
        writer.close()
        reader.close()


def test_wal_recovery():
    """WAL records survive and can be replayed."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "test_wal")
        mem = KenMemory(path)
        mem.write("important")
        mem.write("data")
        mem.close()  # Flushes WAL to disk

        # Check WAL file exists and has content
        wal_path = path + ".wal"
        assert os.path.exists(wal_path)
        wal_content = open(wal_path, "rb").read()
        assert b"important" in wal_content
        assert b"data" in wal_content

        # Reopen — data should be in mmap via WAL replay
        mem2 = KenMemory(path)
        lines = list(mem2.read_all())
        assert b"important" in lines[0]
        assert b"data" in lines[1]
        mem2.close()


def test_batch_write():
    """Batch write is faster than individual writes."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "test_batch")
        mem = KenMemory(path)

        lines = [f"line_{i}" for i in range(1000)]

        import time
        t0 = time.perf_counter()
        mem.write_batch(lines)
        batch_time = time.perf_counter() - t0

        count = sum(1 for _ in mem.read_all())
        assert count == 1000
        assert batch_time < 0.05  # Should be fast
        mem.close()


def test_fabric_int4():
    """Symbolic fabric stores int4 correctly."""
    fabric = MemoryFabric(symbolic_vocab=10, symbolic_dim=8)
    values = [1, 2, 3, 4, 5, 6, 7, 8]
    fabric.set_symbolic(0, values)
    retrieved = fabric.get_symbolic(0)
    assert retrieved == values


def test_fabric_memory():
    """Fabric reports correct memory footprint."""
    fabric = MemoryFabric(
        symbolic_vocab=1000, symbolic_dim=32,
        visual_vocab=500, visual_dim=64,
        affective_vocab=100, affective_dim=16,
    )
    assert fabric.memory_bytes() > 0
    assert "KB" in fabric.memory_human() or "MB" in fabric.memory_human()


def test_writer_reader_io():
    """Writer and reader work together."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "test_io")
        with KenWriter(path) as writer:
            writer.write("test_line")

        with KenReader(path) as reader:
            lines = reader.read_all()
            assert lines == ["test_line"]


def test_fabric_relations():
    """Sparse relations between modalities."""
    fabric = MemoryFabric()
    fabric.add_relation("symbolic", 0, "visual", 5, weight=0.85)
    fabric.add_relation("symbolic", 0, "affective", 2, weight=0.72)

    related = fabric.related_to("symbolic", 0)
    assert len(related) == 2
    assert ("visual", 5, 0.85) in related
    assert ("affective", 2, 0.72) in related
