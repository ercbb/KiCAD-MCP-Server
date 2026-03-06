#!/usr/bin/env python3
"""
Run an explicit IPC-mode workflow test against a running KiCad UI session.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites


def run_ipc_workflow(
    entrypoint: Path,
    timeout: float,
    quiet: bool = False,
    skip_if_unavailable: bool = False,
) -> int:
    ensure_stdio_prerequisites(entrypoint, require_kicad_cli=False)

    with ManagedServerSession(
        entrypoint,
        timeout,
        quiet=quiet,
        extra_env={"KICAD_BACKEND": "ipc"},
    ) as session:
        try:
            client = session.initialize_client("kicad-mcp-ipc-workflow-test")
        except Exception as exc:
            if skip_if_unavailable:
                message = str(exc)
                if session.stderr_lines:
                    message = f"{message}; stderr={''.join(session.stderr_lines).strip()}"
                print(f"IPC workflow test skipped: {message}")
                return 0
            raise

        backend_info = parse_tool_json(call_tool(client, "get_backend_info"))
        if not backend_info.get("success"):
            message = backend_info.get("errorDetails") or backend_info.get("message") or str(
                backend_info
            )
            if skip_if_unavailable:
                print(f"IPC workflow test skipped: {message}")
                return 0
            raise RuntimeError(f"get_backend_info failed: {backend_info}")

        if backend_info.get("backend") != "ipc":
            message = backend_info.get("reason") or backend_info.get("message") or str(
                backend_info
            )
            if skip_if_unavailable:
                print(f"IPC workflow test skipped: {message}")
                return 0
            raise RuntimeError(f"IPC backend not active: {message}")

        ui_info = parse_tool_json(call_tool(client, "check_kicad_ui"))
        if not ui_info.get("success"):
            raise RuntimeError(f"check_kicad_ui failed: {ui_info}")
        if not ui_info.get("running"):
            raise RuntimeError("KiCad UI is not running")

        board_info = parse_tool_json(call_tool(client, "get_board_info"))
        if not board_info.get("success"):
            raise RuntimeError(f"get_board_info failed: {board_info}")

        components = parse_tool_json(call_tool(client, "get_component_list"))
        if not components.get("success"):
            raise RuntimeError(f"get_component_list failed: {components}")

        nets = parse_tool_json(call_tool(client, "get_nets_list", {}))
        if not nets.get("success"):
            raise RuntimeError(f"get_nets_list failed: {nets}")

        board = board_info.get("board", {})
        board_name = Path(board.get("filename", "unknown")).name or "unknown"
        component_count = len(components.get("components", []))
        net_count = len(nets.get("nets", []))

        if not quiet:
            print(
                "IPC workflow test passed: "
                f"board={board_name}, components={component_count}, nets={net_count}, backend=ipc."
            )
        return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    add_standard_workflow_args(parser, include_artifacts=False)
    parser.add_argument(
        "--skip-if-unavailable",
        action="store_true",
        help="Exit successfully when IPC mode is unavailable instead of failing",
    )
    args = parser.parse_args()

    try:
        return run_ipc_workflow(
            Path(args.entrypoint),
            args.timeout,
            quiet=args.quiet,
            skip_if_unavailable=args.skip_if_unavailable,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
