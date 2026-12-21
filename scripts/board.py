"""Render a repository README and a self-contained Pages site."""

import datetime as dt
import re
from html import escape
from urllib.parse import quote


def render(state, prs, repo, git, run):
    root = "https://github.com/" + repo
    zone = dt.timezone(dt.timedelta(hours=8))
    tables = []
    rows = []
    automatic = set(state.get("auto_ids", []))
    daily = {}

    def day(key):
        return daily.setdefault(key[:10], [0] * 6)

    day(run["date"])
    for pr in prs:
        date = pr["merged_at"]
        when = (
            dt.datetime.fromisoformat(date).astimezone(zone).strftime("%Y-%m-%d %H:%M")
            if date
            else "—"
        )
        status = (
            "已合并"
            if date
            else "已关闭"
            if pr["state"] == "closed"
            else "草稿"
            if pr["draft"]
            else "待合并"
        )
        if date:
            day(when)[4] += 1
            if pr["number"] in automatic:
                day(when)[5] += 1
                status = "自动合并"
        rows.append(
            [("#" + str(pr["number"]), pr["html_url"]), pr["title"], status, when]
        )
    tables.append(("合并记录", ["PR", "提案", "状态", "合并时间"], rows))
    merged = sum(bool(pr["merged_at"]) for pr in prs)
    added = []
    log = git(
        "log",
        "--first-parent",
        "--root",
        "--no-renames",
        "--diff-filter=A",
        "--format=@@%H %at",
        "--name-only",
        "-z",
        "HEAD",
        "--",
        "raw/",
        "wiki/",
    )
    for item in log.split("\0"):
        item = item.lstrip("\n")
        if item.startswith("@@"):
            sha, ts = item[2:].split()
            date = dt.datetime.fromtimestamp(int(ts), zone).strftime("%Y-%m-%d %H:%M")
        elif item.startswith(("raw/", "wiki/")) and item.split("/")[-1] not in (
            "README.md",
            ".gitkeep",
        ):
            added.append(
                [
                    date,
                    (item, root + "/blob/" + sha + "/" + quote(item)),
                    (sha[:8], root + "/commit/" + sha),
                ]
            )
    tables.append(("新增资料与笔记", ["提交时间", "文件", "提交"], added[:100]))
    for date, (path, _), _ in added:
        day(date)[int(path.startswith("wiki/"))] += 1
    for r in state["runs"]:
        day(r["date"])[2] += 1
        day(r["date"])[3] += r["calls"]
    tables.insert(
        0,
        (
            "每日整理与合并",
            [
                "北京时间",
                "新增 raw",
                "新增 wiki",
                "正式任务",
                "模型请求",
                "已合并",
                "其中自动合并",
            ],
            [[d, *map(str, daily[d])] for d in sorted(daily, reverse=True)[:90]],
        ),
    )
    history = list(reversed(state["runs"]))
    if run["status"] == "preview" and run["task"] != "dashboard":
        history = [run] + history

    def link(r):
        return (r["date"], root + "/actions/runs/" + r["id"].split(".")[0])

    tables.append(
        (
            "整理任务",
            ["时间", "任务", "状态", "候选", "模型请求"],
            [
                [
                    link(r),
                    r["task"],
                    r["status"],
                    str(r.get("count", 0)),
                    str(r["calls"]),
                ]
                for r in history[:60]
            ],
        )
    )
    tables.append(
        (
            "处理明细",
            ["任务", "文件", "结果"],
            [
                [link(r), p, (k, url) if url else k]
                for r in history
                for p, k, url in r["items"]
            ][:150],
        )
    )
    cards = {
        "新增 raw": sum(r[1][0].startswith("raw/") for r in added),
        "新增 wiki": sum(r[1][0].startswith("wiki/") for r in added),
        "待处理 PR": sum(p["state"] == "open" for p in prs),
        "已合并 PR": merged,
        "其中自动合并": sum(v[5] for v in daily.values()),
    }
    title = "LLM Wiki · 维护看板"
    subtitle = (
        run["date"]
        + " · 北京时间 · 按 main 文件新增和 PR 实际合并时间统计。自动合并仅计脚本确认成功的 PR。"
    )
    md = ["# " + title, subtitle, " · ".join(f"**{k} {v}**" for k, v in cards.items())]
    html = [
        """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LLM Wiki · 维护看板</title><style>
body{font:15px/1.6 system-ui;color:#16364a;background:#f3f7f7;margin:4vw auto;width:min(94%,1050px)}
small{color:#506676}header{display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:12px;margin:25px 0}
div,section{background:white;border:1px solid #dce8ea;border-radius:14px;padding:18px;overflow:auto}
b{display:block;font-size:32px;color:#007764}table{width:100%;text-align:left;border-collapse:collapse;white-space:nowrap}
td,th{padding:9px;border-bottom:1px solid #e7eded}a{color:#00689c}section{max-height:430px}th{background:white;position:sticky;top:-18px}
</style><h1>"""
        + title
        + "</h1><small>"
        + subtitle
        + "</small><header>"
        + "".join(f"<div>{k}<b>{v}</b></div>" for k, v in cards.items())
        + "</header>"
    ]

    def cell(v, web):
        text, url = v if isinstance(v, tuple) else (v, "")
        val = escape(" ".join(text.split()))
        if web:
            return f'<a href="{escape(url)}">{val}</a>' if url else val
        val = re.sub(r"([\\|\x60\[\]!*_@])", r"\\\1", val)
        return f"[{val}]({url})" if url else val

    for name, columns, rows in tables:
        md.append("## " + name)
        html.append("<h2>" + name + "</h2><section>")
        if not rows:
            md.append("暂无记录")
            html.append("暂无记录</section>")
            continue
        data = "|".join(columns) + "\n" + "|".join(["---"] * len(columns))
        html.append("<table><tr>" + "".join(f"<th>{s}</th>" for s in columns) + "</tr>")
        for row in rows:
            data += "\n" + "|".join(cell(v, False) for v in row)
            html.append(
                "<tr>"
                + "".join("<td>" + cell(v, True) + "</td>" for v in row)
                + "</tr>"
            )
        md.append(data)
        html.append("</table></section>")
    return "\n\n".join(md), "".join(html) + "</html>"
