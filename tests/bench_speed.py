"""Benchmark: KeneticMemory vs other memory types.

Compares:
  1. KeneticMemory (mmap + live pipe)
  2. Plain file (open/write/read)
  3. JSON dict
  4. SQLite database
  5. Python dict in-memory

Copyright 2025 Kanan Musaev Yagub oqli.
Licensed under Apache-2.0.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

try:
    from keneticmemory.core.memory import KenMemory
    HAS_KEN = True
except ImportError:
    HAS_KEN = False


LINES = [f"line_{i}: memory test data number {i}" for i in range(100_000)]
TEMP_DIR = tempfile.mkdtemp(prefix="kenetic_bench_")


def measure_ram(func):
    """Измерить пик RAM для функции."""
    tracemalloc.start()
    func()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak


# ─── 1. Ken Memory ─────────────────────────────────────────────────────────────

def ken_write(lines: list[str], path: str) -> float:
    """Записать через Ken. Возвращает время."""
    if not HAS_KEN:
        return 0.0
    mem = KenMemory(path, capacity=50 * 1024 * 1024)
    t0 = time.perf_counter()
    for line in lines:
        mem.write(line)
    mem.close()
    return time.perf_counter() - t0


def ken_write_batch(lines: list[str], path: str) -> float:
    """Batch запись через Ken."""
    if not HAS_KEN:
        return 0.0
    mem = KenMemory(path, capacity=50 * 1024 * 1024)
    t0 = time.perf_counter()
    # Write in chunks of 1000
    chunk_size = 1000
    for i in range(0, len(lines), chunk_size):
        mem.write_batch(lines[i:i + chunk_size])
    mem.close()
    return time.perf_counter() - t0


def ken_read_all(path: str) -> tuple[float, int]:
    """Прочитать всё через Ken. Возвращает (время, кол-во)."""
    if not HAS_KEN:
        return 0.0, 0
    mem = KenMemory(path)
    t0 = time.perf_counter()
    count = sum(1 for _ in mem.read_all())
    mem.close()
    return time.perf_counter() - t0, count


def ken_ram_write(lines: list[str], path: str) -> int:
    return measure_ram(lambda: ken_write(lines, path))


# ─── 2. Обычный файл ───────────────────────────────────────────────────────────

def file_write(lines: list[str], path: str) -> float:
    t0 = time.perf_counter()
    with open(path, "w") as f:
        for line in lines:
            f.write(line + "\n")
    return time.perf_counter() - t0


def file_read_all(path: str) -> tuple[float, int]:
    t0 = time.perf_counter()
    with open(path, "r") as f:
        count = sum(1 for _ in f)
    return time.perf_counter() - t0, count


def file_ram_write(lines: list[str], path: str) -> int:
    return measure_ram(lambda: file_write(lines, path))


# ─── 3. JSON dict (как SSA сейчас) ─────────────────────────────────────────────

def json_write(lines: list[str], path: str) -> float:
    data = {f"line_{i}": line for i, line in enumerate(lines)}
    t0 = time.perf_counter()
    with open(path, "w") as f:
        json.dump(data, f)
    return time.perf_counter() - t0


def json_read_all(path: str) -> tuple[float, int]:
    t0 = time.perf_counter()
    with open(path, "r") as f:
        data = json.load(f)
    return time.perf_counter() - t0, len(data)


def json_ram_write(lines: list[str], path: str) -> int:
    return measure_ram(lambda: json_write(lines, path))


# ─── 4. SQLite ─────────────────────────────────────────────────────────────────

def sqlite_write(lines: list[str], path: str) -> float:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS lines (id INTEGER PRIMARY KEY, text TEXT)")
    t0 = time.perf_counter()
    conn.executemany("INSERT INTO lines (text) VALUES (?)", [(l,) for l in lines])
    conn.commit()
    conn.close()
    return time.perf_counter() - t0


def sqlite_read_all(path: str) -> tuple[float, int]:
    conn = sqlite3.connect(path)
    t0 = time.perf_counter()
    rows = conn.execute("SELECT text FROM lines").fetchall()
    conn.close()
    return time.perf_counter() - t0, len(rows)


def sqlite_ram_write(lines: list[str], path: str) -> int:
    return measure_ram(lambda: sqlite_write(lines, path))


# ─── 5. Python dict (in-memory) ────────────────────────────────────────────────

def dict_write(lines: list[str], _path: str = "") -> float:
    t0 = time.perf_counter()
    data = {}
    for i, line in enumerate(lines):
        data[f"line_{i}"] = {"text": line, "index": i}
    return time.perf_counter() - t0, data


def dict_read_all(data: dict) -> tuple[float, int]:
    t0 = time.perf_counter()
    count = len(data)
    return time.perf_counter() - t0, count


def dict_ram_write(lines: list[str]) -> int:
    return measure_ram(lambda: dict_write(lines))


# ─── Запуск ─────────────────────────────────────────────────────────────────────

def run_bench(n_lines: int = 10_000) -> None:
    lines = LINES[:n_lines]
    ken_path = os.path.join(TEMP_DIR, "ken")
    file_path = os.path.join(TEMP_DIR, "plain.txt")
    json_path = os.path.join(TEMP_DIR, "data.json")
    sqlite_path = os.path.join(TEMP_DIR, "data.db")

    print(f"{'='*65}")
    print(f"Ken Memory Benchmark — {n_lines:,} строк")
    print(f"{'='*65}")

    # ─ Запись ─
    print(f"\n{'─── Запись (построчно) ───':^65}")
    print(f"{'Метод':<20} {'Время (мс)':<15} {'RAM (КБ)':<15}")
    print(f"{'-'*50}")

    t = ken_write(lines, ken_path)
    ram = ken_ram_write(lines, ken_path + "_ram")
    print(f"{'Ken Memory':<20} {t*1000:<15.1f} {ram/1024:<15.0f}")

    t = file_write(lines, file_path)
    ram = file_ram_write(lines, file_path + "_ram")
    print(f"{'Обычный файл':<20} {t*1000:<15.1f} {ram/1024:<15.0f}")

    t = json_write(lines, json_path)
    ram = json_ram_write(lines, json_path + "_ram")
    print(f"{'JSON dict':<20} {t*1000:<15.1f} {ram/1024:<15.0f}")

    t = sqlite_write(lines, sqlite_path)
    ram = sqlite_ram_write(lines, sqlite_path + "_ram")
    print(f"{'SQLite':<20} {t*1000:<15.1f} {ram/1024:<15.0f}")

    t, _ = dict_write(lines)
    ram = dict_ram_write(lines)
    print(f"{'Python dict (RAM)':<20} {t*1000:<15.1f} {ram/1024:<15.0f}")

    print(f"\n{'─── Запись (batch, Ken) ───':^65}")
    print(f"{'Метод':<20} {'Время (мс)':<15}")
    print(f"{'-'*35}")

    t = ken_write_batch(lines, ken_path + "_batch")
    print(f"{'Ken batch (×1000)':<20} {t*1000:<15.1f}")

    # ─ Чтение ─
    print(f"\n{'─── Чтение всех ───':^65}")
    print(f"{'Метод':<20} {'Время (мс)':<15} {'Строк':<15}")
    print(f"{'-'*50}")

    t, c = ken_read_all(ken_path)
    print(f"{'Ken Memory':<20} {t*1000:<15.1f} {c:<15,}")

    t, c = file_read_all(file_path)
    print(f"{'Обычный файл':<20} {t*1000:<15.1f} {c:<15,}")

    t, c = json_read_all(json_path)
    print(f"{'JSON dict':<20} {t*1000:<15.1f} {c:<15,}")

    t, c = sqlite_read_all(sqlite_path)
    print(f"{'SQLite':<20} {t*1000:<15.1f} {c:<15,}")

    # ─ Диск ─
    print(f"\n{'─── Размер на диске ───':^65}")
    print(f"{'Метод':<20} {'Размер':<15}")
    print(f"{'-'*35}")

    ken_size = os.path.getsize(ken_path + ".ken") if os.path.exists(ken_path + ".ken") else 0
    ken_data = os.path.getsize(ken_path + ".wal") if os.path.exists(ken_path + ".wal") else 0
    print(f"{'Ken Memory (mmap)':<20} {ken_size:,} байт (аллоцировано)")
    print(f"{'Ken Memory (данные)':<20} {ken_data:,} байт (реальные)")
    print(f"{'Обычный файл':<20} {os.path.getsize(file_path):,} байт")
    print(f"{'JSON dict':<20} {os.path.getsize(json_path):,} байт")
    print(f"{'SQLite':<20} {os.path.getsize(sqlite_path):,} байт")

    # ─ Итог ─
    ken_time = ken_write(lines, ken_path + "_final")
    file_time = file_write(lines, file_path + "_final")
    ratio = file_time / ken_time if ken_time > 0 else 0

    print(f"\n{'─── Итог ───':^65}")
    if HAS_KEN:
        print(f"Ken vs обычный файл: {ratio:.1f}x {'быстрее' if ratio > 1 else 'медленнее'}")
    else:
        print(f"Ken Memory не установлен")

    print(f"\nВременные файлы: {TEMP_DIR}")
    print(f"{'='*65}")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10_000
    run_bench(n)
