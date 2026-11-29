"""HTTP interface for the in-memory URL shortener."""

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
import re
from urllib.parse import parse_qs, quote, unquote, urlsplit

from src.hash_table import horner_steps
from src.shortener import Shortener


def _page(title, content):
    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <style>
    body {{ font: 16px system-ui, sans-serif; line-height: 1.5; margin: 2rem auto; max-width: 56rem; padding: 0 1rem; }}
    input[type=url] {{ box-sizing: border-box; max-width: 100%; padding: .5rem; width: 36rem; }}
    button {{ cursor: pointer; padding: .5rem 1rem; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #bbb; padding: .6rem; text-align: left; vertical-align: top; }}
    .node {{ border: 1px solid #888; border-radius: .4rem; display: inline-block; margin: .25rem; max-width: 100%; padding: .6rem; overflow-wrap: anywhere; }}
    .arrow {{ font-size: 1.3rem; padding: 0 .25rem; }}
    details {{ margin-top: .5rem; }}
    code {{ overflow-wrap: anywhere; }}
  </style>
</head>
<body>
  <h1>{escape(title)}</h1>
  {content}
</body>
</html>"""


def _chain_entries(bucket):
    entries = []
    node = bucket
    while node is not None:
        entries.append((node.key, node.value))
        node = node.next
    return entries


def _table_contents(shortener, base_url):
    table = shortener.url_to_code
    rows = []
    for index, bucket in enumerate(table.buckets):
        if shortener.table_type == "chaining":
            entries = _chain_entries(bucket)
        elif bucket is None:
            entries = []
        else:
            entries = [(bucket.key, bucket.value)]

        rendered_nodes = []
        for key, code in entries:
            short_link = f"{base_url}/s/{quote(code)}"
            steps = list(horner_steps(key, table.capacity))
            step_rows = "".join(
                "<tr>"
                f"<td>{position}</td>"
                f"<td>{escape(character)}</td>"
                f"<td>{before} × 31 + {character_code}</td>"
                f"<td>{result}</td>"
                "</tr>"
                for position, (character, before, character_code, result) in enumerate(steps, 1)
            )
            calculation = (
                "<details><summary>호너 해시 계산 과정</summary>"
                "<p>각 단계에서 (이전 값 × 31 + 문자 코드) % 칸 수를 계산합니다.</p>"
                "<table><thead><tr><th>순서</th><th>문자</th><th>계산</th><th>결과</th></tr></thead>"
                f"<tbody>{step_rows}</tbody></table></details>"
            )
            rendered_nodes.append(
                '<div class="node">'
                f"<div><strong>URL 키</strong>: {escape(key)}</div>"
                f"<div><strong>짧은 코드</strong>: {escape(code)}</div>"
                f'<div><strong>짧은 링크</strong>: <a href="{escape(short_link, quote=True)}">'
                f"{escape(short_link)}</a></div>"
                f"{calculation}</div>"
            )

        chain = '<span class="arrow">∅</span>' if not rendered_nodes else (
            '<span class="arrow"> → </span>'.join(rendered_nodes)
            + '<span class="arrow"> → ∅</span>'
        )
        rows.append(f"<tr><th>{index}</th><td>{chain}</td></tr>")

    return (
        f"<p>칸 수: {table.capacity} · 저장된 URL: {len(table)}</p>"
        "<table><thead><tr><th>칸</th><th>연결 리스트 (노드 → 다음 노드)</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def make_handler(shortener):
    class ShortenerHandler(BaseHTTPRequestHandler):
        def _base_url(self):
            scheme = self.headers.get("X-Forwarded-Proto", "http").split(",", 1)[0].strip().lower()
            if scheme not in ("http", "https"):
                scheme = "http"
            host = self.headers.get("X-Forwarded-Host", self.headers.get("Host", "localhost:8000"))
            host = host.split(",", 1)[0].strip() or self.headers.get("Host", "localhost:8000")
            return f"{scheme}://{host}"

        def _send_html(self, content, status=200):
            body = content.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _home(self, error=None, status=200):
            message = f"<p role=\"alert\">{escape(error)}</p>" if error else ""
            content = (
                f"{message}<form action=\"/\" method=\"post\">"
                "<label for=\"url\">줄일 URL</label><br>"
                '<input id="url" name="url" type="url" maxlength="2048" required>'
                '<button type="submit">줄이기</button></form>'
            )
            self._send_html(_page("단축 URL", content), status)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/":
                self._home()
                return
            if path == "/table":
                self._send_html(_page("현재 해시 테이블", _table_contents(shortener, self._base_url())))
                return
            if path.startswith("/s/"):
                code = unquote(path[len("/s/"):])
                if not re.fullmatch(r"[0-9A-Za-z]+", code):
                    self._send_html(_page("찾을 수 없음", "<p>짧은 링크를 찾을 수 없습니다.</p>"), 404)
                    return
                try:
                    destination = shortener.expand(code)
                except KeyError:
                    self._send_html(_page("찾을 수 없음", "<p>짧은 링크를 찾을 수 없습니다.</p>"), 404)
                    return
                self.send_response(302)
                self.send_header("Location", quote(destination, safe=":/?#[]@!$&'()*+,;=%"))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self._send_html(_page("찾을 수 없음", "<p>페이지를 찾을 수 없습니다.</p>"), 404)

        def do_POST(self):
            if urlsplit(self.path).path != "/":
                self._send_html(_page("찾을 수 없음", "<p>페이지를 찾을 수 없습니다.</p>"), 404)
                return
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._home("요청을 읽을 수 없습니다.", 400)
                return
            if content_length < 0 or content_length > 8192:
                self._home("요청이 너무 큽니다.", 413)
                return
            try:
                form = parse_qs(self.rfile.read(content_length).decode("utf-8"), keep_blank_values=True)
            except UnicodeDecodeError:
                self._home("URL 입력을 읽을 수 없습니다.", 400)
                return
            url = form.get("url", [""])[0]
            try:
                code = shortener.shorten(url)
            except (TypeError, ValueError) as error:
                self._home(str(error), 400)
                return

            short_link = f"{self._base_url()}/s/{quote(code)}"
            content = (
                f'<p>짧은 링크: <a href="{escape(short_link, quote=True)}">'
                f"{escape(short_link)}</a></p><p><a href=\"/\">다른 URL 줄이기</a></p>"
            )
            self._send_html(_page("줄이기 완료", content))

    return ShortenerHandler


def main():
    parser = argparse.ArgumentParser(description="간단한 단축 URL 웹 서비스")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    with HTTPServer((args.host, args.port), make_handler(Shortener())) as server:
        print(f"Serving on http://{args.host}:{args.port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
