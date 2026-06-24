"""Bloom filter for URL deduplication using __slots__ for memory optimization."""

from __future__ import annotations

import hashlib
import math
from typing import Optional


class BloomFilter:
    """Space-efficient probabilistic data structure for membership testing.

    Uses multiple hash functions on a bit array. False positives are possible,
    false negatives are not.

    Args:
        expected_items: Expected number of items to store.
        fp_rate: Desired false-positive rate (default 0.1%).
    """

    __slots__ = ("_size", "_hash_count", "_bit_array", "_count")

    def __init__(self, expected_items: int = 1_000_000, fp_rate: float = 0.001) -> None:
        if expected_items <= 0:
            raise ValueError("expected_items must be positive")
        if not (0.0 < fp_rate < 1.0):
            raise ValueError("fp_rate must be between 0 and 1")

        self._size = self._optimal_size(expected_items, fp_rate)
        self._hash_count = self._optimal_hash_count(self._size, expected_items)
        self._bit_array = bytearray(math.ceil(self._size / 8))
        self._count = 0

    @staticmethod
    def _optimal_size(n: int, p: float) -> int:
        """Calculate optimal bit array size."""
        return int(-n * math.log(p) / (math.log(2) ** 2))

    @staticmethod
    def _optimal_hash_count(m: int, n: int) -> int:
        """Calculate optimal number of hash functions."""
        return max(1, int((m / n) * math.log(2)))

    def _hashes(self, item: str) -> list[int]:
        """Generate *k* hash positions for *item* using double hashing."""
        h1 = int.from_bytes(hashlib.md5(item.encode()).digest()[:8], "big")
        h2 = int.from_bytes(hashlib.sha256(item.encode()).digest()[:8], "big")
        return [(h1 + i * h2) % self._size for i in range(self._hash_count)]

    def add(self, item: str) -> bool:
        """Add item to the filter. Returns True if already likely present."""
        already = True
        for pos in self._hashes(item):
            byte_idx, bit_idx = divmod(pos, 8)
            if not (self._bit_array[byte_idx] & (1 << bit_idx)):
                self._bit_array[byte_idx] |= 1 << bit_idx
                already = False
        if not already:
            self._count += 1
        return already

    def __contains__(self, item: str) -> bool:
        """Check if item is *possibly* in the set."""
        return all(
            self._bit_array[divmod(pos, 8)[0]] & (1 << divmod(pos, 8)[1])
            for pos in self._hashes(item)
        )

    def __len__(self) -> int:
        return self._count

    @property
    def size_bits(self) -> int:
        """Return the size of the bit array in bits."""
        return self._size

    def __repr__(self) -> str:
        return (
            f"BloomFilter(size={self._size}, hash_count={self._hash_count}, "
            f"count={self._count})"
        )
