"""Check Dockerfile FROM stages and COPY --from references without building."""
from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from pathlib import Path

ALIAS = re.compile(r"^[A-Za-z0-9_.-]+$")


def logical_lines(text: str) -> list[tuple[int, str]]:
    result: list[tuple[int, str]] = []
    pending = ""
    start = 0
    for number, line in enumerate(text.splitlines(), 1):
        if not pending:
            start = number
        part = line.split("#", 1)[0].rstrip()
        if part.endswith("\\"):
            pending += part[:-1] + " "
        else:
            combined = (pending + part).strip()
            if combined:
                result.append((start, combined))
            pending = ""
    if pending.strip():
        result.append((start, pending.strip()))
    return result


def audit(text: str) -> list[str]:
    findings: list[str] = []
    stages: list[str | None] = []
    aliases: dict[str, int] = {}
    copies: list[tuple[int, str, int]] = []
    for line_no, line in logical_lines(text):
        try:
            tokens = shlex.split(line, posix=True)
        except ValueError as exc:
            findings.append(f"line {line_no}: invalid quoting: {exc}")
            continue
        if not tokens:
            continue
        instruction = tokens[0].upper()
        args = tokens[1:]
        if instruction == "FROM":
            i = 0
            while i < len(args) and args[i].startswith("--"):
                i += 1
            if len(args) <= i:
                findings.append(f"line {line_no}: FROM is missing an image")
                continue
            as_positions = [j for j, value in enumerate(args) if value.upper() == "AS"]
            alias = None
            if as_positions:
                pos = as_positions[0]
                if pos + 1 >= len(args) or pos + 2 != len(args):
                    findings.append(f"line {line_no}: FROM AS requires exactly one stage alias")
                else:
                    alias = args[pos + 1]
                    if not ALIAS.fullmatch(alias):
                        findings.append(f"line {line_no}: invalid stage alias: {alias}")
                    elif alias.casefold() in aliases:
                        findings.append(f"line {line_no}: duplicate stage alias: {alias}")
                    else:
                        aliases[alias.casefold()] = len(stages)
            stages.append(alias)
        elif instruction == "COPY":
            value = None
            for i, token in enumerate(args):
                if token.startswith("--from="):
                    value = token.split("=", 1)[1]
                elif token == "--from" and i + 1 < len(args):
                    value = args[i + 1]
            if value is not None:
                copies.append((line_no, value, max(0, len(stages) - 1)))
    for line_no, source, current_stage in copies:
        if source.isdigit():
            if int(source) >= current_stage:
                findings.append(f"line {line_no}: COPY --from stage index {source} is not defined before this stage")
        elif source.casefold() in aliases:
            if aliases[source.casefold()] >= current_stage:
                findings.append(f"line {line_no}: COPY --from stage {source} must be declared earlier")
        elif "/" not in source and "." not in source and "$" not in source and ALIAS.fullmatch(source):
            findings.append(f"line {line_no}: COPY --from stage alias '{source}' is not defined (external image names may need a registry/path component)")
    if not stages:
        findings.append("Dockerfile has no FROM instruction")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Dockerfile build-stage references; does not invoke Docker.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        text = args.file.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        print(f"ERROR: cannot read Dockerfile: {exc}", file=sys.stderr)
        return 2
    findings = audit(text)
    if args.json:
        print(json.dumps({"file": str(args.file), "findings": findings, "valid": not findings}, ensure_ascii=False, indent=2))
    elif findings:
        for item in findings:
            print(f"ERROR: {item}")
    else:
        print("OK: Dockerfile stage references are consistent")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
