"""Numeric memory fabric: linked matrices, not one giant matrix.

Architecture:
    E_symbolic  — words/symbols       (N × 32, int4)
    E_visual    — visual patterns     (M × 64, int8)
    E_auditory  — sounds              (K × 64, int8)
    E_affective — emotions/valuations (L × 16, float16)

    Relations between them:
    R_symbolic_visual   = sparse mapping
    R_causal            = arbitrary pairs
    R_temporal          = sequences

This allows:
    - Different precision per modality (int4 for most, float16 for critical)
    - Cross-modal scoring: score(i, j) = E_i^T R_k E_j
    - Sparse storage: only strong/confirmed links
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Iterable


@dataclass
class MemoryFabric:
    """Multi-modal sparse relational memory.

    Each modality has its own embedding matrix with appropriate precision.
    Relations between modalities are sparse and typed.
    """

    # Symbolic: 32-dim vectors, quantized to int4 (4 bits per dim)
    symbolic_vocab: int = 10_000
    symbolic_dim: int = 32
    symbolic_data: bytearray = field(init=False, repr=False)

    # Visual: 64-dim vectors, int8
    visual_vocab: int = 5_000
    visual_dim: int = 64
    visual_data: bytearray = field(init=False, repr=False)

    # Affective (emotions/values): 16-dim vectors, float16
    affective_vocab: int = 1_000
    affective_dim: int = 16
    affective_data: bytearray = field(init=False, repr=False)

    # Sparse relations: (source_modality, source_id, target_modality, target_id, weight)
    relations: list[tuple[str, int, str, int, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        # Allocate memory for each modality
        # int4: 4 bits per dim → (dim + 1) // 2 bytes per vector
        sym_bytes = self.symbolic_vocab * ((self.symbolic_dim + 1) // 2)
        self.symbolic_data = bytearray(sym_bytes)

        # int8: 1 byte per dim
        vis_bytes = self.visual_vocab * self.visual_dim
        self.visual_data = bytearray(vis_bytes)

        # float16: 2 bytes per dim
        aff_bytes = self.affective_vocab * self.affective_dim * 2
        self.affective_data = bytearray(aff_bytes)

    def set_symbolic(self, idx: int, values: list[int]) -> None:
        """Store int4 vector (values 0-15)."""
        offset = idx * ((self.symbolic_dim + 1) // 2)
        for i in range(0, len(values), 2):
            hi = values[i] & 0xF
            lo = values[i + 1] & 0xF if i + 1 < len(values) else 0
            self.symbolic_data[offset + i // 2] = (hi << 4) | lo

    def get_symbolic(self, idx: int) -> list[int]:
        """Retrieve int4 vector."""
        offset = idx * ((self.symbolic_dim + 1) // 2)
        result = []
        for i in range(self.symbolic_dim):
            byte = self.symbolic_data[offset + i // 2]
            if i % 2 == 0:
                result.append((byte >> 4) & 0xF)
            else:
                result.append(byte & 0xF)
        return result

    def set_visual(self, idx: int, values: list[int]) -> None:
        """Store int8 vector (values 0-255)."""
        offset = idx * self.visual_dim
        for i, v in enumerate(values[: self.visual_dim]):
            self.visual_data[offset + i] = v & 0xFF

    def get_visual(self, idx: int) -> list[int]:
        return list(self.visual_data[idx * self.visual_dim : (idx + 1) * self.visual_dim])

    def set_affective(self, idx: int, values: list[float]) -> None:
        """Store float16 vector."""
        offset = idx * self.affective_dim * 2
        for i, v in enumerate(values[: self.affective_dim]):
            packed = struct.pack("<e", v)  # float16 little-endian
            self.affective_data[offset + i * 2 : offset + i * 2 + 2] = packed

    def get_affective(self, idx: int) -> list[float]:
        offset = idx * self.affective_dim * 2
        result = []
        for i in range(self.affective_dim):
            packed = bytes(self.affective_data[offset + i * 2 : offset + i * 2 + 2])
            result.append(struct.unpack("<e", packed)[0])
        return result

    def add_relation(
        self,
        src_modality: str,
        src_id: int,
        tgt_modality: str,
        tgt_id: int,
        weight: float,
    ) -> None:
        """Add a sparse relation between two embeddings."""
        self.relations.append((src_modality, src_id, tgt_modality, tgt_id, weight))

    def related_to(self, modality: str, idx: int) -> list[tuple[str, int, float]]:
        """Find all targets related to given (modality, idx)."""
        return [
            (tgt_mod, tgt_id, w)
            for src_mod, src_id, tgt_mod, tgt_id, w in self.relations
            if src_mod == modality and src_id == idx
        ]

    def memory_bytes(self) -> int:
        """Total RAM footprint."""
        return len(self.symbolic_data) + len(self.visual_data) + len(self.affective_data)

    def memory_human(self) -> str:
        b = self.memory_bytes()
        if b < 1024:
            return f"{b} B"
        if b < 1024 * 1024:
            return f"{b / 1024:.1f} KB"
        return f"{b / (1024 * 1024):.1f} MB"
