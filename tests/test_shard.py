"""Run with: python -m unittest discover tests"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "skills", "shard", "scripts", "shard.py")
LOANS = os.path.join(ROOT, "templates", "FSD-example-loans.md")


class ShardCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.out = os.path.join(self.dir, "out")

    def write(self, name, text):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return path

    def read(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8", newline="") as f:
            return f.read()

    def run_script(self, source, *args, ok=True):
        p = subprocess.run([sys.executable, SCRIPT, source, self.out, *args],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(p.returncode == 0, ok, p.stdout)
        return p.stdout

    def shard(self, text, *args, ok=True):
        return self.run_script(self.write("spec.md", text), *args, ok=ok)

    def shard_files(self):
        return sorted(f for f in os.listdir(self.out) if re.match(r"\d+-", f))

    def defined(self):
        return re.findall(r"^\| ([^ |]+) \|.*\| L\d+ \|", self.read("ID-MAP.md"), re.M)


def rules(*ids):
    return "## Rules\n\n| Rule ID | Rule |\n|---|---|\n" + "".join(f"| {i} | text |\n" for i in ids)


class Ids(ShardCase):
    def test_long_and_multi_part_ids(self):
        ids = ["LN-01", "LN-01.R2", "REQ-FUNC-001", "FUNDING-01", "REQ-00012"]
        self.shard(rules(*ids))
        self.assertEqual(self.defined(), ids)

    def test_acceptance_criteria(self):
        ids = ["AC-12", "AC-LN-03-1", "AC-REQ-FUNC-001-1", "AC-FUNDING-01-1"]
        self.shard(rules(*ids))
        self.assertEqual(self.defined(), ids)

    def test_shorthand_keeps_the_whole_prefix(self):
        self.shard(rules("REQ-FUNC-001 / 002", "POV-003 / 004"))
        self.assertEqual(self.defined(), ["REQ-FUNC-001", "REQ-FUNC-002", "POV-003", "POV-004"])

    def test_discover_lists_long_families(self):
        self.assertIn("REQ-FUNC-NN (anywhere)", self.shard(rules("REQ-FUNC-001"), "--discover"))

    def test_near_miss_is_reported(self):
        out = self.shard(rules("REQ_FUNC_9", "LN-01a", "LN-01", "Name", "user_id_2") + "\n### LN_7: Title\n")
        self.assertEqual(re.findall(r"NEAR MISS (\S+) \(L(\d+)\)", out),
                         [("REQ_FUNC_9", "5"), ("LN-01a", "6"), ("LN_7", "11")])


class Force(ShardCase):
    def test_refuses_and_keeps_everything_when_a_file_is_handwritten(self):
        self.shard(rules("LN-01"))
        self.write("out/notes.md", "mine\n")
        self.write("out/INDEX.md", "# My own index\n")
        before = sorted(os.listdir(self.out))
        out = self.shard("## Other\n", "--force", ok=False)
        self.assertIn("notes.md", out)
        self.assertIn("INDEX.md", out)
        self.assertEqual(sorted(os.listdir(self.out)), before)
        self.assertEqual(self.read("notes.md"), "mine\n")

    def test_replaces_generated_files(self):
        self.shard(rules("LN-01"))
        self.shard("## Other\n", "--force")
        self.assertEqual(self.shard_files(), ["00-other.md"])

    def test_refuses_existing_shards_without_force(self):
        self.shard(rules("LN-01"))
        self.shard(rules("LN-01"), ok=False)


class Fences(ShardCase):
    def test_nested_fence_does_not_split(self):
        self.shard("## A\n\n````md\n```\n## x\n```\n## y\n````\n\n## B\n")
        self.assertEqual(self.shard_files(), ["00-a.md", "01-b.md"])

    def test_opening_fence_with_language_does_not_close(self):
        self.shard("## A\n\n~~~~md\n~~~~js\n## x\n~~~~\n\n## B\n")
        self.assertEqual(self.shard_files(), ["00-a.md", "01-b.md"])

    def test_unclosed_fence_is_reported(self):
        self.assertIn("fence opened at L3 is never closed", self.shard("## A\n\n```\n## B\n"))


class Output(ShardCase):
    def test_no_text_lost(self):
        with open(LOANS, encoding="utf-8", newline="") as f:
            loans = f.read()
        for text in (loans, "intro\r\n\r\n## Café\r\nno newline at end"):
            self.shard(text, "--force", "--max-lines", "40")
            bodies = "".join(self.read(f).split("\n", 1)[1] for f in self.shard_files())
            self.assertEqual(bodies, text)

    def test_id_map_points_at_the_right_lines(self):
        self.run_script(LOANS)
        with open(LOANS, encoding="utf-8") as f:
            source = f.read().split("\n")
        rows = re.findall(r"^\| (\S+) \|.*`([^`]+):(\d+)` \| L(\d+) \|", self.read("ID-MAP.md"), re.M)
        self.assertGreater(len(rows), 20)
        for rid, shard, shard_line, source_line in rows:
            self.assertIn(rid, source[int(source_line) - 1])
            self.assertIn(rid, self.read(shard).split("\n")[int(shard_line) - 1])

    def test_large_spec_is_fast(self):
        text = "".join(f"## S{s}\n\n" + "".join(f"| LN-{s * 8 + n} | text |\n" for n in range(8))
                       for s in range(3000))
        start = time.time()
        self.assertIn("IDs defined: 24000", self.shard(text))
        self.assertLess(time.time() - start, 10)  # about 20 s before the fix, about 2 s after


STATUS_SPEC = """## Articles

| Rule ID | Rule | Rule status | Code | Source |
|--|--|--|--|--|
| `ART-01.R1` | One | Confirmed | `src/a.ts:L1-L2`, `src/b.ts:L3` | L1 |
| ART-01.R2 | A \\| B | **observed** | `src/a.ts:L9` | none |
| ART-01.R3 | Three | | none | none |
| ART-01.R4 | Four | Confirmd | — | none |
| ART-01.R5 | Five | Rejected | | none |

## Plain

| Rule ID | Rule | Source |
|---|---|---|
| RSV-01 | No status column | L1 |

| Code | Meaning |
|---|---|
| BLK-001 | Not a rule |

### LN-01 — A requirement
"""


class RuleStatus(ShardCase):
    def records(self):
        return {r["id"]: r for r in json.loads(self.read("index.json"))["ids"]}

    def test_status_of_each_id(self):
        self.shard(STATUS_SPEC)
        self.assertEqual({k: r["status"] for k, r in self.records().items()}, {
            "ART-01.R1": "Confirmed", "ART-01.R2": "Observed", "ART-01.R3": "Question",
            "ART-01.R4": "Question", "ART-01.R5": "Rejected", "RSV-01": "Confirmed",
            "BLK-001": None, "LN-01": None})

    def test_blank_and_misspelt_status_warn(self):
        out = self.shard(STATUS_SPEC)
        self.assertEqual(re.findall(r"RULE STATUS (\S+) \(L(\d+)\)", out), [("ART-01.R3", "7"), ("ART-01.R4", "8")])
        self.assertIn("Rules: 2 Confirmed, 1 Observed, 2 Question, 1 Rejected", out)

    def test_status_header_variants(self):
        for name in ("RULE STATUS", "**Rule status**", "Rule-status (code)"):
            self.shard(f"## A\n\n| Rule ID | Rule | {name} |\n|---|---|---|\n| LN-01 | x | Observed |\n", "--force")
            self.assertEqual(self.records()["LN-01"]["status"], "Observed", name)

    def status_table(self, *values):
        return "| Rule ID | Rule | Status |\n|---|---|---|\n" + "".join(
            f"| LN-{n:02} | x | {v} |\n" for n, v in enumerate(values, 1))

    def test_status_column_with_the_wrong_name_never_confirms_an_unconfirmed_rule(self):
        out = self.shard("## A\n\n" + self.status_table(
            "**observed**", "Question", "Rejected", "", "Draft", "Confirmed", "Approved"))
        self.assertEqual([r["status"] for r in self.records().values()], ["Question"] * 5 + ["Confirmed"] * 2)
        self.assertEqual(re.findall(r"RULE STATUS (\S+)", out), [f"LN-{n:02}" for n in range(1, 7)])
        self.assertIn("Rules: 2 Confirmed, 5 Question", out)
        self.assertRegex(self.read("ID-MAP.md").replace("\r", ""), r"(?m)^\| LN-01 \|.*\| Question \|$")
        self.assertIn("2 Confirmed, 5 Question", self.read("INDEX.md"))

    def test_status_column_with_other_words_confirms_only_approved_rules(self):
        self.shard("## A\n\n" + self.status_table("Approved", "Draft", "Decision pending", "Deferred P1", ""))
        self.assertEqual([r["status"] for r in self.records().values()], ["Confirmed"] + ["Question"] * 4)

    def test_status_column_outside_a_rules_table_is_ignored(self):
        out = self.shard("## A\n\n| Code | Meaning | Status |\n|---|---|---|\n| BLK-001 | x | Draft |\n")
        self.assertIsNone(self.records()["BLK-001"]["status"])
        self.assertNotIn("RULE STATUS", out)

    def test_json_record(self):
        self.shard(STATUS_SPEC)
        data = json.loads(self.read("index.json"))
        self.assertEqual(data["format_version"], 1)
        self.assertEqual([s["file"] for s in data["shards"]], self.shard_files())
        self.assertEqual(self.records()["ART-01.R1"], {
            "id": "ART-01.R1", "text": "One", "status": "Confirmed", "source_line": 5,
            "shard": "00-articles.md", "shard_line": 6, "code": ["src/a.ts:L1-L2", "src/b.ts:L3"]})
        self.assertEqual(self.records()["ART-01.R2"]["text"], "A | B")
        self.assertEqual(self.records()["ART-01.R3"]["code"], [])

    def test_json_text_is_not_truncated(self):
        self.shard("## A\n\n| Rule ID | Rule |\n|---|---|\n| LN-01 | " + "long " * 50 + "|\n")
        self.assertEqual(self.records()["LN-01"]["text"], ("long " * 50).strip())

    def test_markdown_index_shows_status(self):
        self.shard(STATUS_SPEC)
        self.assertRegex(self.read("ID-MAP.md").replace("\r", ""), r"(?m)^\| ART-01\.R2 \| A / B \|.*\| L6 \| Observed \|$")
        self.assertIn("2 Confirmed, 1 Observed, 2 Question, 1 Rejected", self.read("INDEX.md"))

    def test_spec_without_status_column_keeps_its_markdown_format(self):
        self.shard(rules("LN-01"))
        self.assertIn("| LN-01 | text | `00-rules.md:6` | L5 |\n", self.read("ID-MAP.md").replace("\r", ""))
        self.assertNotIn("status", self.read("INDEX.md").lower())

    def test_force_replaces_own_json_but_not_another(self):
        self.shard(rules("LN-01"))
        self.shard(rules("LN-01"), "--force")
        self.write("out/index.json", "{}")
        self.assertIn("index.json", self.shard(rules("LN-01"), "--force", ok=False))
        self.assertEqual(self.read("index.json"), "{}")


if __name__ == "__main__":
    unittest.main()
