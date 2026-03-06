#!/usr/bin/env python3
"""
Generate a markdown snapshot of the client-facing MVP tools.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "config" / "client-mvp-tools.json"
OUTPUT_PATH = ROOT / "docs" / "CLIENT_MVP_TOOLS.md"

STAGE_TITLES = {
    "project": "Project",
    "schematic": "Schematic",
    "pcb": "PCB",
    "verification": "Verification",
    "system": "System",
}


def build_mvp_doc() -> str:
    manifest = json.loads(MANIFEST_PATH.read_text())
    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for tool in manifest["tools"]:
        grouped[tool["stage"]].append(tool)

    lines = [
        "# Client MVP Tools",
        "",
        "Generated from `config/client-mvp-tools.json`.",
        "",
        f"Total tools: {len(manifest['tools'])}",
        "",
    ]

    for stage in ("project", "schematic", "pcb", "verification", "system"):
        tools = grouped.get(stage, [])
        if not tools:
            continue

        lines.append(f"## {STAGE_TITLES.get(stage, stage.title())}")
        lines.append("")
        lines.append("| Tool | Backend Command | Direct | Summary |")
        lines.append("| --- | --- | --- | --- |")
        for tool in tools:
            lines.append(
                f"| `{tool['tool_name']}` | `{tool['backend_command']}` | "
                f"{'yes' if tool.get('direct') else 'no'} | {tool.get('summary', '')} |"
            )
        lines.append("")
        if stage == "schematic":
            alias_tools = [
                tool
                for tool in tools
                if str(tool["tool_name"]) != str(tool["backend_command"])
            ]
            if alias_tools:
                lines.append("Preferred external name note:")
                lines.append("")
                for tool in alias_tools:
                    lines.append(
                        f"- Use `{tool['tool_name']}` in client prompts and integrations."
                    )
                    lines.append(
                        f"- `{tool['backend_command']}` remains as the backend/internal command name for compatibility."
                    )
                lines.append("")

    return "\n".join(lines) + "\n"


def main() -> int:
    OUTPUT_PATH.write_text(build_mvp_doc())
    print(f"Wrote {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
