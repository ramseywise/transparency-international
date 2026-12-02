#!/usr/bin/env python3
"""Block edits to raw data and downloaded sources.

Runs before Edit, Write and NotebookEdit. A file is protected when it already
exists and sits under a raw folder: a study's data/raw/ (unfccc/data/raw/) or a
study's literature library raw/ (unfccc/literature/raw/pdfs/<topic>/ and pages/<topic>/).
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
study_raw = ("data", "raw") in zip(parts, parts[1:])
library_raw = ("literature", "raw") in zip(parts, parts[1:])
if study_raw or library_raw:
    print(
        f"Blocked: {path} is a raw file and must not be changed. "
        "Write what is made from it to the processed folder beside it instead "
        "(a study's data/processed/, a library's processed/).",
        file=sys.stderr,
    )
    sys.exit(2)
sys.exit(0)
