import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dockerfile_audit import audit, main


class DockerfileAuditTests(unittest.TestCase):
    def test_valid_named_and_numeric_stages(self):
        text = "FROM python:3.12 AS build\nRUN python -m compileall .\nFROM scratch\nCOPY --from=build /out /app\nCOPY --from=0 /data /data\n"
        self.assertEqual(audit(text), [])

    def test_undefined_named_and_numeric_stage(self):
        findings = audit("FROM alpine AS base\nCOPY --from=missing /x /x\nCOPY --from=4 /x /x\n")
        self.assertEqual(len(findings), 2)

    def test_duplicate_alias_and_missing_from(self):
        findings = audit("FROM base AS build\nFROM other AS BUILD\n")
        self.assertTrue(any("duplicate stage alias" in item for item in findings))
        self.assertTrue(audit("RUN echo no base image"))

    def test_copy_from_current_or_future_stage_is_rejected(self):
        findings = audit("FROM alpine AS first\nCOPY --from=first /a /b\nFROM scratch AS later\nCOPY --from=later /a /b\n")
        self.assertEqual(sum("must be declared earlier" in item for item in findings), 2)

    def test_continuation_and_copy_equals(self):
        text = "FROM alpine \\\n+ AS base\nFROM scratch\nCOPY --from=base /a /b\n"
        self.assertEqual(audit(text), [])

    def test_cli_json_and_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Dockerfile"
            path.write_text("FROM alpine\nCOPY --from=unknown /a /b\n", encoding="utf-8")
            with patch("sys.stdout") as output:
                self.assertEqual(main([str(path), "--json"]), 1)
                report = json.loads("".join(call.args[0] for call in output.write.call_args_list))
            self.assertFalse(report["valid"])
            self.assertEqual(main([str(Path(tmp) / "missing")]), 2)


if __name__ == "__main__":
    unittest.main()
