#!/usr/bin/env python3
"""Block edits to raw data and downloaded sources.

Runs before Edit, Write and NotebookEdit. A file is protected when it already
exists and sits under a raw folder: data/raw/, or a study's literature library raw/
(data/literature/<study>-literature/raw/pdfs/ and pages/; the older <study>/literature/raw/ too).
New files and anything outside those folders are allowed.
"""
import json
import os
import sys

try:
    payload = json.load(sys.stdin)
except ValueError:
    sys.exit(0)

tool_input = payload.get("tool_input") or {}
path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
if not path or not os.path.exists(path):
    sys.exit(0)

parts = os.path.abspath(path).split(os.sep)
study_raw = ("data", "raw") in zip(parts, parts[1:], strict=False)
library_raw = any(b == "raw" and (a == "literature" or a.endswith("-literature")) for a, b in zip(parts, parts[1:], strict=False))
if study_raw or library_raw:
    print(
        f"Blocked: {path} is a raw file and must not be changed. "
        "Write what is made from it to the processed folder beside it instead "
        "(data/processed/, a library's processed/).",
        file=sys.stderr,
    )
    sys.exit(2)
sys.exit(0)
