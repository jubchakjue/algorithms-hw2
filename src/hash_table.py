"""A string-keyed hash table using separate chaining."""

from __future__ import annotations

import math
from typing import Any


_HASH_MULTIPLIER = 31


def _horner_index(key: str, bucket_count: int) -> int:
    if not isinstance(key, str):
        raise TypeError("hash table keys must be strings")

    value = 0
    for character in key:
        value = (value * _HASH_MULTIPLIER + ord(character)) % bucket_count
    return value


class _Entry:
    """A node in a bucket's singly linked chain."""

    def __init__(
        self, key: str, value: Any, next_entry: _Entry | None = None
    ) -> None:
        self.key = key
        self.value = value
        self.next = next_entry


class HashTable:
    """A small hash table with Horner hashing and separate chaining."""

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
        self.buckets: list[_Entry | None] = [None] * bucket_count
        self._size = 0

    def __getitem__(self, key: str) -> Any:
        index = self._bucket_index(key)
        entry = self.buckets[index]
        while entry is not None:
            if entry.key == key:
                return entry.value
            entry = entry.next
        raise KeyError(key)

    def __contains__(self, key: object) -> bool:
        if not isinstance(key, str):
            return False
        index = self._bucket_index(key)
        entry = self.buckets[index]
        while entry is not None:
            if entry.key == key:
                return True
            entry = entry.next
        return False

    def __len__(self) -> int:
        return self._size

    def __setitem__(self, key: str, value: Any) -> None:
        index = self._bucket_index(key)
        entry = self.buckets[index]
        while entry is not None:
            if entry.key == key:
                entry.value = value
                return
            entry = entry.next

        self.buckets[index] = _Entry(key, value, self.buckets[index])
        self._size += 1
        while (
            self._max_load is not None
            and self._size > len(self.buckets) * self._max_load
        ):
            self._resize()

    def _bucket_index(self, key: str) -> int:
        return _horner_index(key, len(self.buckets))

    def _resize(self) -> None:
        old_buckets = self.buckets
        self.buckets = [None] * (len(old_buckets) * 2)

        for head in old_buckets:
            entry = head
            while entry is not None:
                next_entry = entry.next
                index = self._bucket_index(entry.key)
                entry.next = self.buckets[index]
                self.buckets[index] = entry
                entry = next_entry
