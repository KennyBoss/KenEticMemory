"""CLI — командная строка для KeneticMemory.

Commands:
    write PATH          Записать строки из stdin (batch)
    read PATH           Прочитать всё
    tail PATH           Живое чтение новых строк
    status PATH         Статус памяти
    fabric PATH         Показать матрицы
    compact PATH        Сжать память
    clear PATH          Очистить память

Copyright 2025 Kanan Musaev Yagub oqli.
Licensed under Apache-2.0.
"""

from __future__ import annotations

import argparse
import sys
import os

from keneticmemory.core.memory import KenMemory


def cmd_write(args: argparse.Namespace) -> int:
    """Write stdin lines to KeneticMemory (batch)."""
    mem = KenMemory(args.path)
    try:
        batch = []
        count = 0
        for line in sys.stdin:
            line = line.rstrip("\n")
            if line:
                batch.append(line)
                count += 1
                if len(batch) >= 1000:
                    mem.write_batch(batch)
                    batch = []
        if batch:
            mem.write_batch(batch)
        print(f"Written: {count} lines")
        return 0
    finally:
        mem.close()


def cmd_read(args: argparse.Namespace) -> int:
    """Read all lines from KeneticMemory."""
    if not os.path.exists(args.path + ".ken"):
        print(f"Memory not found: {args.path}")
        return 1

    mem = KenMemory(args.path)
    try:
        for line in mem.read_all():
            print(line.decode())
        return 0
    finally:
        mem.close()


def cmd_tail(args: argparse.Namespace) -> int:
    """Live read new lines as they appear."""
    if not os.path.exists(args.path + ".ken"):
        print(f"Memory not found: {args.path}")
        return 1

    mem = KenMemory(args.path, tail=True)
    try:
        for line in mem.read_live():
            print(line.decode(), flush=True)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        mem.close()


def cmd_status(args: argparse.Namespace) -> int:
    """Show memory status."""
    if not os.path.exists(args.path + ".ken"):
        print(f"Memory not found: {args.path}")
        return 1

    ken_size = os.path.getsize(args.path + ".ken")
    wal_size = os.path.getsize(args.path + ".wal") if os.path.exists(args.path + ".wal") else 0

    mem = KenMemory(args.path)
    line_count = sum(1 for _ in mem.read_all())
    mem.close()

    print(f".ken file:     {ken_size:,} bytes")
    print(f"WAL journal:   {wal_size:,} bytes")
    print(f"Lines:         {line_count:,}")
    return 0


def cmd_fabric(args: argparse.Namespace) -> int:
    """Show fabric memory info."""
    mem = KenMemory(args.path)
    fabric = mem.fabric
    print(f"Symbolic:     {fabric.symbolic_vocab:,} × {fabric.symbolic_dim} (int4)")
    print(f"Visual:       {fabric.visual_vocab:,} × {fabric.visual_dim} (int8)")
    print(f"Affective:    {fabric.affective_vocab:,} × {fabric.affective_dim} (float16)")
    print(f"Relations:    {len(fabric.relations)}")
    print(f"RAM:          {fabric.memory_human()}")
    mem.close()
    return 0


def cmd_compact(args: argparse.Namespace) -> int:
    """Compact memory — clear WAL after replay."""
    if not os.path.exists(args.path + ".ken"):
        print(f"Memory not found: {args.path}")
        return 1

    mem = KenMemory(args.path)
    mem._wal.truncate()
    print("Memory compacted. WAL cleared.")
    mem.close()
    return 0


def cmd_clear(args: argparse.Namespace) -> int:
    """Clear all memory."""
    ken_path = args.path + ".ken"
    wal_path = args.path + ".wal"

    if os.path.exists(ken_path):
        os.remove(ken_path)
    if os.path.exists(wal_path):
        os.remove(wal_path)

    print("Memory cleared.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="keneticmemory",
        description="KeneticMemory — Live Shared-Memory Fabric",
    )
    subparsers = parser.add_subparsers(dest="command")

    p_write = subparsers.add_parser("write", help="Write stdin to memory (batch)")
    p_write.add_argument("path", help="Path to memory (without extension)")
    p_write.set_defaults(func=cmd_write)

    p_read = subparsers.add_parser("read", help="Read all lines")
    p_read.add_argument("path", help="Path to memory (without extension)")
    p_read.set_defaults(func=cmd_read)

    p_tail = subparsers.add_parser("tail", help="Live read new lines")
    p_tail.add_argument("path", help="Path to memory (without extension)")
    p_tail.set_defaults(func=cmd_tail)

    p_status = subparsers.add_parser("status", help="Show memory status")
    p_status.add_argument("path", help="Path to memory (without extension)")
    p_status.set_defaults(func=cmd_status)

    p_fabric = subparsers.add_parser("fabric", help="Show fabric info")
    p_fabric.add_argument("path", help="Path to memory (without extension)")
    p_fabric.set_defaults(func=cmd_fabric)

    p_compact = subparsers.add_parser("compact", help="Compact memory")
    p_compact.add_argument("path", help="Path to memory (without extension)")
    p_compact.set_defaults(func=cmd_compact)

    p_clear = subparsers.add_parser("clear", help="Clear memory")
    p_clear.add_argument("path", help="Path to memory (without extension)")
    p_clear.set_defaults(func=cmd_clear)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
