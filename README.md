# KeneticMemory

> Live Shared-Memory Fabric — Живая память с общей памятью

**English** | [Русский](#русская-версия)

---

## License / Лицензия

**Business Source License 1.1** — Free for testing, paid for production.

- ✅ Бесплатно: тестирование, обучение, до 100 запросов/день
- 💰 Платно: продакшен, бизнес, SaaS, коммерческие продукты
- 📅 Через 4 года → Apache 2.0 (бесплатно для всех)

---

## English

Write data → another process reads it **immediately**. Zero bytes on disk until saved.

### Quick Start

```bash
# Write
echo "cat meows" | python -m keneticmemory write /tmp/test

# Read all
python -m keneticmemory read /tmp/test

# Live tail (waits for new lines)
python -m keneticmemory tail /tmp/test

# Status
python -m keneticmemory status /tmp/test
```

### Python API

```python
from keneticmemory.core.memory import KenMemory

mem = KenMemory("/tmp/test")
mem.write("cat meows")
mem.write_batch(["dog barks", "cow moos"])

for line in mem.read_all():
    print(line.decode())

for line in mem.read_live():
    print(line.decode())

mem.close()
```

### Benchmark (100K lines)

| Method | Write | Read | RAM |
|--------|-------|------|-----|
| **KeneticMemory batch** | 96ms | **50ms** | 514 KB |
| KeneticMemory single | 263ms | 50ms | 514 KB |
| Plain file | 30ms | 28ms | 26 KB |
| JSON dict | 108ms | 131ms | 10 MB |
| SQLite | 121ms | 80ms | 5 MB |

### Why KeneticMemory?

- ✅ **Live pipe** — reader sees data immediately, no wait
- ✅ **Multi-process** — shared memory, no locks
- ✅ **Crash recovery** — WAL journal survives restarts
- ✅ **Low RAM** — 514 KB for 1M lines (mmap lazy loading)
- ✅ **Memory fabric** — int4/int8/float16 matrices for cognitive systems

### Architecture

```
Writer ──► Shared Memory (mmap) ──► Reader
                  │
             WAL Journal (batched fsync)
                  │
             Disk (silent, background)
```

### Files

```
keneticmemory/
├── core/
│   ├── memory.py        # KenMemory — main entry point
│   ├── mmap_store.py    # mmap shared memory + batch + event signal
│   ├── wal_journal.py   # Write-ahead log (batched fsync every 100 writes)
│   └── fabric.py        # Linked matrices (int4/int8/float16)
├── io/
│   ├── writer.py        # CLI writer (batch mode)
│   └── reader.py        # CLI reader (live pipe)
├── tests/
│   ├── test_ken.py      # 8 unit tests
│   ├── bench_speed.py   # Speed benchmark vs other methods
│   └── bench_memory.py  # RAM vs Disk benchmark
├── __main__.py           # CLI: write/read/tail/status/fabric/compact/clear
├── LICENSE               # Apache-2.0
└── README.md
```

### Tests

```bash
python -m pytest keneticmemory/tests/test_ken.py -v          # 8 passed
python -m keneticmemory.tests.bench_speed 100000             # Speed benchmark
python -m keneticmemory.tests.bench_memory                   # RAM vs Disk
```

### License

Business Source License 1.1 — Copyright 2025 Kanan Musaev Yagub oqli

- **Free**: testing, learning, up to 100 requests/day
- **Paid**: production, business, SaaS, commercial products
- **After 4 years**: becomes Apache 2.0 (free for all)

---

## Русская версия

Пишешь данные → другой процесс читает их **СРАЗУ**. Ноль байт на диске пока не сохранил.

### Быстрый старт

```bash
# Записать
echo "кошка мяукает" | python -m keneticmemory write /tmp/test

# Прочитать всё
python -m keneticmemory read /tmp/test

# Живое чтение (ждёт новые строки)
python -m keneticmemory tail /tmp/test

# Статус
python -m keneticmemory status /tmp/test
```

### Python API

```python
from keneticmemory.core.memory import KenMemory

mem = KenMemory("/tmp/test")
mem.write("кошка мяукает")
mem.write_batch(["собака лает", "корова мычит"])

for line in mem.read_all():
    print(line.decode())

for line in mem.read_live():
    print(line.decode())

mem.close()
```

### Бенчмарк (100K строк)

| Метод | Запись | Чтение | RAM |
|-------|--------|--------|-----|
| **KeneticMemory batch** | 96мс | **50мс** | 514 KB |
| KeneticMemory построчно | 263мс | 50мс | 514 KB |
| Обычный файл | 30мс | 28мс | 26 KB |
| JSON dict | 108мс | 131мс | 10 MB |
| SQLite | 121мс | 80мс | 5 MB |

### Зачем KeneticMemory?

- ✅ **Live pipe** — reader видит данные сразу, без ожидания
- ✅ **Multi-process** — общая память, без блокировок
- ✅ **Восстановление** — WAL-журнал переживает перезапуск
- ✅ **Мало RAM** — 514 KB для 1M строк (mmap ленивая загрузка)
- ✅ **Memory fabric** — матрицы int4/int8/float16 для когнитивных систем

### Архитектура

```
Writer (блокнот) ──► Shared Memory (mmap) ──► Reader (SSA)
                          │
                     WAL-журнал (batched fsync каждые 100)
                          │
                     Диск (тихо, фоном)
```

### Файлы

```
keneticmemory/
├── core/
│   ├── memory.py        # KenMemory — главный вход
│   ├── mmap_store.py    # mmap общая память + batch + event signal
│   ├── wal_journal.py   # Write-ahead log (batched fsync каждые 100)
│   └── fabric.py        # Связанные матрицы (int4/int8/float16)
├── io/
│   ├── writer.py        # CLI writer (batch режим)
│   └── reader.py        # CLI reader (live pipe)
├── tests/
│   ├── test_ken.py      # 8 unit тестов
│   ├── bench_speed.py   # Бенчмарк скорости
│   └── bench_memory.py  # Бенчмарк RAM vs Диск
├── __main__.py           # CLI: write/read/tail/status/fabric/compact/clear
├── LICENSE               # Apache-2.0
└── README.md
```

### Тесты

```bash
python -m pytest keneticmemory/tests/test_ken.py -v          # 8 passed
python -m keneticmemory.tests.bench_speed 100000             # Бенчмарк скорости
python -m keneticmemory.tests.bench_memory                   # RAM vs Диск
```

### Лицензия

Business Source License 1.1 — Copyright 2025 Kanan Musaev Yagub oqli

- **Бесплатно**: тестирование, обучение, до 100 запросов/день
- **Платно**: продакшен, бизнес, SaaS, коммерческие продукты
- **Через 4 года**: станет Apache 2.0 (бесплатно для всех)
