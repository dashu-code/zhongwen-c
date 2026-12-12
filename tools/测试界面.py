# -*- coding: utf-8 -*-
"""界面冒烟测试：调本地 HTTP 接口，不碰浏览器。"""
from __future__ import annotations

from html import escape
import json
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from legacy.desktop import app


def check(server: app.DesktopServer) -> None:
    base = server.origin
    headers = {"Content-Type": "application/json", "Origin": base, "X-ZHC-Session": server.session_token}

    def request(path, payload=None, auth=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(base + path, data=data, headers=headers if auth is None else auth)
        with urllib.request.urlopen(req, timeout=20) as response:
            return json.load(response)

    print("health:", request("/api/health"))
    with urllib.request.urlopen(base + "/", timeout=10) as response:
        assert server.session_token.encode() not in response.read()
    for endpoint in ("/api/quit", "/api/run"):
        for change in ({"X-ZHC-Session": ""}, {"Origin": ""}, {"Origin": "http://example.invalid"}, {"Host": "example.invalid"}):
            try:
                request(endpoint, {}, headers | change)
            except urllib.error.HTTPError as error:
                assert error.code == 403, error.code
            else:
                raise AssertionError("会话校验未生效")

    source = (ROOT / "教学" / "例子" / "第07课-求和.zhc").read_text(encoding="utf-8")
    good = request("/api/run", {"code": source, "input": ""})
    print("正常程序:", good["ok"], repr(good["output"]), good["duration"], "s")
    assert good["ok"] and "5050" in good["output"]

    bad = request("/api/run", {"code": "整数 主函数(){ 整数 a = 1 }", "input": ""})
    print("语法错误:", bad["ok"], bad["stage"], bad["message"], bad["errors"])
    assert not bad["ok"] and bad["stage"] == "编译"

    fullwidth = request(
        "/api/run",
        {"code": "＃包含《输入输出文件》\n整数 主函数（）｛输出（“你好”）。返回 ０；｝", "input": ""},
    )
    print("全角程序:", fullwidth["ok"], repr(fullwidth["output"]))
    assert fullwidth["ok"] and "你好" in fullwidth["output"]

    link = request("/api/run", {"code": "整数 辅助函数() { 返回 0; }", "input": ""})
    print("链接错误:", link["ok"], link["stage"], link["message"][:60])
    assert not link["ok"] and link["stage"] == "编译" and link["message"]

    lessons = request("/api/lessons")
    print("课程列表:", len(lessons["items"]), "篇")
    assert len(lessons["items"]) >= 12

    slug = urllib.parse.quote("第01课-让计算机说话")
    lesson = request("/api/lesson?slug=" + slug)
    print("课程正文:", lesson["title"], len(lesson["html"]), "字符")
    headings = (ROOT / "教学" / "第01课-让计算机说话.md").read_text(encoding="utf-8").splitlines()
    title = headings[0].removeprefix("# ")
    section = next(line[3:] for line in headings if line.startswith("## "))
    assert lesson["title"] == title and f"<h1>{escape(title)}</h1>" in lesson["html"]
    assert f"<h2>{escape(section)}</h2>" in lesson["html"]
    assert "<pre><code" in lesson["html"] and "<table>" in lesson["html"]

    with urllib.request.urlopen(base + "/lessons", timeout=10) as response:
        page = response.read().decode("utf-8")
    assert "课程" in page and "目录" in page
    print("课程页: 正常")

    print("quit:", request("/api/quit", {}))


def main() -> int:
    with app.DesktopServer() as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            check(server)
            thread.join(3)
            assert not thread.is_alive(), "退出请求没有关闭会话"
        finally:
            server.shutdown()
            thread.join()
    print("界面与会话校验通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
