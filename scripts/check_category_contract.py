#!/usr/bin/env python3
"""
Validate tool category coverage against TypeScript tool registrations.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "src" / "tools"
MVP_MANIFEST_PATH = ROOT / "config" / "client-mvp-tools.json"
CATEGORIES_PATH = ROOT / "config" / "tool-categories.json"
TOOL_METADATA_PATH = ROOT / "config" / "tool-metadata.json"
ROUTER_TOOLS = {
    "list_tool_categories",
    "get_category_tools",
    "execute_tool",
    "search_tools",
}


def collect_ts_tool_names() -> set[str]:
    names: set[str] = set()
    patterns = [
        re.compile(r'server\.tool\(\s*"([^"]+)"'),
        re.compile(r'registerManifestBackedTool\(\s*server\s*,\s*"([^"]+)"', re.S),
    ]
    for path in TOOLS_DIR.glob("*.ts"):
        content = path.read_text()
        for pattern in patterns:
            names.update(pattern.findall(content))
    return names


def load_direct_tool_names() -> set[str]:
    manifest = json.loads(MVP_MANIFEST_PATH.read_text())
    return {tool["tool_name"] for tool in manifest["tools"] if tool.get("direct")}


def load_categories() -> list[dict[str, object]]:
    config = json.loads(CATEGORIES_PATH.read_text())
    return config["categories"]


def load_tool_metadata_names() -> set[str]:
    config = json.loads(TOOL_METADATA_PATH.read_text())
    return set(config["tools"].keys())


def main() -> int:
    ts_tools = collect_ts_tool_names()
    direct_tools = load_direct_tool_names()
    categories = load_categories()
    metadata_names = load_tool_metadata_names()

    errors: list[str] = []
    categorized_tools: list[str] = []
    category_names: set[str] = set()

    for category in categories:
        name = str(category["name"])
        if name in category_names:
            errors.append(f"Duplicate category name: {name}")
        category_names.add(name)

        tools = [str(tool) for tool in category["tools"]]
        for tool in tools:
            categorized_tools.append(tool)
            if tool not in ts_tools:
                errors.append(f"Unknown tool in category '{name}': {tool}")

    duplicates = sorted({tool for tool in categorized_tools if categorized_tools.count(tool) > 1})
    for tool in duplicates:
        errors.append(f"Tool appears in multiple categories: {tool}")

    expected = ts_tools - ROUTER_TOOLS
    missing = sorted(expected - set(categorized_tools))
    for tool in missing:
        errors.append(f"Uncategorized tool: {tool}")

    extra = sorted(set(categorized_tools) - expected)
    for tool in extra:
        errors.append(f"Categorized tool is not a client tool: {tool}")

    direct_missing = sorted(direct_tools - set(categorized_tools))
    for tool in direct_missing:
        errors.append(f"Direct tool missing from category config: {tool}")

    metadata_missing = sorted(expected - metadata_names)
    for tool in metadata_missing:
        errors.append(f"Tool missing metadata: {tool}")

    if errors:
        print("Category contract check failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        f"Category contract check passed for {len(categories)} categories and {len(expected)} client tools."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
