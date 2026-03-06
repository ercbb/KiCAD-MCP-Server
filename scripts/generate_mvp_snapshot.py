#!/usr/bin/env python3
"""
Generate a machine-readable compatibility snapshot for the 27 MVP tools.
"""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "config" / "client-mvp-tools.json"
TOOL_METADATA_PATH = ROOT / "config" / "tool-metadata.json"
OUTPUT_PATH = ROOT / "config" / "client-mvp-snapshot.json"


def build_mvp_snapshot() -> dict[str, object]:
    manifest = json.loads(MANIFEST_PATH.read_text())
    metadata = json.loads(TOOL_METADATA_PATH.read_text())["tools"]

    tools = []
    for tool in manifest["tools"]:
        tool_name = str(tool["tool_name"])
        meta = metadata.get(tool_name, {})
        tools.append(
            {
                "tool_name": tool_name,
                "backend_command": str(tool["backend_command"]),
                "direct": bool(tool.get("direct")),
                "stage": str(tool["stage"]),
                "summary": str(tool.get("summary") or ""),
                "title": str(meta.get("title") or tool_name),
                "description": str(meta.get("description") or tool.get("summary") or ""),
                "is_alias": tool_name != str(tool["backend_command"]),
            }
        )

    tools.sort(key=lambda entry: entry["tool_name"])
    return {
        "version": 1,
        "tool_count": len(tools),
        "tools": tools,
    }


def main() -> int:
    OUTPUT_PATH.write_text(json.dumps(build_mvp_snapshot(), indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
