import http.client
from http.server import HTTPServer
import threading
import unittest
from urllib.parse import urlencode

from src.server import make_handler
from src.shortener import Shortener


class ShortenerServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shortener = Shortener(capacity=8, max_load=None)
        cls.server = HTTPServer(("127.0.0.1", 0), make_handler(cls.shortener))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        result = response.status, response.getheaders(), response.read().decode("utf-8")
        connection.close()
        return result

    def test_home_displays_url_form(self):
        status, _, body = self.request("GET", "/")

        self.assertEqual(status, 200)
        self.assertIn('action="/" method="post"', body)
        self.assertIn('name="url"', body)

    def test_shorten_displays_link_and_short_path_redirects(self):
        destination = "https://example.com/a?b=c"
        code = self.shortener.shorten(destination)
        status, _, body = self.request(
            "POST",
            "/",
            body=urlencode({"url": destination}),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

        self.assertEqual(status, 200)
        self.assertIn("http://127.0.0.1:", body)
        self.assertIn(f"/s/{code}", body)
        status, headers, _ = self.request("GET", f"/s/{code}")

        self.assertEqual(status, 302)
        self.assertEqual(dict(headers)["Location"], destination)

    def test_short_links_use_forwarded_host_and_protocol(self):
        status, _, body = self.request(
            "POST",
            "/",
            body=urlencode({"url": "https://forwarded.example/path"}),
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Host": "internal:8000",
                "X-Forwarded-Host": "short.example, proxy.internal",
                "X-Forwarded-Proto": "https, http",
            },
        )

        self.assertEqual(status, 200)
        self.assertIn("https://short.example/s/", body)
        self.assertNotIn("internal:8000", body)

        status, _, body = self.request(
            "GET",
            "/table",
            headers={
                "Host": "internal:8000",
                "X-Forwarded-Host": "short.example",
                "X-Forwarded-Proto": "https",
            },
        )
        self.assertEqual(status, 200)
        self.assertIn("https://short.example/s/", body)

    def test_table_shows_chained_nodes_and_expandable_horner_steps(self):
        self.shortener.shorten("https://google.com")
        self.shortener.shorten("https://yonsei.ac.kr")

        status, _, body = self.request("GET", "/table")

        self.assertEqual(status, 200)
        self.assertIn("https://google.com", body)
        self.assertIn("https://yonsei.ac.kr", body)
        self.assertIn("→", body)
        self.assertIn("<details>", body)
        self.assertIn("호너 해시 계산 과정", body)
        self.assertIn("문자 코드", body)

    def test_invalid_urls_and_unknown_codes_return_errors(self):
        status, _, body = self.request(
            "POST",
            "/",
            body=urlencode({"url": "javascript:alert(1)"}),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

        self.assertEqual(status, 400)
        self.assertIn("HTTP or HTTPS", body)
        self.assertEqual(self.request("GET", "/s/missing")[0], 404)


if __name__ == "__main__":
    unittest.main()
