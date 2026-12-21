"""A separate, clearly labeled example. Never writes to progress.json."""

import re
from pathlib import Path

from board import render


def build():
    results = [
        ["raw/春季公告.md", "UPDATE", ""],
        ["raw/续借说明.md", "CONFLICT", ""],
        ["raw/公告副本.md", "SKIP", ""],
        ["wiki/借阅.md", "LINK", ""],
    ]
    prs = [
        dict(
            html_url="",
            number=i + 1,
            title="Wiki · " + a,
            state="closed" if i == 0 else "open",
            draft=i != 0,
            merged_at="2026-04-12T01:16:00Z" if i == 0 else None,
        )
        for i, a in enumerate(["LINK · 借阅与续借", "UPDATE · 总馆外借期限"])
    ]
    runs = [
        dict(
            date="2026-04-12 " + time,
            id="demo",
            status="ok",
            task=t,
            count=len(items),
            items=items,
            calls=c,
        )
        for time, t, items, c in [
            ("03:31", "lint", results[3:], 2),
            ("09:17", "ingest", results[:3], 4),
            ("10:17", "ingest", [], 0),
        ]
    ]
    prs.append(
        dict(
            html_url="",
            number=3,
            title="Wiki · CREATE · 办证指南",
            state="closed",
            draft=False,
            merged_at="2026-04-11T04:00:00Z",
        )
    )
    log = "@@00000000 1775931000\0raw/春季公告.md\0raw/续借说明.md\0raw/公告副本.md\0wiki/借阅.md\0wiki/续借.md\0@@00000001 1775880000\0wiki/办证指南.md\0"
    _, html = render(
        {"runs": runs, "auto_ids": [1]}, prs, "demo", lambda *args: log, runs[-1]
    )
    html = re.sub(r'</?a(?: href="[^"]*")?>', "", html).replace(
        "LLM Wiki · 维护看板", "模拟数据 · 图书馆知识库"
    )
    Path("public/demo.html").write_text(html)


if __name__ == "__main__":
    build()
