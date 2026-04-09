"""Бенчмарк: RAM vs Диск для разных объёмов.

Показывает:
  - Размер файла .ken (аллоцировано)
  - Реальный размер данных (WAL)
  - RAM при записи
  - RAM при чтении
  - RAM при live tail
"""

from __future__ import annotations

import os
import tempfile
import tracemalloc

from keneticmemory.core.memory import KenMemory


def get_mem_mb():
    """Текущее потребление RAM процессом."""
    import resource
    ru = resource.getrusage(resource.RUSAGE_SELF)
    return ru.ru_maxrss / 1024  # MB (macOS returns KB)


def bench(lines: list[str], label: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "test")

        # ─ Запись ─
        tracemalloc.start()
        mem = KenMemory(path)
        mem.write_batch(lines)
        _, peak_write = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        mem.close()

        ken_size = os.path.getsize(path + ".ken")
        wal_size = os.path.getsize(path + ".wal") if os.path.exists(path + ".wal") else 0

        # ─ Чтение всё ─
        tracemalloc.start()
        mem2 = KenMemory(path)
        count = sum(1 for _ in mem2.read_all())
        _, peak_read = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        mem2.close()

        print(f"\n{'─'*60}")
        print(f"{label}: {len(lines):,} строк")
        print(f"{'─'*60}")
        print(f"  Файл .ken (аллоцировано):  {ken_size:>12,} байт  ({ken_size/1024/1024:.1f} MB)")
        print(f"  WAL (реальные данные):     {wal_size:>12,} байт  ({wal_size/1024/1024:.1f} MB)")
        print(f"  RAM (пик записи):          {peak_write:>12,} байт  ({peak_write/1024:.0f} KB)")
        print(f"  RAM (пик чтения):          {peak_read:>12,} байт  ({peak_read/1024:.0f} KB)")
        print(f"  Прочитано строк:           {count:>12,}")
        print(f"  Соотношение RAM/файл:      {peak_read/ken_size*100:.1f}%")


def main():
    print(f"{'='*60}")
    print(f"Kenetic: RAM vs Диск")
    print(f"{'='*60}")

    for n in [1_000, 10_000, 100_000, 500_000, 1_000_000]:
        lines = [f"строка_{i}: данные тестирования памяти номер {i}" for i in range(n)]
        bench(lines, f"{n:>9,}")

    # ─ Live tail RAM ─
    print(f"\n{'─'*60}")
    print("Live tail: 100K строк + 1000 новых")
    print(f"{'─'*60}")

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "live_test")
        lines = [f"initial_{i}" for i in range(100_000)]

        mem = KenMemory(path)
        mem.write_batch(lines)

        # Reader в tail режиме
        tracemalloc.start()
        reader = KenMemory(path, tail=True)
        import threading, time

        def _add_more():
            time.sleep(0.1)
            for i in range(1_000):
                mem.write(f"new_{i}")

        t = threading.Thread(target=_add_more)
        t.start()

        count = 0
        for line in reader.read_live():
            count += 1
            if count >= 1_000:
                break

        _, peak_tail = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        reader.close()
        mem.close()

        print(f"  RAM (live tail):  {peak_tail:>12,} байт  ({peak_tail/1024:.0f} KB)")
        print(f"  Прочитано:        {count:>12,} новых строк")


if __name__ == "__main__":
    main()
