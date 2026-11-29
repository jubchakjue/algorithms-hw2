import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hash_table import HashTable
from linear_probing_hash_table import LinearProbingHashTable


class HashTableContractTests:
    table_class = HashTable

    def test_lookup_in_empty_table_raises_key_error(self):
        table = self.table_class()

        with self.assertRaises(KeyError):
            _ = table["missing"]

    def test_setting_existing_key_updates_its_value(self):
        table = self.table_class()
        table["key"] = "first value"
        table["key"] = "updated value"

        self.assertEqual(table["key"], "updated value")

    def test_membership_and_length_track_distinct_keys(self):
        table = self.table_class()

        self.assertEqual(len(table), 0)
        self.assertNotIn("key", table)
        table["key"] = None
        self.assertIn("key", table)
        self.assertEqual(table["key"], None)
        self.assertEqual(len(table), 1)
        table["key"] = "updated"
        self.assertEqual(len(table), 1)

    def test_distinct_keys_can_collide(self):
        table = self.table_class()
        table["a"] = 1
        table["i"] = 2

        self.assertEqual(table["a"], 1)
        self.assertEqual(table["i"], 2)

    def test_collision_does_not_hide_either_value(self):
        table = self.table_class()
        table["a"] = "first"
        table["i"] = "second"

        self.assertEqual(table["i"], "second")
        self.assertEqual(table["a"], "first")

    def test_resize_preserves_lookups_before_and_after_growth(self):
        table = self.table_class()
        self.assertIsInstance(table.buckets, list)
        self.assertEqual(len(table.buckets), 8)

        entries = [(f"key-{index}", index) for index in range(6)]
        for key, value in entries:
            table[key] = value
        self.assertEqual(len(table.buckets), 8)
        for key, value in entries:
            self.assertEqual(table[key], value)

        entries.append(("key-6", 6))
        table["key-6"] = 6
        self.assertEqual(len(table.buckets), 16)
        for key, value in entries:
            with self.subTest(key=key):
                self.assertEqual(table[key], value)

class HashTableTests(HashTableContractTests, unittest.TestCase):
    table_class = HashTable

    def test_none_max_load_allows_ten_keys_without_resizing(self):
        table = HashTable(bucket_count=2, max_load=None)
        for index in range(10):
            table[f"key-{index}"] = index

        self.assertEqual(len(table.buckets), 2)
        for index in range(10):
            with self.subTest(index=index):
                self.assertEqual(table[f"key-{index}"], index)


class LinearProbingHashTableTests(HashTableContractTests, unittest.TestCase):
    table_class = LinearProbingHashTable

    def test_probe_wraps_from_last_bucket_to_zero(self):
        table = LinearProbingHashTable(bucket_count=5, max_load=None)
        table["1"] = "last bucket"
        table["6"] = "wrapped to zero"

        self.assertEqual(table._bucket_index("1"), 4)
        self.assertEqual(table._bucket_index("6"), 4)
        self.assertEqual(table.buckets[4].key, "1")
        self.assertEqual(table.buckets[0].key, "6")
        self.assertEqual(table["6"], "wrapped to zero")

    def test_full_table_raises_overflow_error_and_updates_existing_key(self):
        table = LinearProbingHashTable(bucket_count=2, max_load=None)
        table["first"] = 1
        table["second"] = 2
        table["first"] = 3

        self.assertEqual(len(table), 2)
        self.assertEqual(table["first"], 3)
        with self.assertRaises(OverflowError):
            table["third"] = 4

    def test_missing_key_in_full_table_raises_key_error(self):
        table = LinearProbingHashTable(bucket_count=2, max_load=None)
        table["first"] = 1
        table["second"] = 2

        with self.assertRaises(KeyError):
            _ = table["missing"]


if __name__ == "__main__":
    unittest.main()
