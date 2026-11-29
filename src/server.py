"""HTTP interface for the in-memory URL shortener."""

from __future__ import annotations

import argparse
import html
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import cast
from urllib.parse import parse_qsl, urlsplit

from linear_probing_hash_table import LinearProbingHashTable
from shortener import Shortener


_MAX_REQUEST_BYTES = 16_384


class ShortenerRequestHandler(BaseHTTPRequestHandler):
    """Render the browser UI and serve the JSON API."""

    @property
    def shortener(self) -> Shortener:
        server = cast(ShortenerHTTPServer, self.server)
        return server.shortener

    @property
    def linear_shortener(self) -> Shortener:
        server = cast(ShortenerHTTPServer, self.server)
        return server.linear_shortener

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/":
            self._send_html(HTTPStatus.OK, self._home_page())
        elif path == "/linear":
            self._send_html(HTTPStatus.OK, self._home_page(is_linear=True))
        elif path == "/table":
            self._send_html(HTTPStatus.OK, self._table_page())
        elif path == "/linear/table":
            self._send_html(HTTPStatus.OK, self._linear_table_page())
        elif path.startswith("/linear/s/"):
            code = path.removeprefix("/linear/s/")
            self._send_redirect(self.linear_shortener, code)
        else:
            code = path.removeprefix("/")
            self._send_redirect(self.shortener, code)

    def do_POST(self) -> None:
        path = urlsplit(self.path).path
        is_linear = path == "/linear/shorten"
        if path not in ("/shorten", "/linear/shorten"):
            self._send_json(HTTPStatus.NOT_FOUND, "Not found")
            return

        content_type = self.headers.get_content_type()
        if is_linear and content_type != "application/x-www-form-urlencoded":
            self._send_json(
                HTTPStatus.BAD_REQUEST, "Expected form data for linear shortener"
            )
            return

        try:
            body = self._read_body()
            if content_type == "application/json":
                url = self._url_from_json(body)
                response_format = "json"
            elif content_type == "application/x-www-form-urlencoded":
                url = self._url_from_form(body)
                response_format = "html"
            else:
                self._send_json(
                    HTTPStatus.BAD_REQUEST, "Expected JSON or form data"
                )
                return
            shortener = self.linear_shortener if is_linear else self.shortener
            code = shortener.shorten(url)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
            if content_type == "application/x-www-form-urlencoded":
                self._send_html(
                    HTTPStatus.BAD_REQUEST,
                    self._error_page(str(error), is_linear=is_linear),
                )
            else:
                self._send_json(HTTPStatus.BAD_REQUEST, str(error))
            return

        if response_format == "json":
            short_url = f"{self._browser_origin()}/{code}"
            payload = (
                '{"code":'
                + json.dumps(code)
                + ',"short_url":'
                + json.dumps(short_url)
                + "}"
            )
            self._send_json(HTTPStatus.CREATED, payload, serialized=True)
        else:
            short_path = self._short_path(code, is_linear=is_linear)
            short_url = f"{self._browser_origin()}{short_path}"
            self._send_html(
                HTTPStatus.CREATED,
                self._result_page(
                    url, short_url, code, is_linear=is_linear
                ),
            )

    def _send_redirect(self, shortener: Shortener, code: str) -> None:
        try:
            url = shortener.expand(code)
        except KeyError:
            self._send_json(HTTPStatus.NOT_FOUND, "Unknown short code")
            return
        self.send_response(HTTPStatus.FOUND)
        self.send_header("Location", url)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_error(
        self,
        code: int,
        message: str | None = None,
        explain: str | None = None,
    ) -> None:
        if code == HTTPStatus.NOT_IMPLEMENTED:
            self._send_json(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed")
            return
        super().send_error(code, message, explain)

    def _read_body(self) -> bytes:
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            raise ValueError("Content-Length is required")
        try:
            length = int(length_header)
        except ValueError as error:
            raise ValueError("Content-Length must be an integer") from error
        if length < 0 or length > _MAX_REQUEST_BYTES:
            raise ValueError("Request body size is invalid")

        body = self.rfile.read(length)
        if len(body) != length:
            raise ValueError("Request body is incomplete")
        return body

    @staticmethod
    def _url_from_json(body: bytes) -> str:
        payload = json.loads(body.decode("utf-8"), object_pairs_hook=tuple)
        if not isinstance(payload, tuple):
            raise ValueError("JSON body must be an object")

        url: object = None
        for key, value in payload:
            if key == "url":
                url = value
        if not isinstance(url, str):
            raise ValueError("JSON body must contain a string URL")
        return url

    @staticmethod
    def _url_from_form(body: bytes) -> str:
        fields = parse_qsl(body.decode("utf-8"), keep_blank_values=True)
        for key, value in reversed(fields):
            if key == "url":
                return value
        raise ValueError("Form must contain a URL")

    def _home_page(self, *, is_linear: bool = False) -> str:
        if is_linear:
            title = "Linear probing URL shortener"
            form_action = "/linear/shorten"
            table_path = "/linear/table"
        else:
            title = "URL shortener"
            form_action = "/shorten"
            table_path = "/table"
        return self._page(
            title,
            f"<main><h1>{html.escape(title)}</h1>"
            f'<form action="{form_action}" method="post">'
            '<label for="url">URL</label>'
            '<input id="url" name="url" type="url" maxlength="2048" '
            'placeholder="https://example.com" required>'
            '<button type="submit">Shorten</button>'
            f'</form><p><a href="{table_path}">View hash table</a></p></main>',
        )

    def _result_page(
        self, url: str, short_url: str, code: str, *, is_linear: bool = False
    ) -> str:
        safe_url = html.escape(url)
        safe_short_url = html.escape(short_url, quote=True)
        safe_code = html.escape(code)
        short_path = html.escape(
            self._short_path(code, is_linear=is_linear), quote=True
        )
        home_path = "/linear" if is_linear else "/"
        table_path = "/linear/table" if is_linear else "/table"
        return self._page(
            "Short URL created",
            "<main><h1>Short URL created</h1>"
            f'<p>Original URL: <a href="{safe_url}">{safe_url}</a></p>'
            f'<p>Short URL: <a href="{short_path}">{safe_short_url}</a></p>'
            f'<p>Code: <code>{safe_code}</code></p>'
            f'<p><a href="{home_path}">Shorten another URL</a></p>'
            f'<p><a href="{table_path}">View hash table</a></p></main>',
        )

    def _error_page(self, message: str, *, is_linear: bool = False) -> str:
        safe_message = html.escape(message)
        home_path = "/linear" if is_linear else "/"
        return self._page(
            "Invalid URL",
            "<main><h1>Could not shorten URL</h1>"
            f"<p>{safe_message}</p>"
            f'<p><a href="{home_path}">Try again</a></p></main>',
        )

    def _table_page(self) -> str:
        table = self.shortener._url_to_code
        bucket_count = len(table.buckets)
        bucket_markup: list[str] = []
        item_count = 0

        for bucket_index, head in enumerate(table.buckets):
            chain_markup: list[str] = []
            entry = head
            while entry is not None:
                item_count += 1
                code = entry.value
                short_url = f"{self._browser_origin()}/{code}"
                chain_markup.append(
                    self._node_markup(
                        entry.key,
                        code,
                        short_url,
                        bucket_count,
                        f"/{code}",
                    )
                )
                entry = entry.next

            if chain_markup:
                chain_markup.append('<span class="arrow">→ ∅</span>')
                chain = '<div class="chain">' + "".join(chain_markup) + "</div>"
            else:
                chain = '<span class="empty">empty</span>'
            bucket_markup.append(
                f'<li class="bucket"><h2>Bucket {bucket_index}</h2>'
                f"{chain}</li>"
            )

        body = (
            "<main><h1>Current hash table</h1>"
            f"<p>{item_count} URLs across {bucket_count} buckets</p>"
            '<p><a href="/">Back to URL shortener</a></p>'
            '<ol class="buckets">'
            + "".join(bucket_markup)
            + "</ol></main>"
        )
        return self._page("Current hash table", body)

    def _linear_table_page(self) -> str:
        table = self.linear_shortener._url_to_code
        bucket_count = len(table.buckets)
        bucket_markup: list[str] = []

        for bucket_index, slot in enumerate(table.buckets):
            if slot is None:
                node = '<span class="empty">empty</span>'
            else:
                code = slot.value
                short_path = self._short_path(code, is_linear=True)
                short_url = f"{self._browser_origin()}{short_path}"
                probe_steps = self._linear_probe_steps(
                    table, slot.key, bucket_index
                )
                node = self._node_markup(
                    slot.key,
                    code,
                    short_url,
                    bucket_count,
                    short_path,
                    probe_steps=probe_steps,
                )
            bucket_markup.append(
                f'<li class="bucket"><h2>Bucket {bucket_index}</h2>'
                f"{node}</li>"
            )

        body = (
            "<main><h1>Linear probing hash table</h1>"
            f"<p>{len(table)} URLs across {bucket_count} buckets</p>"
            '<ol class="buckets">'
            + "".join(bucket_markup)
            + "</ol></main>"
        )
        return self._page("Linear probing hash table", body)

    def _node_markup(
        self,
        url: str,
        code: str,
        short_url: str,
        bucket_count: int,
        short_path: str,
        *,
        probe_steps: str | None = None,
    ) -> str:
        safe_url = html.escape(url)
        safe_code = html.escape(code)
        safe_short_url = html.escape(short_url, quote=True)
        safe_short_path = html.escape(short_path, quote=True)
        _, steps = self._horner_steps(url, bucket_count)
        probe_markup = ""
        if probe_steps is not None:
            probe_markup = (
                "<p><strong>Probe path:</strong> "
                f"{html.escape(probe_steps)}</p>"
            )
        return (
            '<article class="node">'
            f"<p><strong>URL key:</strong> <code>{safe_url}</code></p>"
            f"<p><strong>Short code:</strong> <code>{safe_code}</code></p>"
            f'<p><strong>Short link:</strong> '
            f'<a href="{safe_short_path}">{safe_short_url}</a></p>'
            f"{probe_markup}"
            "<details><summary>Horner hash calculation</summary>"
            "<p>h₀ = 0; hᵢ = (31 × hᵢ₋₁ + ord(cᵢ)) mod "
            f"{bucket_count}</p>"
            "<table><thead><tr><th>i</th><th>character</th>"
            "<th>code point</th><th>hᵢ</th></tr></thead><tbody>"
            f"{steps}</tbody></table></details></article>"
        )

    @staticmethod
    def _linear_probe_steps(
        table: LinearProbingHashTable, key: str, stored_index: int
    ) -> str:
        bucket_count = len(table.buckets)
        index = table._bucket_index(key)
        steps = [f"원래 칸 {index}"]

        for _ in range(bucket_count):
            slot = table.buckets[index]
            if index == stored_index:
                if slot is None or slot.key != key:
                    raise RuntimeError("linear-probing table entry is inconsistent")
                steps.append(f"{index}에 저장")
                return " → ".join(steps)
            if slot is None:
                raise RuntimeError("empty bucket precedes a stored linear-probing entry")
            steps.append(f"{index} 사용 중")
            index = (index + 1) % bucket_count

        raise RuntimeError("stored entry is unreachable from its Horner bucket")

    @staticmethod
    def _horner_steps(key: str, bucket_count: int) -> tuple[int, str]:
        value = 0
        rows: list[str] = []
        for index, character in enumerate(key, start=1):
            code_point = ord(character)
            value = (value * 31 + code_point) % bucket_count
            rows.append(
                f"<tr><td>{index}</td>"
                f"<td><code>{html.escape(repr(character))}</code></td>"
                f"<td>{code_point}</td><td>{value}</td></tr>"
            )
        return value, "".join(rows)

    def _browser_origin(self) -> str:
        forwarded_host = self.headers.get("X-Forwarded-Host", "")
        host = forwarded_host.split(",", 1)[0].strip()
        if not host:
            host = self.headers.get(
                "Host", f"localhost:{self.server.server_port}"
            )
        forwarded_proto = self.headers.get("X-Forwarded-Proto", "http")
        scheme = forwarded_proto.split(",", 1)[0].strip().lower()
        if scheme not in ("http", "https"):
            scheme = "http"

        try:
            parsed_host = urlsplit(f"//{host}")
            if (
                parsed_host.hostname is None
                or parsed_host.username is not None
                or parsed_host.password is not None
                or parsed_host.path
                or parsed_host.query
                or parsed_host.fragment
            ):
                raise ValueError("Invalid host header")
            _ = parsed_host.port
        except ValueError:
            host = f"localhost:{self.server.server_port}"
        return f"{scheme}://{host}"

    @staticmethod
    def _short_path(code: str, *, is_linear: bool) -> str:
        if is_linear:
            return f"/linear/s/{code}"
        return f"/{code}"

    def _send_json(
        self,
        status: HTTPStatus,
        message: str,
        *,
        serialized: bool = False,
    ) -> None:
        if serialized:
            body = message.encode("utf-8")
        else:
            body = '{"error":' + json.dumps(message) + "}"
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, status: HTTPStatus, page: str) -> None:
        body = page.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def _page(title: str, body: str) -> str:
        safe_title = html.escape(title)
        return (
            "<!doctype html><html lang=\"en\"><head>"
            '<meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width, initial-scale=1">'
            f"<title>{safe_title}</title>"
            "<style>"
            "body{font:16px system-ui,sans-serif;line-height:1.5;margin:2rem auto;"
            "max-width:70rem;padding:0 1rem;color:#1f2937}"
            ".site-nav{display:flex;flex-wrap:wrap;gap:.75rem;margin-bottom:1.5rem}"
            "input{box-sizing:border-box;display:block;margin:.5rem 0 1rem;"
            "max-width:40rem;padding:.65rem;width:100%}"
            "button{padding:.6rem 1rem}"
            "a{color:#1d4ed8}"
            ".buckets{list-style:none;padding:0}"
            ".bucket{border:1px solid #d1d5db;border-radius:.5rem;"
            "margin:1rem 0;padding:1rem}"
            ".bucket h2{font-size:1rem;margin:0 0 .75rem}"
            ".chain{align-items:flex-start;display:flex;flex-wrap:wrap;gap:.5rem}"
            ".node{border:1px solid #9ca3af;border-radius:.4rem;"
            "max-width:34rem;overflow-wrap:anywhere;padding:.75rem}"
            ".node p{margin:.25rem 0}"
            ".arrow{align-self:center;font-size:1.4rem}"
            ".empty{color:#6b7280}"
            "details{margin-top:.75rem}"
            "table{border-collapse:collapse;display:block;max-height:24rem;"
            "overflow:auto}"
            "th,td{border:1px solid #d1d5db;padding:.25rem .5rem;text-align:left}"
            "code{overflow-wrap:anywhere}"
            "</style></head><body>"
            '<nav class="site-nav" aria-label="메인 메뉴" lang="ko">'
            '<a href="/">기본 홈</a>'
            '<a href="/table">기본 해시 테이블</a>'
            '<a href="/linear">선형 탐지 홈</a>'
            '<a href="/linear/table">선형 탐지 테이블</a>'
            "</nav>"
            + body
            + "</body></html>"
        )


class ShortenerHTTPServer(ThreadingHTTPServer):
    """HTTP server that owns one in-memory shortener instance."""

    daemon_threads = True

    def __init__(self, server_address: tuple[str, int]) -> None:
        self.shortener = Shortener()
        self.linear_shortener = Shortener(
            table_factory=LinearProbingHashTable
        )
        super().__init__(server_address, ShortenerRequestHandler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the URL shortener web server")
    parser.add_argument("--port", type=int, default=8000)
    arguments = parser.parse_args()

    server = ShortenerHTTPServer(("0.0.0.0", arguments.port))
    print(f"Serving URL shortener on port {server.server_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping URL shortener")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
