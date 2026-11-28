import unittest

from src.shortener import Shortener


TABLE_TYPES = ("chaining", "linear")


def make_shortener(table_type):
    return Shortener(table_type=table_type)


class ShortenerTests(unittest.TestCase):
    def test_first_code_is_zero_and_new_urls_receive_sequential_codes(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)

                self.assertEqual(shortener.shorten("https://example.com/0"), "0")
                self.assertEqual(shortener.shorten("https://example.com/1"), "1")
                self.assertEqual(shortener.shorten("https://example.com/2"), "2")

    def test_same_url_reuses_code_without_consuming_another_code(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                original_url = "https://example.com/path"

                first_code = shortener.shorten(original_url)
                self.assertEqual(shortener.shorten(original_url), first_code)
                self.assertEqual(shortener.shorten("https://other.example/"), "1")
                self.assertEqual(shortener.expand(first_code), original_url)

    def test_hash_colliding_urls_receive_distinct_codes(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                yonsei = "https://yonsei.ac.kr"
                google = "https://google.com"

                yonsei_code = shortener.shorten(yonsei)
                google_code = shortener.shorten(google)

                self.assertNotEqual(yonsei_code, google_code)
                self.assertEqual(shortener.expand(yonsei_code), yonsei)
                self.assertEqual(shortener.expand(google_code), google)

    def test_many_urls_receive_unique_codes_and_expand_after_resize(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                urls = [f"https://example.com/item/{index}" for index in range(100)]
                codes = [shortener.shorten(url) for url in urls]

                self.assertEqual(len(set(codes)), len(codes))
                for url, code in zip(urls, codes):
                    with self.subTest(url=url):
                        self.assertEqual(shortener.expand(code), url)

    def test_invalid_url_does_not_store_or_consume_a_code(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                with self.assertRaises(ValueError):
                    shortener.shorten("ftp://example.com")

                self.assertEqual(shortener.shorten("https://example.com"), "0")

    def test_invalid_url_after_valid_url_does_not_consume_a_code(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                self.assertEqual(shortener.shorten("https://first.example"), "0")

                with self.assertRaises(ValueError):
                    shortener.shorten("http://user:password@example.com")

                self.assertEqual(shortener.shorten("https://second.example"), "1")

    def test_non_string_url_raises_type_error(self):
        for table_type in TABLE_TYPES:
            for url in (None, 42, True):
                with self.subTest(table_type=table_type, url=url):
                    with self.assertRaises(TypeError):
                        make_shortener(table_type).shorten(url)

    def test_invalid_urls_raise_value_error(self):
        invalid_urls = (
            "",
            "x" * 2049,
            "ftp://example.com",
            "http:///missing-host",
            "https://example.com/has space",
            "https://example.com/\npath",
            "http://user:password@example.com",
            "http://example.com:not-a-port/",
            "http://example.com:0/",
            "http://example.com:65536/",
        )

        for table_type in TABLE_TYPES:
            for url in invalid_urls:
                with self.subTest(table_type=table_type, url=url):
                    with self.assertRaises(ValueError):
                        make_shortener(table_type).shorten(url)

    def test_http_and_https_urls_are_valid_and_distinct(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)

                http_code = shortener.shorten("http://example.com")
                https_code = shortener.shorten("https://example.com")

                self.assertNotEqual(http_code, https_code)
                self.assertEqual(shortener.expand(http_code), "http://example.com")
                self.assertEqual(shortener.expand(https_code), "https://example.com")

    def test_url_is_preserved_exactly_including_case_path_query_and_fragment(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                url = "https://Example.COM/Path?Query=VaLuE#Fragment"

                code = shortener.shorten(url)

                self.assertEqual(shortener.expand(code), url)

    def test_different_url_strings_are_not_normalized(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                urls = (
                    "https://example.com/path",
                    "https://example.com/Path",
                    "https://example.com/path?query=1",
                    "https://example.com/path#fragment",
                    "https://EXAMPLE.com/path",
                )

                codes = [shortener.shorten(url) for url in urls]

                self.assertEqual(len(set(codes)), len(urls))
                for url, code in zip(urls, codes):
                    self.assertEqual(shortener.expand(code), url)

    def test_unknown_and_empty_codes_raise_key_error(self):
        for table_type in TABLE_TYPES:
            shortener = make_shortener(table_type)
            for code in ("unknown", "", "!"):
                with self.subTest(table_type=table_type, code=code):
                    with self.assertRaises(KeyError):
                        shortener.expand(code)


if __name__ == "__main__":
    unittest.main()
