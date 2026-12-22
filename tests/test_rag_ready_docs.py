import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "skills/rag-ready-docs/scripts/chunks.py"

GOOD = """---
doc_type: policy
tags: [returns, shipping]
---
# Acme Returns

## Conditions

<!-- chunk: return-window -->
### How long is the return window?

Acme customers can return a product within 14 days.

```sh
# not a heading
<!-- chunk: not-a-marker -->
```

## Costs

<!-- chunk: return-cost -->
### Who pays for return shipping?

Acme pays when the product is faulty. The customer pays otherwise.
"""


class ChunksTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def write(self, name, text):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path

    def run_script(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8")

    def check(self, text):
        return self.run_script("check", self.write("doc.md", text))

    def test_export(self):
        doc = self.write("doc.md", GOOD)
        result = self.run_script("export", doc)
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [json.loads(line) for line in
                (self.dir / "doc.chunks.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["id"] for r in rows], ["doc#return-window", "doc#return-cost"])
        self.assertEqual(rows[0]["metadata"], {"doc_type": "policy", "tags": ["returns", "shipping"]})
        self.assertEqual(rows[1]["section"], "Acme Returns > Costs")
        self.assertIn("not-a-marker", rows[0]["text"])
        self.assertNotIn("Costs", rows[0]["text"])

    def test_errors_stop_export(self):
        doc = self.write("doc.md", "# T\nstray\n<!-- chunk: a -->\n## A\nx\n<!-- chunk: a -->\ny\n")
        result = self.run_script("export", doc)
        self.assertEqual(result.returncode, 1)
        for message in ("outside any chunk", "already used", "no heading"):
            self.assertIn(message, result.stderr)
        self.assertFalse((self.dir / "doc.chunks.jsonl").exists())

    def test_pointer_warnings(self):
        far = self.check("# T\n<!-- chunk: a -->\n## A\nAcme works as mentioned above.\n")
        self.assertIn("may point outside", far.stderr)
        near = self.check("# T\n<!-- chunk: a -->\n## A\nAşağıdaki tablo süreleri verir.\n\n| a |\n|---|\n| 1 |\n")
        self.assertNotIn("may point outside", near.stderr)

    def test_table_and_duplicate_warnings(self):
        body = "Acme rows follow here.\n\n| a | b |\n| c | d |\n"
        result = self.check(f"# T\n<!-- chunk: a -->\n## A\n{body}<!-- chunk: b -->\n## B\n{body}")
        self.assertIn("without a header row", result.stderr)
        self.assertIn("nearly the same", result.stderr)

    def test_empty_table_cells(self):
        def table(*rows):
            return self.check("# T\n<!-- chunk: a -->\n## A\nAcme plans.\n\n| | Pro |\n|---|---|\n"
                              + "\n".join(rows) + "\n").stderr
        for row in ("| 4G | |", "| | yes |", "| 4G |   |", "|| yes |"):
            self.assertIn("empty table cell", table("| Wi-Fi | yes |", row), row)
        # An empty corner in the header and an escaped pipe are fine.
        self.assertNotIn("empty table cell", table("| Wi-Fi | yes |", r"| a \| b | none |"))

    def test_questions(self):
        self.write("doc.questions.jsonl",
                   '{"question": "can I send it back", "chunks": ["doc#missing"]}\n')
        result = self.check(GOOD)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no chunk with id 'doc#missing'", result.stderr)

    def test_compare(self):
        source = self.write("source.md", "## 7.2 Limits\nMax 30 days, `MAX_DAYS`, 1,5 kg.\n")
        doc = self.write("new.md", "# T\nMax 1.5 kg.\n")
        result = self.run_script("compare", source, doc)
        self.assertIn("30, `MAX_DAYS`", result.stdout)
        self.assertNotIn("7.2", result.stdout.split("|")[0])
        self.assertNotIn("1,5,", result.stdout)


if __name__ == "__main__":
    unittest.main()
