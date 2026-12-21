import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import wiki
from wiki import git


class TestWiki(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(d.name)
        git("init", "--bare", "remote.git")
        git("init", "work")
        os.chdir("work")
        git("symbolic-ref", "HEAD", "refs/heads/main")
        git("config", "user.email", "bot@example.org")
        git("config", "user.name", "Bot")
        git("remote", "add", "origin", "../remote.git")
        Path("raw").mkdir()
        Path("wiki").mkdir()
        Path("wiki/README.md").write_text("# Notes")
        Path("wiki/借阅.md").write_text("目前借阅期限为七天")
        Path("raw/借阅.md").write_text("借阅期限延长")
        self.save()
        e = patch.dict(
            os.environ,
            GITHUB_ACTIONS="true",
            GITHUB_TOKEN="fake",
            LIVE="1",
            TASK="ingest",
            GITHUB_STEP_SUMMARY="",
        )
        e.start()
        self.addCleanup(e.stop)
        wiki.calls = 0

    def save(self):
        git("add", ".")
        git("commit", "-m", "input")
        return git("rev-parse", "HEAD").strip()

    def state(self):
        return json.loads(git("show", "origin/knowledge-processed:progress.json"))

    def test_paths(self):
        base = git("rev-parse", "HEAD").strip()
        Path("wiki/新.md").write_text("hello")
        self.save()
        self.assertEqual(wiki.inputs("ingest", base), [])
        self.assertEqual(wiki.inputs("freshness", None), ["wiki/借阅.md"])
        Path("raw/借阅.md").unlink()
        self.save()
        self.assertEqual(wiki.inputs("ingest", base), ["raw/借阅.md"])

    def test_update(self):
        e = wiki.evidence("raw/借阅.md", "借阅", "ingest", 0)
        a = dict(action="UPDATE", path="wiki/借阅.md", old="七天", text="十天")
        with patch.object(
            wiki,
            "ask",
            side_effect=[
                a,
                dict(decision="REVISE"),
                a,
                dict(decision="PASS", risk="low"),
            ],
        ):
            self.assertEqual(wiki.decide(e)[1][a["path"]], "目前借阅期限为十天")
        Path(a["path"]).write_text("七天七天")
        with self.assertRaises(ValueError):
            wiki.patch(e, a)

    def test_reject(self):
        a = dict(action="CREATE", path="wiki/新.md", text="x", summary="y")
        e = dict(task="ingest", source="raw/a.md")
        with patch.object(wiki, "ask", side_effect=[a, dict(decision="REJECT")]):
            self.assertEqual(wiki.decide(e), ("CONFLICT", {}))
        for path in (
            "wiki/../README.md",
            ".github/test.md",
            "wiki/README.md",
            "wiki/借阅.md",
        ):
            with self.assertRaises(ValueError):
                wiki.patch(e, dict(a, path=path))
        with self.assertRaises(ValueError):
            wiki.patch(dict(e, task="freshness"), a)

    @patch.object(wiki, "api", return_value=[])
    def test_resume(self, api):
        Path("raw/b.txt").write_text("x")
        head = self.save()
        with patch.object(
            wiki, "ask", side_effect=[dict(action="SKIP"), RuntimeError()]
        ):
            with self.assertRaises(RuntimeError):
                wiki.main()
        self.assertNotIn("base", self.state())
        with patch.object(wiki, "ask", return_value=dict(action="SKIP")) as ask:
            wiki.main()
            self.assertEqual(self.state()["base"], head)
            wiki.main()
            self.assertEqual(ask.call_count, 1)

    @patch.object(wiki, "proposals", side_effect=lambda: [])
    def test_draft(self, prs):
        with (
            patch.object(
                wiki,
                "ask",
                side_effect=[
                    dict(action="CREATE", path="wiki/新.md", text="# 新", summary="新"),
                    dict(decision="PASS", risk="low"),
                ],
            ),
            patch.object(
                wiki, "api", return_value={"html_url": "https://example.org"}
            ) as api,
        ):
            wiki.main()
            data = api.call_args.args[1]
            self.assertTrue(data["draft"])
            self.assertIn(
                "raw/借阅.md", git("show", "origin/" + data["head"] + ":wiki/新.md")
            )
            self.assertFalse(Path("wiki/新.md").exists())
            self.assertIn(
                "新增 raw 1", git("show", "origin/knowledge-processed:README.md")
            )

    def test_link(self):
        Path("wiki/续借.md").write_text("借阅")
        head = self.save()
        e = wiki.evidence("wiki/借阅.md", "借阅", "lint", 0)
        a = dict(action="LINK", path=e["source"], target="wiki/续借.md")
        files = wiki.patch(e, a)
        self.assertEqual(
            files[e["source"]], "目前借阅期限为七天\n相关：[[wiki/续借]]\n"
        )
        with (
            patch.dict(os.environ, AUTO_LINK="1"),
            patch.object(
                wiki,
                "api",
                side_effect=[
                    dict(number=1, html_url="url"),
                    dict(sha=head),
                    dict(merged=True),
                ],
            ) as api,
        ):
            auto_ids = []
            wiki.publish("abc", e["source"], "LINK", files, head, [], auto_ids)
            self.assertEqual(auto_ids, [1])
            self.assertEqual(
                api.call_args.args[1]["sha"],
                git("rev-parse", "origin/codex/wiki-abc").strip(),
            )

    def test_private(self):
        Path("raw/key").write_text("password=example")
        self.assertEqual(wiki.read("raw/key"), "")
        Path("wiki/s.md").symlink_to("借阅.md")
        self.assertEqual(wiki.read("wiki/s.md"), "")

    def test_board(self):
        pr = dict(
            number=1,
            html_url="https://example.org",
            title="<tag>",
            state="closed",
            merged_at=None,
        )
        md, site = wiki.render(
            {"runs": []},
            [pr, dict(pr, merged_at="2026-01-01T01:00:00Z")],
            wiki.repo,
            git,
            dict(date="today", status="ok"),
        )
        self.assertIn("已合并 PR 1", md)
        self.assertNotIn("<tag>", site)

    def test_middle(self):
        f = Path("raw/long.txt")
        f.write_text("first\n" * 1500 + "old secret\n" + "end\n" * 1500)
        base = self.save()
        f.write_text(f.read_text().replace("old secret", "new rule"))
        self.save()
        e = wiki.evidence(str(f), wiki.read(f), "ingest", 0, base)
        self.assertIn("new rule", e["excerpt"])
        self.assertNotIn("old secret", e["excerpt"])

    def test_daily(self):
        pr = dict(
            number=1,
            html_url="",
            title="x",
            state="closed",
            merged_at="2026-04-11T16:01:00Z",
        )
        md, _ = wiki.render(
            {"runs": [], "auto_ids": [1, 3]},
            [pr, dict(pr, number=2), dict(pr, number=3, merged_at=None)],
            wiki.repo,
            lambda *args: "",
            dict(date="2026-04-12", status="ok"),
        )
        self.assertIn("2026-04-12|0|0|0|0|2|1", md)

    def test_risk_policy(self):
        e = wiki.evidence("raw/借阅.md", "借阅", "ingest", 0)
        a = dict(
            action="UPDATE", path="wiki/借阅.md", old="七天", text="七天\n\n补充来源"
        )
        create = dict(
            action="CREATE", path="wiki/办证.md", summary="办证", text="凭证办理"
        )
        for action, risk, expected in [
            (a, "low", "UPDATE"),
            (dict(a, text="十天"), "low", "MANUAL_UPDATE"),
            (a, "high", "MANUAL_UPDATE"),
            (create, "low", "CREATE"),
            (create, "high", "MANUAL_CREATE"),
            (dict(create, text="[[wiki/不存在]]"), "low", "MANUAL_CREATE"),
        ]:
            with patch.object(
                wiki, "ask", side_effect=[action, dict(decision="PASS", risk=risk)]
            ):
                self.assertEqual(wiki.decide(e)[0], expected)
        x = dict(action="INDEX", path="wiki/借阅.md")
        lint = dict(task="lint", source=x["path"])
        idx = "wiki/README.md"
        Path(idx).write_text(wiki.patch(lint, x)[idx])
        self.assertFalse(wiki.patch(lint, x))
        with self.assertRaises(ValueError):
            wiki.patch(e, x)

    def test_automatic_create_and_stale_base(self):
        head = git("rev-parse", "HEAD").strip()
        files = wiki.patch(
            dict(task="ingest", source="raw/借阅.md"),
            dict(action="CREATE", path="wiki/新.md", text="新资料", summary="新"),
        )
        with patch.dict(os.environ, WIKI_AUTO_MERGE="1"):
            for i, (kind, base, expected) in enumerate(
                [
                    ("CREATE", head, True),
                    ("CREATE", "stale", False),
                    ("MANUAL_CREATE", head, False),
                ]
            ):
                auto_ids = []
                with patch.object(
                    wiki,
                    "api",
                    side_effect=[
                        dict(number=1, html_url="url"),
                        dict(sha=base),
                        dict(merged=True),
                    ],
                ) as api:
                    wiki.publish(str(i), "raw/借阅.md", kind, files, head, [], auto_ids)
                    self.assertEqual(bool(auto_ids), expected)
                    self.assertEqual(
                        api.call_args_list[0].args[1]["draft"], kind == "MANUAL_CREATE"
                    )
