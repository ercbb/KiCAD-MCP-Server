#!/usr/bin/env python3
"""
Generate Python-side MVP alias metadata from the client MVP manifest.
"""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "config" / "client-mvp-tools.json"
OUTPUT_PATH = ROOT / "python" / "schemas" / "generated_mvp_metadata.py"


def build_python_mvp_metadata() -> str:
    manifest = json.loads(MANIFEST_PATH.read_text())
    alias_entries = []

    for tool in manifest["tools"]:
        tool_name = str(tool["tool_name"])
        backend_command = str(tool["backend_command"])
        if tool_name == backend_command:
            continue
        alias_entries.append(
            {
                "tool_name": tool_name,
                "backend_command": backend_command,
                "summary": str(tool.get("summary") or "").strip(),
            }
        )

    alias_entries.sort(key=lambda entry: entry["tool_name"])

    lines = [
        '"""Generated from config/client-mvp-tools.json. Do not edit by hand."""',
        "",
        "MVP_TOOL_ALIASES = {",
    ]
    for entry in alias_entries:
        lines.append(
            f'    "{entry["tool_name"]}": "{entry["backend_command"]}",'
        )
    lines.extend(["}", "", "MVP_TOOL_SUMMARIES = {"])
    for entry in alias_entries:
        summary = entry["summary"].replace("\\", "\\\\").replace('"', '\\"')
        lines.append(f'    "{entry["tool_name"]}": "{summary}",')
    lines.extend(["}", ""])
    return "\n".join(lines)


def main() -> int:
    OUTPUT_PATH.write_text(build_python_mvp_metadata(), encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
