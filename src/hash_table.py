"""A string-keyed hash table using separate chaining."""

from __future__ import annotations

from typing import Any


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
    _MAX_LOAD_NUMERATOR = 3
    _MAX_LOAD_DENOMINATOR = 4
    _HASH_MULTIPLIER = 31

    def __init__(self) -> None:
        self.buckets: list[_Entry | None] = [
            None
        ] * self._INITIAL_BUCKET_COUNT
        self._size = 0

    def __getitem__(self, key: str) -> Any:
        index = self._bucket_index(key)
        entry = self.buckets[index]
        while entry is not None:
            if entry.key == key:
                return entry.value
            entry = entry.next
        raise KeyError(key)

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
        if (
            self._size * self._MAX_LOAD_DENOMINATOR
            > len(self.buckets) * self._MAX_LOAD_NUMERATOR
        ):
            self._resize()

    def _bucket_index(self, key: str) -> int:
        if not isinstance(key, str):
            raise TypeError("hash table keys must be strings")

        hash_value = 0
        bucket_count = len(self.buckets)
        for character in key:
            hash_value = (
                hash_value * self._HASH_MULTIPLIER + ord(character)
            ) % bucket_count
        return hash_value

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
