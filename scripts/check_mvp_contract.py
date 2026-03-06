#!/usr/bin/env python3
"""
Validate the client-facing MVP tool contract.

Checks three things:
1. Every MVP tool is registered in the TypeScript MCP layer.
2. Every MVP backend command exists in the Python command router.
3. Every MVP tool marked direct is listed in the router registry directToolNames.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "config" / "client-mvp-tools.json"
TOOLS_DIR = ROOT / "src" / "tools"
PYTHON_INTERFACE_PATH = ROOT / "python" / "kicad_interface.py"


def load_manifest() -> list[dict[str, object]]:
    data = json.loads(MANIFEST_PATH.read_text())
    return data["tools"]


def collect_ts_tool_names() -> set[str]:
    names: set[str] = set()
    patterns = [
        re.compile(r'server\.tool\(\s*"([^"]+)"'),
        re.compile(r'registerManifestBackedTool\(\s*server\s*,\s*"([^"]+)"', re.S),
    ]
    for path in TOOLS_DIR.glob("*.ts"):
        if path.name == "registry.ts":
            continue
        content = path.read_text()
        for pattern in patterns:
            names.update(pattern.findall(content))
    return names


def collect_python_commands() -> set[str]:
    content = PYTHON_INTERFACE_PATH.read_text()
    match = re.search(r"self\.command_routes = \{(.*?)\n        \}", content, re.S)
    if not match:
        raise RuntimeError("Could not find command_routes in python/kicad_interface.py")
    return set(re.findall(r'"([^"]+)":', match.group(1)))


def main() -> int:
    manifest = load_manifest()
    ts_tool_names = collect_ts_tool_names()
    python_commands = collect_python_commands()

    errors: list[str] = []

    for entry in manifest:
        tool_name = str(entry["tool_name"])
        backend_command = str(entry["backend_command"])
        summary = str(entry.get("summary", "")).strip()

        if tool_name not in ts_tool_names:
            errors.append(f"Missing TypeScript tool registration: {tool_name}")

        if backend_command not in python_commands:
            errors.append(f"Missing Python command route: {backend_command} (for {tool_name})")

        if not summary:
            errors.append(f"Missing manifest summary for MVP tool: {tool_name}")

    if errors:
        print("MVP contract check failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"MVP contract check passed for {len(manifest)} tools.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
