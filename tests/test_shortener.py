import unittest

from src.shortener import Shortener


TABLE_TYPES = ("chaining", "linear")

# sample.mp4: 칸 수 8에서 YONSEI와 GOOGLE은 둘 다 3번 칸으로 충돌한다.
NAVER = "https://naver.com"
YONSEI = "https://yonsei.ac.kr"
GOOGLE = "https://google.com"
GITHUB = "https://github.com"
SAMPLE_URLS = (NAVER, YONSEI, GOOGLE, GITHUB)

MAX_URL_LENGTH = 2048


def make_shortener(table_type):
    return Shortener(table_type=table_type)


def url_of_length(length, prefix="https://example.com/"):
    return prefix + "a" * (length - len(prefix))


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


class ShortenerCodeTests(unittest.TestCase):
    def test_codes_follow_base62_order_and_carry(self):
        # 글자 순서 0-9, a-z, A-Z. 62번째 새 URL부터 두 자리 코드
        expected = {0: "0", 9: "9", 10: "a", 35: "z", 36: "A", 61: "Z", 62: "10", 63: "11"}
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                urls = [f"https://example.com/item/{index}" for index in range(64)]
                codes = [shortener.shorten(url) for url in urls]

                for index, code in expected.items():
                    with self.subTest(index=index):
                        self.assertIsInstance(codes[index], str)
                        self.assertEqual(codes[index], code)
                        self.assertEqual(shortener.expand(code), urls[index])

    def test_codes_depend_on_arrival_order_not_on_the_url(self):
        # 해시값이 같은 두 URL이라도 코드는 들어온 순서(일련번호)로 정해진다
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                yonsei_first = make_shortener(table_type)
                google_first = make_shortener(table_type)
                yonsei_first.shorten(YONSEI)
                yonsei_first.shorten(GOOGLE)
                google_first.shorten(GOOGLE)
                google_first.shorten(YONSEI)

                self.assertEqual(yonsei_first.shorten(YONSEI), "0")
                self.assertEqual(yonsei_first.shorten(GOOGLE), "1")
                self.assertEqual(google_first.shorten(GOOGLE), "0")
                self.assertEqual(google_first.shorten(YONSEI), "1")

    def test_sample_video_urls_round_trip_including_the_collision(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                codes = [shortener.shorten(url) for url in SAMPLE_URLS]

                self.assertEqual(codes, ["0", "1", "2", "3"])
                for url, code in zip(SAMPLE_URLS, codes):
                    with self.subTest(url=url):
                        self.assertEqual(shortener.expand(code), url)
                        self.assertEqual(shortener.shorten(url), code)

    def test_reshortening_after_resize_returns_same_codes(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                urls = [f"https://example.com/item/{index}" for index in range(100)]
                codes = [shortener.shorten(url) for url in urls]

                self.assertEqual([shortener.shorten(url) for url in urls], codes)
                # 다시 줄인 것은 코드를 쓰지 않았으므로 다음 새 코드는 100번째(= "1C")
                self.assertEqual(shortener.shorten("https://example.com/new"), "1C")
                self.assertEqual(shortener.expand("1C"), "https://example.com/new")


class ShortenerUrlBoundaryTests(unittest.TestCase):
    def test_url_length_limit_is_exactly_2048(self):
        at_limit = url_of_length(MAX_URL_LENGTH)
        over_limit = url_of_length(MAX_URL_LENGTH + 1)
        self.assertEqual(len(at_limit), 2048)
        self.assertEqual(len(over_limit), 2049)

        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)

                code = shortener.shorten(at_limit)
                self.assertEqual(shortener.expand(code), at_limit)
                with self.assertRaises(ValueError):
                    shortener.shorten(over_limit)
                self.assertEqual(shortener.shorten("https://next.example"), "1")

    def test_port_boundaries_are_valid(self):
        urls = (
            "http://example.com:1/",
            "http://example.com:80",
            "https://example.com:8080/path",
            "http://example.com:65535/",
        )
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                for url in urls:
                    with self.subTest(url=url):
                        code = shortener.shorten(url)
                        self.assertEqual(shortener.expand(code), url)

    def test_more_invalid_urls_raise_value_error_and_store_nothing(self):
        invalid_urls = (
            " https://example.com",
            "https://example.com ",
            "\thttps://example.com",
            "https://example.com\t",
            "example.com",
            "//example.com",
            "javascript:alert(1)",
            "data:text/html,hello",
            "https://",
            "http://:8080/",
        )
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                for url in invalid_urls:
                    with self.subTest(url=url):
                        with self.assertRaises(ValueError):
                            shortener.shorten(url)

                self.assertEqual(shortener.shorten("https://example.com"), "0")

    def test_trailing_slash_is_not_normalized(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                without_slash = "https://example.com"
                with_slash = "https://example.com/"

                first = shortener.shorten(without_slash)
                second = shortener.shorten(with_slash)

                self.assertNotEqual(first, second)
                self.assertEqual(shortener.expand(first), without_slash)
                self.assertEqual(shortener.expand(second), with_slash)


class ShortenerStateTests(unittest.TestCase):
    def test_shorteners_do_not_share_state(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                first = make_shortener(table_type)
                second = make_shortener(table_type)
                a_url = "https://a.example"
                b_url = "https://b.example"

                self.assertEqual(first.shorten(a_url), "0")
                self.assertEqual(second.shorten(b_url), "0")

                self.assertEqual(first.expand("0"), a_url)
                self.assertEqual(second.expand("0"), b_url)
                self.assertEqual(first.shorten(b_url), "1")  # first는 b를 처음 본다

    def test_codes_must_match_exactly(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                shortener = make_shortener(table_type)
                shortener.shorten("https://example.com")  # 코드 "0"만 발급됨

                for code in ("1", "00", "0 ", " 0", "01"):
                    with self.subTest(code=code):
                        with self.assertRaises(KeyError):
                            shortener.expand(code)


if __name__ == "__main__":
    unittest.main()
