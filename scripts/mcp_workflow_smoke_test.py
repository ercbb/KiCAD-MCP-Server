#!/usr/bin/env python3
"""
Run a minimal end-to-end workflow smoke test against the built TypeScript MCP server.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import parse_tool_text
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import run_smoke_test
from mcp_stdio_smoke_test import WorkflowRunArtifacts


def run_workflow(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
    quiet: bool = False,
) -> None:
    ensure_stdio_prerequisites(
        entrypoint, require_pcbnew=True, require_schematic_deps=True
    )
    run_smoke_test(entrypoint, timeout, quiet=quiet)

    artifacts = WorkflowRunArtifacts("workflow-smoke", artifacts_dir, keep_temp)
    success = False
    with ManagedServerSession(entrypoint, timeout, quiet=quiet) as session:
        temp_dir = str(artifacts.create_temp_dir(prefix="kicad-mcp-workflow-"))
        try:
            client = session.initialize_client("kicad-mcp-workflow-smoke")
            project_name = "workflow_smoke"

            create_project = parse_tool_json(
                call_tool(
                    client,
                    "create_project",
                    {"path": temp_dir, "name": project_name},
                )
            )
            if not create_project.get("success"):
                raise RuntimeError(f"create_project failed: {create_project}")

            project_info = parse_tool_json(call_tool(client, "get_project_info"))
            project = project_info.get("project", {})
            if project.get("name") != project_name:
                raise RuntimeError(f"Unexpected project info: {project_info}")

            backend_info = parse_tool_json(call_tool(client, "get_backend_info"))
            if not backend_info.get("success"):
                raise RuntimeError(f"get_backend_info failed: {backend_info}")
            backend = backend_info.get("backend", "unknown")

            created_paths = create_project.get("project", {})
            schematic_path = created_paths.get("schematicPath")
            board_path = created_paths.get("boardPath")
            if not isinstance(schematic_path, str) or not isinstance(board_path, str):
                raise RuntimeError(f"Missing created project paths: {create_project}")

            add_component_text = parse_tool_text(
                call_tool(
                    client,
                    "add_schematic_component",
                    {
                        "schematicPath": schematic_path,
                        "symbol": "Device:R",
                        "reference": "R1",
                        "value": "10k",
                        "position": {"x": 100, "y": 100},
                    },
                )
            )
            if "Successfully added R1" not in add_component_text:
                raise RuntimeError(
                    f"add_schematic_component returned unexpected text: {add_component_text}"
                )

            netlist_text = parse_tool_text(
                call_tool(client, "generate_netlist", {"schematicPath": schematic_path})
            )
            if "R1" not in netlist_text:
                raise RuntimeError(f"Generated netlist does not mention R1: {netlist_text}")

            board_info = parse_tool_json(call_tool(client, "get_board_info"))
            if not board_info.get("success"):
                raise RuntimeError(f"get_board_info failed: {board_info}")

            save_project = parse_tool_json(call_tool(client, "save_project"))
            if not save_project.get("success"):
                raise RuntimeError(f"save_project failed: {save_project}")

            if not Path(board_path).exists() or not Path(schematic_path).exists():
                raise RuntimeError(
                    "Expected project files do not exist after workflow execution"
                )

            if not quiet:
                print(
                    "Workflow smoke test passed: "
                    f"project={project_name}, schematic=R1 added, board={Path(board_path).name}, backend={backend}."
                )
            success = True
        finally:
            preserved_path = artifacts.finalize(
                success=success,
                stderr_lines=list(session.stderr_lines),
            )
            if preserved_path:
                if not quiet or not success:
                    print(f"Artifacts preserved at: {preserved_path}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser()
    add_standard_workflow_args(parser)
    args = parser.parse_args()

    try:
        run_workflow(
            Path(args.entrypoint),
            args.timeout,
            args.artifacts_dir,
            args.keep_temp,
            args.quiet,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
