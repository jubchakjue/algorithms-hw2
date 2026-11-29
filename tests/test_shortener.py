import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hash_table import HashTable
from linear_probing_hash_table import LinearProbingHashTable
from shortener import Shortener


class ShortenerTests(unittest.TestCase):
    table_factory = HashTable

    def setUp(self):
        self.shortener = Shortener(table_factory=self.table_factory)

    def test_first_code_is_zero(self):
        self.assertEqual(self.shortener.shorten("https://example.com"), "0")

    def test_shortening_same_url_returns_existing_code(self):
        url = "https://example.com/path?query=value#section"

        first_code = self.shortener.shorten(url)

        self.assertEqual(self.shortener.shorten(url), first_code)

    def test_different_url_strings_receive_different_codes(self):
        first_url = "https://example.com"
        second_url = "https://example.com/"

        self.assertNotEqual(
            self.shortener.shorten(first_url),
            self.shortener.shorten(second_url),
        )

    def test_expand_unknown_code_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.shortener.expand("unknown")

    def test_accepts_http_and_https_urls_with_components(self):
        urls = (
            "http://example.com/path?query=value#section",
            "https://example.com/path?query=value#section",
        )

        for url in urls:
            with self.subTest(url=url):
                code = self.shortener.shorten(url)
                self.assertEqual(self.shortener.expand(code), url)

    def test_both_indexes_use_the_configured_table_factory(self):
        self.assertIsInstance(self.shortener._url_to_code, self.table_factory)
        self.assertIsInstance(self.shortener._code_to_url, self.table_factory)

    def test_rejects_empty_url_or_invalid_scheme_or_missing_host(self):
        urls = ("", "ftp://example.com", "http:///path", "https://")

        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    self.shortener.shorten(url)

    def test_rejects_leading_or_trailing_whitespace(self):
        urls = (" https://example.com", "https://example.com ")

        for url in urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    self.shortener.shorten(url)

    def test_rejects_whitespace_inside_url(self):
        with self.assertRaises(ValueError):
            self.shortener.shorten("https://example.com/a b")

    def test_rejects_url_longer_than_2048_characters(self):
        url = "https://example.com/" + "a" * (2049 - len("https://example.com/"))

        with self.assertRaises(ValueError):
            self.shortener.shorten(url)

    def test_accepts_url_exactly_2048_characters(self):
        prefix = "https://example.com/"
        url = prefix + "a" * (2048 - len(prefix))

        code = self.shortener.shorten(url)

        self.assertEqual(self.shortener.expand(code), url)


class LinearProbingShortenerTests(ShortenerTests):
    table_factory = LinearProbingHashTable


if __name__ == "__main__":
    unittest.main()
