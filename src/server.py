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
    nav {{ margin-bottom: 1.5rem; }}
    details {{ margin-top: .5rem; }}
    code {{ overflow-wrap: anywhere; }}
    .displaced {{ color: #a33; font-weight: 600; }}
  </style>
</head>
<body>
  <nav aria-label="메인 메뉴">
    <a href="/">기본 홈</a> |
    <a href="/table">기본 해시 테이블</a> |
    <a href="/linear">선형 탐지 홈</a> |
    <a href="/linear/table">선형 탐지 테이블</a>
  </nav>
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


def _horner_calculation(key, capacity):
    steps = list(horner_steps(key, capacity))
    result = 0 if not steps else steps[-1][3]
    step_rows = "".join(
        "<tr>"
        f"<td>{position}</td>"
        f"<td>{escape(character)}</td>"
        f"<td>({before} × 31 + {character_code}) % {capacity}</td>"
        f"<td>{value}</td>"
        "</tr>"
        for position, (character, before, character_code, value) in enumerate(steps, 1)
    )
    return (
        "<details><summary>호너 해시 계산 과정</summary>"
        f"<p>초기값 0, 버킷 수 {capacity}, 결과 칸 번호 {result}</p>"
        "<table><thead><tr><th>순서</th><th>문자 코드</th><th>계산</th><th>결과</th></tr></thead>"
        f"<tbody>{step_rows}</tbody></table></details>"
    )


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
            calculation = _horner_calculation(key, table.capacity)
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


def _linear_table_contents(shortener, base_url):
    table = shortener.url_to_code
    rows = []
    for index, node in enumerate(table.buckets):
        if node is None:
            cell = "비어 있음"
        else:
            short_link = f"{base_url}/linear/s/{quote(node.value)}"
            displacement = ""
            if node.home != index:
                displacement = (
                    '<p class="displaced">'
                    f"호너 해시값 {node.home} → {index}번 칸으로 밀림</p>"
                )
            cell = (
                f"{displacement}<div><strong>URL</strong>: {escape(node.key)}</div>"
                f"<div><strong>코드</strong>: {escape(node.value)}</div>"
                f'<div><strong>짧은 링크</strong>: '
                f'<a href="{escape(short_link, quote=True)}">{escape(short_link)}</a></div>'
                f"{_horner_calculation(node.key, table.capacity)}"
            )
        rows.append(f"<tr><th>{index}</th><td>{cell}</td></tr>")

    return (
        f"<p>버킷 수: {table.capacity} · 저장된 URL: {len(table)}</p>"
        f"<p>충돌 건수: {table.collision_count}</p>"
        "<table><thead><tr><th>칸</th><th>선형 탐지</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def make_handler(shortener, linear_shortener=None):
    if linear_shortener is None:
        linear_shortener = Shortener(table_type="linear", capacity=8)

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

        def _home(self, error=None, status=200, action="/", title="단축 URL"):
            message = f"<p role=\"alert\">{escape(error)}</p>" if error else ""
            content = (
                f'{message}<form action="{escape(action, quote=True)}" method="post">'
                "<label for=\"url\">줄일 URL</label><br>"
                '<input id="url" name="url" type="url" maxlength="2048" required>'
                '<button type="submit">줄이기</button></form>'
            )
            self._send_html(_page(title, content), status)

        def _redirect(self, path, route_prefix, target_shortener):
            code = unquote(path[len(route_prefix):])
            if not re.fullmatch(r"[0-9A-Za-z]+", code):
                self._send_html(_page("찾을 수 없음", "<p>짧은 링크를 찾을 수 없습니다.</p>"), 404)
                return
            try:
                destination = target_shortener.expand(code)
            except KeyError:
                self._send_html(_page("찾을 수 없음", "<p>짧은 링크를 찾을 수 없습니다.</p>"), 404)
                return
            self.send_response(302)
            self.send_header("Location", quote(destination, safe=":/?#[]@!$&'()*+,;=%"))
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/":
                self._home()
                return
            if path == "/linear":
                self._home(action="/linear/shorten", title="선형 탐지 URL 단축기")
                return
            if path == "/table":
                self._send_html(_page("현재 해시 테이블", _table_contents(shortener, self._base_url())))
                return
            if path == "/linear/table":
                self._send_html(
                    _page(
                        "선형 탐지 해시 테이블",
                        _linear_table_contents(linear_shortener, self._base_url()),
                    )
                )
                return
            if path.startswith("/linear/s/"):
                self._redirect(path, "/linear/s/", linear_shortener)
                return
            if path.startswith("/s/"):
                self._redirect(path, "/s/", shortener)
                return
            self._send_html(_page("찾을 수 없음", "<p>페이지를 찾을 수 없습니다.</p>"), 404)

        def do_POST(self):
            path = urlsplit(self.path).path
            if path == "/":
                active_shortener = shortener
                home_path = "/"
                result_prefix = "/s/"
                form_action = "/"
                form_title = "단축 URL"
            elif path == "/linear/shorten":
                active_shortener = linear_shortener
                home_path = "/linear"
                result_prefix = "/linear/s/"
                form_action = "/linear/shorten"
                form_title = "선형 탐지 URL 단축기"
            else:
                self._send_html(_page("찾을 수 없음", "<p>페이지를 찾을 수 없습니다.</p>"), 404)
                return
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._home("요청을 읽을 수 없습니다.", 400, form_action, form_title)
                return
            if content_length < 0 or content_length > 8192:
                self._home("요청이 너무 큽니다.", 413, form_action, form_title)
                return
            try:
                form = parse_qs(self.rfile.read(content_length).decode("utf-8"), keep_blank_values=True)
            except UnicodeDecodeError:
                self._home("URL 입력을 읽을 수 없습니다.", 400, form_action, form_title)
                return
            url = form.get("url", [""])[0]
            try:
                code = active_shortener.shorten(url)
            except (TypeError, ValueError) as error:
                self._home(str(error), 400, form_action, form_title)
                return

            short_link = f"{self._base_url()}{result_prefix}{quote(code)}"
            content = (
                f'<p>짧은 링크: <a href="{escape(short_link, quote=True)}">'
                f'{escape(short_link)}</a></p><p><a href="{home_path}">다른 URL 줄이기</a></p>'
            )
            self._send_html(_page("줄이기 완료", content))

    return ShortenerHandler


def main():
    parser = argparse.ArgumentParser(description="간단한 단축 URL 웹 서비스")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    shortener = Shortener(table_type="chaining", capacity=8)
    linear_shortener = Shortener(table_type="linear", capacity=8)
    with HTTPServer(
        (args.host, args.port),
        make_handler(shortener, linear_shortener),
    ) as server:
        print(f"Serving on http://{args.host}:{args.port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
