"""In-memory URL shortener backed by the project's hash tables."""

import unicodedata
from urllib.parse import urlsplit

from src.base62 import encode
from src.hash_table import ChainingHashTable
from src.linear_probing import LinearProbingTable


class Shortener:
    def __init__(self, table_type="chaining", capacity=8, max_load=0.75):
        if table_type not in ("chaining", "linear"):
            raise ValueError("table_type must be 'chaining' or 'linear'")
        self.table_type = table_type
        table_class = ChainingHashTable if table_type == "chaining" else LinearProbingTable
        self.url_to_code = table_class(capacity, max_load)
        self.code_to_url = table_class(capacity, max_load)
        self._next_code = 0

    @staticmethod
    def _validate_url(url):
        if not isinstance(url, str):
            raise TypeError("url must be a string")
        if not 1 <= len(url) <= 2048:
            raise ValueError("url must contain between 1 and 2048 characters")
        if any(character.isspace() or unicodedata.category(character) == "Cc" for character in url):
            raise ValueError("url must not contain whitespace or control characters")

        try:
            parsed = urlsplit(url)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError as error:
            raise ValueError("url has an invalid authority or port") from error

        if parsed.scheme.lower() not in ("http", "https"):
            raise ValueError("url must use HTTP or HTTPS")
        if not parsed.netloc or not hostname:
            raise ValueError("url must include a host")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("url must not include credentials")
        if port is not None and not 1 <= port <= 65535:
            raise ValueError("url port must be between 1 and 65535")
        if parsed.netloc.endswith(":"):
            raise ValueError("url port must not be empty")

    def shorten(self, url):
        self._validate_url(url)
        if url in self.url_to_code:
            return self.url_to_code.get(url)

        code = encode(self._next_code)
        self.url_to_code.put(url, code)
        self.code_to_url.put(code, url)
        self._next_code += 1
        return code

    def expand(self, code):
        return self.code_to_url.get(code)
