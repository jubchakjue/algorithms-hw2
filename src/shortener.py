"""In-memory URL shortening service."""

from urllib.parse import urlsplit

from base62 import encode
from hash_table import HashTable


class Shortener:
    """Shorten and expand URLs using two custom hash-table indexes."""

    _MAX_URL_LENGTH = 2048

    def __init__(self) -> None:
        self._url_to_code = HashTable()
        self._code_to_url = HashTable()
        self._next_id = 0

    def shorten(self, url: str) -> str:
        """Return the existing or newly assigned code for a valid URL."""
        self._validate_url(url)

        try:
            return self._url_to_code[url]
        except KeyError:
            code = encode(self._next_id)
            self._url_to_code[url] = code
            self._code_to_url[code] = url
            self._next_id += 1
            return code

    def expand(self, code: str) -> str:
        """Return the URL registered for code, or raise KeyError."""
        return self._code_to_url[code]

    @classmethod
    def _validate_url(cls, url: str) -> None:
        if not isinstance(url, str):
            raise ValueError("URL must be a string")
        if len(url) > cls._MAX_URL_LENGTH:
            raise ValueError("URL must not exceed 2048 characters")
        if url != url.strip() or any(character.isspace() for character in url):
            raise ValueError("URL must not contain whitespace")

        try:
            parsed_url = urlsplit(url)
            hostname = parsed_url.hostname
            _ = parsed_url.port
        except ValueError as error:
            raise ValueError("URL must be valid") from error

        if parsed_url.scheme not in ("http", "https") or not hostname:
            raise ValueError("URL must use HTTP or HTTPS and include a host")
