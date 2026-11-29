import http.client
import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from server import ShortenerHTTPServer


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.server = ShortenerHTTPServer(("127.0.0.1", 0))
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def request(
        self, method, path, body=None, content_type=None, extra_headers=None
    ):
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_port, timeout=2
        )
        headers = {}
        if content_type is not None:
            headers["Content-Type"] = content_type
        if extra_headers is not None:
            headers.update(extra_headers)
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        result = response.status, response.getheaders(), response.read()
        connection.close()
        return result

    def test_home_page_displays_url_form(self):
        status, headers, body = self.request("GET", "/")

        self.assertEqual(status, 200)
        self.assertIn("text/html", dict(headers)["Content-Type"])
        self.assertIn(b'<form action="/shorten" method="post">', body)
        self.assertIn(b'name="url"', body)

    def test_all_html_pages_display_the_global_navigation_menu(self):
        for path in ("/", "/table", "/linear", "/linear/table"):
            with self.subTest(path=path):
                status, _, body = self.request("GET", path)
                page = body.decode("utf-8")

                self.assertEqual(status, 200)
                self.assertIn('href="/">기본 홈</a>', page)
                self.assertIn(
                    'href="/table">기본 해시 테이블</a>', page
                )
                self.assertIn(
                    'href="/linear">선형 탐지 홈</a>', page
                )
                self.assertIn(
                    'href="/linear/table">선형 탐지 테이블</a>', page
                )

        linear_status, _, linear_body = self.request("GET", "/linear")
        self.assertEqual(linear_status, 200)
        self.assertIn(b'<form action="/linear/shorten" method="post">', linear_body)

    def test_json_shorten_returns_contract_and_redirects(self):
        url = "https://example.com/path?query=value#section"
        status, headers, body = self.request(
            "POST",
            "/shorten",
            json.dumps({"url": url}),
            "application/json",
        )

        self.assertEqual(status, 201)
        self.assertIn("application/json", dict(headers)["Content-Type"])
        result = json.loads(body)
        self.assertEqual(result["code"], "0")
        self.assertEqual(
            result["short_url"],
            f"http://127.0.0.1:{self.server.server_port}/0",
        )

        redirect_status, redirect_headers, _ = self.request("GET", "/0")
        self.assertEqual(redirect_status, 302)
        self.assertEqual(dict(redirect_headers)["Location"], url)

    def test_forwarded_host_precedes_host_for_html_and_json_urls(self):
        proxy_headers = {
            "Host": "service.internal:8000",
            "X-Forwarded-Host": "short.example.test",
            "X-Forwarded-Proto": "https",
        }
        form_status, _, form_body = self.request(
            "POST",
            "/shorten",
            "url=https%3A%2F%2Fexample.com%2F",
            "application/x-www-form-urlencoded",
            proxy_headers,
        )
        self.assertEqual(form_status, 201)
        self.assertIn(b"https://short.example.test/0", form_body)

        json_status, _, json_body = self.request(
            "POST",
            "/shorten",
            json.dumps({"url": "https://example.org/"}),
            "application/json",
            proxy_headers,
        )
        self.assertEqual(json_status, 201)
        self.assertEqual(
            json.loads(json_body)["short_url"],
            "https://short.example.test/1",
        )

    def test_form_shorten_displays_a_clickable_result(self):
        status, _, body = self.request(
            "POST",
            "/shorten",
            "url=https%3A%2F%2Fexample.com%2F",
            "application/x-www-form-urlencoded",
        )

        self.assertEqual(status, 201)
        self.assertIn(b"Short URL created", body)
        self.assertIn(
            f"http://127.0.0.1:{self.server.server_port}/0".encode(),
            body,
        )
        self.assertIn(b'href="/0"', body)

    def test_invalid_json_and_unknown_routes_return_client_errors(self):
        status, _, body = self.request(
            "POST", "/shorten", "{", "application/json"
        )
        self.assertEqual(status, 400)
        self.assertIn(b'"error"', body)

        status, _, body = self.request("GET", "/missing")
        self.assertEqual(status, 404)
        self.assertIn(b'"error"', body)

    def test_table_shows_chain_nodes_and_horner_calculation(self):
        self.request(
            "POST",
            "/shorten",
            "url=https%3A%2F%2Fexample.com%2F",
            "application/x-www-form-urlencoded",
        )

        status, _, body = self.request("GET", "/table")

        self.assertEqual(status, 200)
        self.assertIn(b"Bucket 0", body)
        self.assertIn(b"URL key:", body)
        self.assertIn(b"Short code:", body)
        self.assertIn(b"Short link:", body)
        self.assertIn(b"Horner hash calculation", body)
        self.assertIn(b"31", body)

    def test_linear_shortener_is_separate_and_uses_linear_redirects(self):
        default_status, _, default_body = self.request(
            "POST",
            "/shorten",
            "url=https%3A%2F%2Fexample.com%2Fdefault",
            "application/x-www-form-urlencoded",
        )
        linear_status, _, linear_body = self.request(
            "POST",
            "/linear/shorten",
            "url=https%3A%2F%2Fexample.com%2Flinear",
            "application/x-www-form-urlencoded",
        )

        self.assertEqual(default_status, 201)
        self.assertEqual(linear_status, 201)
        self.assertIn(b'href="/0"', default_body)
        self.assertIn(b'href="/linear/s/0"', linear_body)
        self.assertIn(
            f"http://127.0.0.1:{self.server.server_port}/linear/s/0".encode(),
            linear_body,
        )

        default_redirect_status, default_headers, _ = self.request("GET", "/0")
        linear_redirect_status, linear_headers, _ = self.request(
            "GET", "/linear/s/0"
        )
        self.assertEqual(default_redirect_status, 302)
        self.assertEqual(linear_redirect_status, 302)
        self.assertEqual(
            dict(default_headers)["Location"], "https://example.com/default"
        )
        self.assertEqual(
            dict(linear_headers)["Location"], "https://example.com/linear"
        )

    def test_linear_table_shows_buckets_probe_path_and_horner_steps(self):
        for suffix in ("a", "i"):
            self.request(
                "POST",
                "/linear/shorten",
                f"url=https%3A%2F%2Fexample.com%2F{suffix}",
                "application/x-www-form-urlencoded",
            )

        status, _, body = self.request("GET", "/linear/table")
        page = body.decode("utf-8")

        self.assertEqual(status, 200)
        for bucket_index in range(8):
            self.assertIn(f"<h2>Bucket {bucket_index}</h2>", page)
        self.assertIn("Short link:", page)
        self.assertIn('href="/linear/s/0"', page)
        self.assertIn('href="/linear/s/1"', page)
        self.assertIn(
            "원래 칸 0 → 0 사용 중 → 1에 저장", page
        )
        self.assertIn("Horner hash calculation", page)
        self.assertIn("(31", page)

    def test_invalid_linear_submission_shows_linear_retry_link(self):
        status, _, body = self.request(
            "POST",
            "/linear/shorten",
            "url=not-a-url",
            "application/x-www-form-urlencoded",
        )

        self.assertEqual(status, 400)
        self.assertIn(b'href="/linear">Try again</a>', body)
        self.assertIn(b'href="/linear/table"', body)
        self.assertIn('href="/linear">선형 탐지 홈</a>', body.decode("utf-8"))

    def test_unsupported_method_returns_method_not_allowed(self):
        status, _, body = self.request("PUT", "/")

        self.assertEqual(status, 405)
        self.assertIn(b'"error"', body)


if __name__ == "__main__":
    unittest.main()
