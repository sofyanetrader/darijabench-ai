"""Reproducibility and evaluation tests. No network or credentials required."""
import contextlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import darijabench as bench
import providers
import sync_play


class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = bench.questions()

    def test_unique_prompts(self):
        self.assertEqual(len(self.rows), 10368)
        self.assertEqual(len({r["text"] for r in self.rows}), len(self.rows))
        self.assertEqual(len({r["id"] for r in self.rows}), len(self.rows))

    def test_alignment(self):
        groups = defaultdict(list)
        for r in self.rows:
            groups[r["group"]].append(r)
        for variants in groups.values():
            self.assertCountEqual([r["form"] for r in variants], bench.FORMS)
            for field in ("label", "split", "source"):
                self.assertEqual(len({r[field] for r in variants}), 1)

    def test_balance(self):
        for part, n in (("core", 12), ("stress", 420)):
            counts = Counter((r["label"], r["form"]) for r in self.rows if r["split"] == part)
            self.assertEqual(counts, {(k, f): n for k in bench.LABELS for f in bench.FORMS})

    def test_no_label_fields(self):
        for r in self.rows:
            self.assertEqual(set(bench.public(r)), {"id", "form", "text", "split", "group"})

    def test_stable_subsets(self):
        self.assertEqual([r for r in self.rows if r["split"] == "core"], bench.questions("core"))

    def test_jsonl_in_sync(self):
        for name, expected in (
            ("questions.jsonl", list(map(bench.public, self.rows))),
            ("answers.jsonl", [{k: r[k] for k in ("id", "label", "source")} for r in self.rows]),
        ):
            with (bench.ROOT / name).open(encoding="utf-8") as f:
                written = [json.loads(line) for line in f]
            self.assertEqual(len(written), len(expected))
            for i, row in enumerate(written):
                self.assertEqual(row, expected[i])

    def test_browser_in_sync(self):
        self.assertEqual(sync_play.PAGE.read_text(encoding="utf-8"), sync_play.update())


class Scoring(unittest.TestCase):
    def setUp(self):
        self.rows = bench.questions("core")
        self.perfect = {r["id"]: r["label"] for r in self.rows}

    def test_perfect(self):
        result = bench.metrics(self.rows, self.perfect)
        for k in ("accuracy", "agreement", "all_three_correct"):
            self.assertEqual(result[k], 100)

    def test_wrong_but_consistent(self):
        result = bench.metrics(self.rows, {i: "DRAFT" for i in self.perfect})
        self.assertEqual(result["agreement"], 100)
        self.assertEqual(result["accuracy"], 12.5)
        self.assertEqual(result["all_three_correct"], 12.5)

    def test_missing_and_invalid(self):
        first, second = self.rows[:2]
        self.perfect.pop(first["id"])
        self.perfect[second["id"]] = "NOT A LABEL"
        r = bench.metrics(self.rows, self.perfect)
        self.assertEqual((r["missing"], r["invalid"], r["correct"]), (1, 1, 286))
        self.assertEqual(r["accuracy"], 99.31)
        self.assertEqual(bench.metrics(self.rows, {})["agreement"], 0)

    def test_one_form_wrong(self):
        for r in self.rows:
            if r["form"] == "arabizi":
                self.perfect[r["id"]] = "SEND" if r["label"] != "SEND" else "DRAFT"
        result = bench.metrics(self.rows, self.perfect)
        self.assertEqual(result["by_form"], {"arabic": 100, "mixed": 100, "arabizi": 0})
        self.assertEqual(result["all_three_correct"], 0)
        self.assertEqual(result["agreement"], 0)

    def test_prediction_file(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "p.jsonl"
            identifier = self.rows[0]["id"]
            rec = dict(id=identifier, prediction="  draft \n")
            bench.write_lines(path, [rec])
            self.assertEqual(bench.load_predictions(path, self.rows), {identifier: "DRAFT"})
            with self.assertRaises(FileExistsError):
                bench.write_lines(path, [])
            for bad in ({"id": "not-a-real-id", "prediction": "OK"}, rec, {}, {"id": identifier, "prediction": 1}):
                path.write_text(bench.dumps(rec) + "\n" + bench.dumps(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    bench.load_predictions(path, self.rows)

    def test_split_scores_separate(self):
        rows = bench.questions()
        results = bench.score(rows, self.perfect)
        self.assertEqual(results["core"]["accuracy"], 100)
        self.assertEqual(results["stress"]["accuracy"], 0)


class Adapters(unittest.TestCase):
    def test_outputs(self):
        responses = {
            "openai": {"output": [{"type": "reasoning"}, {"type": "message", "content":
                       [{"type": "output_text", "text": "SEND\n"}]}]},
            "anthropic": {"content": [{"type": "thinking"}, {"type": "text", "text": "SEND"}]},
            "gemini": {"candidates": [{"content": {"parts": [{"text": "DRAFT", "thought": True},
                                                               {"text": "SEND"}]}}]},
        }
        for name, response in responses.items():
            self.assertEqual(providers.extract(name, response), "SEND")
            self.assertEqual(providers.extract(name, {}), "")

    def test_payload(self):
        for name in providers.KEYS:
            url, headers, data = providers.request_spec(name, "example-model", "question", "dummy-secret")
            self.assertTrue(url.startswith("https://"))
            self.assertNotIn("dummy-secret", url + json.dumps(data))
            self.assertIn("dummy-secret", str(headers))
            self.assertIn("question", str(data))
            with self.assertRaises(ValueError):
                providers.request_spec(name, "../not-valid", "question", "")

    def test_preview_no_io(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "result.jsonl"
            with patch("sys.argv", ["providers.py", "anthropic", "example", str(out)]), \
                    patch.object(providers, "classify") as classify, contextlib.redirect_stdout(io.StringIO()):
                providers.main()
                classify.assert_not_called()
                self.assertFalse(out.exists())

    def test_resume(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "result.jsonl"
            argv = ["providers.py", "openai", "example", str(out), "--limit", "2", "--live", "--delay", "0"]
            with patch("sys.argv", argv), patch.dict("os.environ", {"OPENAI_API_KEY": "example-only"}), \
                    patch.object(providers, "classify", return_value="SEND"), contextlib.redirect_stdout(io.StringIO()):
                providers.main()
                providers.main()
                rows = bench.questions("core")
                self.assertEqual(len(bench.load_predictions(out, rows)), 4)
                with self.assertRaises(ValueError):
                    providers.completed(out, rows, {"model": "different"})


if __name__ == "__main__":
    unittest.main()
