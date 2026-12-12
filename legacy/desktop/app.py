#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中文 C 本地界面：只监听 127.0.0.1，浏览器当窗口用。"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import secrets
import sys
import threading
import traceback
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# 源码模式使用仓库里的翻译器和课程；冻结包从自己的资源目录读取。
DESKTOP_DIR = Path(__file__).resolve().parent
BUNDLE_DIR = getattr(sys, "_MEIPASS", None)
if BUNDLE_DIR is None:
    PROJECT_ROOT = DESKTOP_DIR.parents[1]
    sys.path.insert(0, str(PROJECT_ROOT))

import zhc

MAX_BODY = 2 * 1024 * 1024


def resource_path(name: str) -> Path:
    if BUNDLE_DIR is not None:
        return Path(BUNDLE_DIR) / name
    return (PROJECT_ROOT if name == "教学" else DESKTOP_DIR) / name


def log(message: str) -> None:
    try:
        path = Path(os.environ.get("TEMP", ".")) / "中文C.log"
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(message + "\n")
    except OSError:
        pass


def notify(message: str) -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(0, message, "中文 C", 0x10)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 教学文档
# ---------------------------------------------------------------------------

def _doc_order(slug: str) -> tuple[int, str]:
    if slug == "大纲":
        return (0, slug)
    if slug.startswith("第"):
        return (1, slug)
    if slug == "教师手册":
        return (2, slug)
    return (3, slug)


def _doc_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def doc_index() -> list[dict]:
    folder = resource_path("教学")
    if not folder.is_dir():
        return []
    items: list[dict] = []
    for path in folder.glob("*.md"):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        items.append({"slug": path.stem, "title": _doc_title(text, path.stem)})
    items.sort(key=lambda item: _doc_order(item["slug"]))
    return items


def load_doc(slug: str) -> dict | None:
    folder = resource_path("教学")
    for item in doc_index():
        if item["slug"] != slug:
            continue
        try:
            text = (folder / f"{slug}.md").read_text(encoding="utf-8")
        except OSError:
            return None
        return {"slug": slug, "title": item["title"], "html": render_markdown(text)}
    return None


def _is_table_sep(line: str) -> bool:
    return bool(re.match(r"^\s*\|[\s:\-|]+\|\s*$", line)) and "-" in line


def _split_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _is_block_start(line: str) -> bool:
    stripped = line.strip()
    return (
        not stripped
        or stripped.startswith(("#", "```", "|", ">"))
        or stripped.startswith("- ")
        or stripped in ("---", "***")
        or bool(re.match(r"^\d+\.\s", stripped))
    )


def _inline(text: str) -> str:
    pieces: list[str] = []
    for chunk in re.split(r"(`[^`]+`)", text):
        if len(chunk) >= 2 and chunk.startswith("`") and chunk.endswith("`"):
            pieces.append("<code>" + html.escape(chunk[1:-1]) + "</code>")
            continue
        escaped = html.escape(chunk)
        escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
        escaped = re.sub(
            r"\[([^\]]+)\]\(([^)]+)\)",
            r'<a href="\2" target="_blank" rel="noreferrer">\1</a>',
            escaped,
        )
        pieces.append(escaped)
    return "".join(pieces)


def render_markdown(text: str) -> str:
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0

    while i < len(lines):
        line = lines[i].strip()

        if not line:
            i += 1
            continue

        if line.startswith("```"):
            language = line[3:].strip()
            i += 1
            code: list[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            out.append(
                f'<pre><code class="lang-{html.escape(language)}">'
                f"{html.escape(chr(10).join(code))}</code></pre>"
            )
            continue

        if line.startswith("#"):
            level = min(len(line) - len(line.lstrip("#")), 6)
            out.append(f"<h{level}>{_inline(line[level:].strip())}</h{level}>")
            i += 1
            continue

        if line.startswith("|") and i + 1 < len(lines) and _is_table_sep(lines[i + 1]):
            header = _split_row(line)
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_split_row(lines[i].strip()))
                i += 1
            out.append("<div class='table-wrap'><table><thead><tr>")
            out.append("".join(f"<th>{_inline(cell)}</th>" for cell in header))
            out.append("</tr></thead><tbody>")
            for row in rows:
                out.append("<tr>" + "".join(f"<td>{_inline(cell)}</td>" for cell in row) + "</tr>")
            out.append("</tbody></table></div>")
            continue

        if line.startswith("- "):
            items: list[str] = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(lines[i].strip()[2:])
                i += 1
            out.append("<ul>" + "".join(f"<li>{_inline(item)}</li>" for item in items) + "</ul>")
            continue

        if re.match(r"^\d+\.\s", line):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            out.append("<ol>" + "".join(f"<li>{_inline(item)}</li>" for item in items) + "</ol>")
            continue

        if line.startswith(">"):
            quote: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            out.append("<blockquote>" + _inline(" ".join(quote)) + "</blockquote>")
            continue

        if line in ("---", "***"):
            out.append("<hr>")
            i += 1
            continue

        paragraph = [line]
        i += 1
        while i < len(lines) and not _is_block_start(lines[i]):
            paragraph.append(lines[i].strip())
            i += 1
        out.append("<p>" + _inline(" ".join(paragraph)) + "</p>")

    return "\n".join(out)


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

class DesktopServer(ThreadingHTTPServer):
    def __init__(self, port: int = 0):
        super().__init__(("127.0.0.1", port), Handler)
        self.origin = f"http://127.0.0.1:{self.server_port}"
        self.session_token = secrets.token_urlsafe(32)

    @property
    def launch_url(self) -> str:
        # Fragment 不会随 HTTP 请求或 Referer 发送，也不得写入日志。
        return f"{self.origin}/#session={self.session_token}"


class Handler(BaseHTTPRequestHandler):
    server_version = "ZhongwenC/1.0"

    def log_message(self, format, *args):  # noqa: A002 - 保持标准库签名
        pass

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload: dict, status: int = 200) -> None:
        self._send(
            status,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def _html_file(self, name: str) -> None:
        try:
            self._send(200, resource_path(name).read_bytes(), "text/html; charset=utf-8")
        except OSError as error:
            log(f"读取 {name} 失败：{error}")
            self._send(500, "界面文件缺失".encode("utf-8"), "text/plain; charset=utf-8")

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path in ("/", "/index.html"):
            self._html_file("ui.html")
        elif parsed.path == "/lessons":
            self._html_file("lessons.html")
        elif parsed.path == "/api/lessons":
            self._json({"items": doc_index()})
        elif parsed.path == "/api/lesson":
            slug = urllib.parse.parse_qs(parsed.query).get("slug", [""])[0]
            document = load_doc(slug)
            if document is None:
                self._json({"ok": False, "message": "没有这篇文档"}, 404)
            else:
                self._json(document)
        elif parsed.path == "/api/health":
            self._json({"ok": True})
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self) -> None:
        if self.path not in ("/api/run", "/api/quit"):
            self._send(404, b"not found", "text/plain")
            return
        token = self.headers.get("X-ZHC-Session", "")
        if (self.headers.get("Host") != self.server.origin.removeprefix("http://")
                or self.headers.get("Origin") != self.server.origin
                or not token.isascii()
                or not secrets.compare_digest(token, self.server.session_token)):
            self._json({"ok": False, "stage": "请求", "message": "会话无效，请从启动器重新打开页面。"}, 403)
            return
        if self.path == "/api/quit":
            self._json({"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self._json({"ok": False, "stage": "请求", "message": "内容为空或过大"}, 400)
            return

        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json({"ok": False, "stage": "请求", "message": "请求格式不对"}, 400)
            return

        if not isinstance(payload, dict) or not isinstance(payload.get("code"), str):
            self._json({"ok": False, "stage": "请求", "message": "缺少程序文本"}, 400)
            return
        code = payload["code"]
        stdin_text = payload.get("input")
        if not isinstance(stdin_text, str):
            stdin_text = ""

        try:
            result = zhc.run_source(code, stdin_text)
        except Exception as error:  # 兜底，界面不能白屏
            log(traceback.format_exc())
            result = {
                "ok": False,
                "stage": "内部",
                "message": f"运行器出错：{error}",
                "errors": [],
                "output": "",
                "stderr": "",
                "returncode": None,
                "c_code": "",
                "duration": 0,
            }
        self._json(result)


def main() -> int:
    parser = argparse.ArgumentParser(description="中文 C 本地界面")
    parser.add_argument("--port", type=int, default=0, help="端口，0 表示自动挑")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    args = parser.parse_args()

    try:
        server = DesktopServer(args.port)
    except OSError as error:
        log(f"端口绑定失败：{error}")
        notify(f"启动失败：端口被占用或没有权限。\n{error}")
        return 1

    log(f"启动 {server.origin}/")
    if args.no_browser:
        print(server.launch_url, flush=True)
    else:
        threading.Timer(0.4, lambda: webbrowser.open(server.launch_url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        log("退出")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
