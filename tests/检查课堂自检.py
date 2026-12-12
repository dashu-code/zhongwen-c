"""运行学生讲义里的原例自检表，以实际程序输出校对答案。"""
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
COURSE = ROOT / "教学"


def check_lesson(lesson: Path) -> int:
    text = lesson.read_text(encoding="utf-8")
    link = re.search(r"原例：\[[^\]]+\]\((例子/[^)]+\.zhc)\)", text)
    if not link:
        raise ValueError(f"{lesson.name} 缺少原例链接")
    example = lesson.parent / link[1]
    if not example.is_file() or not example.name.startswith(lesson.name[:4]):
        raise ValueError(f"{lesson.name} 的原例不存在或课号不符：{example.name}")
    _, heading, rest = text.partition("## 原例自检\n")
    table = rest.strip().split("\n\n", 1)[0].splitlines()
    if not heading or table[:2] != ["| 输入 | 程序输出 |", "|---|---|"] or len(table) < 3:
        raise ValueError(f"{lesson.name} 缺少自检表或表格不完整")
    for row in table[2:]:
        match = re.fullmatch(r"\| `([^`]+)` \| `([^`]+)` \|", row)
        if not match:
            raise ValueError(f"{lesson.name} 无法读取自检行：{row}")
        given, expected = match.groups()
        command = [sys.executable, str(ROOT / "zhc.py"), str(example), "--运行"]
        if given != "无":
            command.extend(["--输入", given])
        result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, encoding="utf-8", timeout=45)
        # 表格不显示每行末尾的空格，也不区分最后一个换行。
        actual = "\n".join(line.rstrip(" ") for line in result.stdout.splitlines())
        answer = expected.replace(r"\n", "\n")
        if result.returncode or actual != answer:
            raise ValueError(f"{lesson.name}，输入 {given!r}：预期 {answer!r}，实际 {actual!r}\n{result.stderr}")
    return len(table) - 2


def main() -> int:
    lessons = []
    for folder, count in [(COURSE, 10), (COURSE / "人人读代码", 3)]:
        track = sorted(folder.glob("第??课-*.md"))
        if [p.name[:4] for p in track] != [f"第{i:02}课" for i in range(1, count + 1)]:
            raise ValueError(f"{folder.name} 应当有第 01 至 {count:02} 课，各一份讲义")
        lessons.extend(track)
    total = 0
    for lesson in lessons:
        count = check_lesson(lesson)
        print(f"通过  {lesson.stem}（{count} 组）", flush=True)
        total += count
    print(f"{len(lessons)} 课、{total} 组课堂输入输出吻合")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
