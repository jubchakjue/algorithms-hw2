import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hash_table import HashTable


class HashTableTests(unittest.TestCase):
    def test_lookup_in_empty_table_raises_key_error(self):
        table = HashTable()

        with self.assertRaises(KeyError):
            _ = table["missing"]

    def test_setting_existing_key_updates_its_value(self):
        table = HashTable()
        table["key"] = "first value"
        table["key"] = "updated value"

        self.assertEqual(table["key"], "updated value")

    def test_distinct_keys_can_collide(self):
        table = HashTable()
        table["a"] = 1
        table["i"] = 2

        self.assertEqual(table["a"], 1)
        self.assertEqual(table["i"], 2)

    def test_collision_does_not_hide_either_value(self):
        table = HashTable()
        table["a"] = "first"
        table["i"] = "second"

        self.assertEqual(table["i"], "second")
        self.assertEqual(table["a"], "first")

    def test_resize_preserves_lookups_before_and_after_growth(self):
        table = HashTable()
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

    def test_none_max_load_keeps_the_configured_bucket_count(self):
        table = HashTable(bucket_count=2, max_load=None)
        for index in range(10):
            table[f"key-{index}"] = index

        self.assertEqual(len(table.buckets), 2)
        for index in range(10):
            with self.subTest(index=index):
                self.assertEqual(table[f"key-{index}"], index)


if __name__ == "__main__":
    unittest.main()
