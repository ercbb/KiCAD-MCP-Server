#!/usr/bin/env python3
"""
Generate tool metadata JSON by merging Python tool schemas and TypeScript tool descriptions.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON_ROOT = ROOT / "python"
TOOLS_DIR = ROOT / "src" / "tools"
OUTPUT_PATH = ROOT / "config" / "tool-metadata.json"
OVERRIDES_PATH = ROOT / "config" / "tool-metadata-overrides.json"
MVP_MANIFEST_PATH = ROOT / "config" / "client-mvp-tools.json"


def load_python_tool_metadata() -> dict[str, dict[str, str]]:
    sys.path.insert(0, str(PYTHON_ROOT))
    module = importlib.import_module("schemas.tool_schemas")
    tool_schemas = getattr(module, "TOOL_SCHEMAS")
    metadata: dict[str, dict[str, str]] = {}
    for name, schema in tool_schemas.items():
        metadata[name] = {
            "title": schema.get("title") or name,
            "description": schema.get("description") or "",
        }
    return metadata


def load_ts_tool_metadata() -> dict[str, dict[str, str]]:
    metadata: dict[str, dict[str, str]] = {}
    pattern = re.compile(
        r'server\.tool\(\s*"(?P<name>[^"]+)"\s*,\s*(?:(?P<quote>`|")(?P<desc>.*?)(?P=quote)\s*,)?',
        re.S,
    )

    for path in TOOLS_DIR.glob("*.ts"):
        content = path.read_text()
        for match in pattern.finditer(content):
            name = match.group("name")
            desc = (match.group("desc") or "").strip()
            if desc:
                metadata[name] = {
                    "title": name,
                    "description": re.sub(r"\s+", " ", desc),
                }
    return metadata


def load_mvp_manifest_metadata() -> dict[str, dict[str, str]]:
    manifest = json.loads(MVP_MANIFEST_PATH.read_text())
    metadata: dict[str, dict[str, str]] = {}
    for tool in manifest["tools"]:
        summary = str(tool.get("summary") or "").strip()
        if summary:
            metadata[str(tool["tool_name"])] = {
                "title": str(tool["tool_name"]),
                "description": summary,
            }
    return metadata


def build_tool_metadata() -> dict[str, object]:
    python_metadata = load_python_tool_metadata()
    ts_metadata = load_ts_tool_metadata()
    manifest_metadata = load_mvp_manifest_metadata()
    overrides = json.loads(OVERRIDES_PATH.read_text())["tools"]

    combined = dict(python_metadata)
    for name, data in manifest_metadata.items():
        combined.setdefault(name, data)
        combined[name]["description"] = data["description"]
    for name, data in ts_metadata.items():
        combined.setdefault(name, data)
        if not combined[name].get("description"):
            combined[name]["description"] = data["description"]

    for name, data in overrides.items():
        combined[name] = {
            "title": data.get("title") or name,
            "description": data.get("description") or "",
        }

    return {
        "version": 1,
        "tools": dict(sorted(combined.items())),
    }


def main() -> int:
    output = build_tool_metadata()
    OUTPUT_PATH.write_text(json.dumps(output, indent=2) + "\n")
    print(f"Wrote {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
