"""A string-keyed hash table using linear probing."""

from __future__ import annotations

import math
from typing import Any

from hash_table import _horner_index


class _Slot:
    """A key/value pair stored in one open-addressed bucket."""

    def __init__(self, key: str, value: Any) -> None:
        self.key = key
        self.value = value


class LinearProbingHashTable:
    """A Horner-hashed table that resolves collisions by linear probing."""

    _INITIAL_BUCKET_COUNT = 8
    _DEFAULT_MAX_LOAD = 0.75

    def __init__(
        self,
        bucket_count: int = _INITIAL_BUCKET_COUNT,
        max_load: float | None = _DEFAULT_MAX_LOAD,
    ) -> None:
        """Create a table; ``max_load=None`` disables bucket resizing."""
        if isinstance(bucket_count, bool) or not isinstance(bucket_count, int):
            raise TypeError("bucket_count must be an integer")
        if bucket_count <= 0:
            raise ValueError("bucket_count must be positive")
        if max_load is not None:
            if isinstance(max_load, bool) or not isinstance(max_load, (int, float)):
                raise TypeError("max_load must be a positive number or None")
            if max_load <= 0 or (
                isinstance(max_load, float) and not math.isfinite(max_load)
            ):
                raise ValueError("max_load must be a finite positive number or None")

        self._max_load = max_load
        self.buckets: list[_Slot | None] = [None] * bucket_count
        self._size = 0

    def __getitem__(self, key: str) -> Any:
        index = self._find_index(key)
        if index is None:
            raise KeyError(key)
        slot = self.buckets[index]
        if slot is None:
            raise KeyError(key)
        return slot.value

    def __contains__(self, key: object) -> bool:
        if not isinstance(key, str):
            return False
        return self._find_index(key) is not None

    def __len__(self) -> int:
        return self._size

    def __setitem__(self, key: str, value: Any) -> None:
        index = self._find_index(key)
        if index is not None:
            slot = self.buckets[index]
            if slot is not None:
                slot.value = value
            return

        while (
            self._max_load is not None
            and self._size + 1 > len(self.buckets) * self._max_load
        ):
            self._resize()

        index = self._empty_index(key)
        while index is None and self._max_load is not None:
            self._resize()
            index = self._empty_index(key)
        if index is None:
            raise OverflowError("hash table is full")

        self.buckets[index] = _Slot(key, value)
        self._size += 1

    def _bucket_index(self, key: str) -> int:
        return _horner_index(key, len(self.buckets))

    def _find_index(self, key: str) -> int | None:
        bucket_count = len(self.buckets)
        index = self._bucket_index(key)
        for _ in range(bucket_count):
            slot = self.buckets[index]
            if slot is None:
                return None
            if slot.key == key:
                return index
            index = (index + 1) % bucket_count
        return None

    def _empty_index(self, key: str) -> int | None:
        """Find a free slot, wrapping from the final bucket back to zero."""
        bucket_count = len(self.buckets)
        index = self._bucket_index(key)
        for _ in range(bucket_count):
            if self.buckets[index] is None:
                return index
            index = (index + 1) % bucket_count
        return None

    def _resize(self) -> None:
        """Double the bucket array and reinsert entries at their new indices."""
        old_buckets = self.buckets
        self.buckets = [None] * (len(old_buckets) * 2)
        self._size = 0

        for slot in old_buckets:
            if slot is not None:
                index = self._empty_index(slot.key)
                if index is None:
                    raise OverflowError("unable to rehash table entries")
                self.buckets[index] = slot
                self._size += 1
