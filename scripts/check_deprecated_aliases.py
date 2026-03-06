#!/usr/bin/env python3
"""
Validate that deprecated aliases are documented and preferred external names stay visible.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from mcp_stdio_smoke_test import DEFAULT_ENTRYPOINT, McpStdioClient, assert_success
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import start_server_process


EXPECTED_DEPRECATED = {
    "add_schematic_wire": "add_wire",
    "add_text": "add_board_text",
}
DEPRECATED_DOC_PATH = Path(__file__).resolve().parents[1] / "docs" / "DEPRECATED_ALIASES.md"


def run_check(entrypoint: Path, timeout: float) -> None:
    ensure_stdio_prerequisites(entrypoint, require_pcbnew=True)
    process = start_server_process(entrypoint)
    try:
        client = McpStdioClient(process)
        assert_success(
            client.request(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "clientInfo": {
                        "name": "kicad-mcp-deprecated-alias-check",
                        "version": "1.0.0",
                    },
                    "capabilities": {},
                },
            ),
            "initialize",
        )
        client.notify("notifications/initialized")

        result = assert_success(client.request("tools/list"), "tools/list")
        tools = result.get("tools", [])
        if not isinstance(tools, list):
            raise RuntimeError(f"Unexpected tools/list payload: {response}")

        tool_names = {
            tool.get("name")
            for tool in tools
            if isinstance(tool, dict) and isinstance(tool.get("name"), str)
        }

        doc_text = DEPRECATED_DOC_PATH.read_text(encoding="utf-8")

        for alias_name, replacement in EXPECTED_DEPRECATED.items():
            if replacement not in tool_names:
                raise RuntimeError(
                    f"Preferred replacement missing from external tools/list: {replacement}"
                )
            if f"`{alias_name}`" not in doc_text or f"`{replacement}`" not in doc_text:
                raise RuntimeError(
                    f"Deprecated alias mapping not documented: {alias_name} -> {replacement}"
                )

        print(
            "Deprecated alias check passed: "
            + ", ".join(
                f"{alias} -> {replacement}"
                for alias, replacement in sorted(EXPECTED_DEPRECATED.items())
            )
        )
    finally:
        try:
            if process.stdin:
                process.stdin.close()
        except OSError:
            pass

        if process.poll() is None:
            process.terminate()
            process.wait(timeout=timeout)


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--entrypoint", default=str(DEFAULT_ENTRYPOINT))
    parser.add_argument("--timeout", type=float, default=5.0)
    args = parser.parse_args()

    try:
        run_check(Path(args.entrypoint), args.timeout)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
