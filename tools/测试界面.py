# -*- coding: utf-8 -*-
"""界面冒烟测试：调本地 HTTP 接口，不碰浏览器。"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

PORT = sys.argv[1] if len(sys.argv) > 1 else "8765"
BASE = f"http://127.0.0.1:{PORT}"
ROOT = Path(__file__).resolve().parents[1]


def request(path: str, payload: dict | None = None, retries: int = 20):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"

    for attempt in range(retries):
        try:
            req = urllib.request.Request(BASE + path, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(0.3)


def main() -> int:
    print("health:", request("/api/health"))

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
    assert "<h1>" in lesson["html"] and "预测" in lesson["html"]
    assert "<pre><code" in lesson["html"] and "<table>" in lesson["html"]

    with urllib.request.urlopen(BASE + "/lessons", timeout=10) as response:
        page = response.read().decode("utf-8")
    assert "课程" in page and "目录" in page
    print("课程页: 正常")

    print("quit:", request("/api/quit", {}))
    print("\n界面接口 8/8 通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
