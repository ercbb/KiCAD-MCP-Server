#!/usr/bin/env python3
"""
Run a minimal board-oriented workflow smoke test against the built TypeScript MCP server.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import WorkflowRunArtifacts


ROOT = Path(__file__).resolve().parents[1]


def require_close(value: Any, expected: float, context: str, tolerance: float = 0.25) -> None:
    if not isinstance(value, (int, float)):
        raise RuntimeError(f"{context} expected numeric value, got: {value}")
    if abs(float(value) - expected) > tolerance:
        raise RuntimeError(
            f"{context} expected approximately {expected}, got {value} (tolerance {tolerance})"
        )


def run_board_workflow(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
    quiet: bool = False,
) -> None:
    ensure_stdio_prerequisites(entrypoint, require_pcbnew=True, require_kicad_cli=True)

    artifacts = WorkflowRunArtifacts("board-workflow", artifacts_dir, keep_temp)
    success = False
    extra_files: list[str] = []
    with ManagedServerSession(entrypoint, timeout, quiet=quiet) as session:
        temp_dir = str(artifacts.create_temp_dir(prefix="kicad-mcp-board-"))
        try:
            client = session.initialize_client("kicad-mcp-board-workflow-smoke")
            project_name = "board_workflow_smoke"
            create_project = parse_tool_json(
                call_tool(client, "create_project", {"path": temp_dir, "name": project_name})
            )
            if not create_project.get("success"):
                raise RuntimeError(f"create_project failed: {create_project}")

            created_paths = create_project.get("project", {})
            board_path = created_paths.get("boardPath")
            if not isinstance(board_path, str):
                raise RuntimeError(f"Missing board path: {create_project}")

            backend_info = parse_tool_json(call_tool(client, "get_backend_info"))
            if not backend_info.get("success"):
                raise RuntimeError(f"get_backend_info failed: {backend_info}")
            backend = backend_info.get("backend", "unknown")

            sized = parse_tool_json(
                call_tool(client, "set_board_size", {"width": 40, "height": 30, "unit": "mm"})
            )
            if not sized.get("success"):
                raise RuntimeError(f"set_board_size failed: {sized}")

            extents = parse_tool_json(call_tool(client, "get_board_extents", {"unit": "mm"}))
            if not extents.get("success"):
                raise RuntimeError(f"get_board_extents failed after set_board_size: {extents}")
            board_extents = extents.get("extents", {})
            require_close(board_extents.get("width"), 40, "rectangle extents width")
            require_close(board_extents.get("height"), 30, "rectangle extents height")

            variant_project = parse_tool_json(
                call_tool(client, "create_project", {"path": temp_dir, "name": "board_outline_variants"})
            )
            if not variant_project.get("success"):
                raise RuntimeError(f"variant create_project failed: {variant_project}")

            rounded = parse_tool_json(
                call_tool(
                    client,
                    "add_board_outline",
                    {
                        "shape": "rounded_rectangle",
                        "params": {
                            "x": 15,
                            "y": 10,
                            "width": 20,
                            "height": 10,
                            "cornerRadius": 2,
                            "unit": "mm",
                        },
                    },
                )
            )
            if not rounded.get("success"):
                raise RuntimeError(f"rounded add_board_outline failed: {rounded}")
            if rounded.get("outline", {}).get("shape") != "rounded_rectangle":
                raise RuntimeError(f"Unexpected rounded outline payload: {rounded}")

            rounded_extents = parse_tool_json(call_tool(client, "get_board_extents", {"unit": "mm"}))
            if not rounded_extents.get("success"):
                raise RuntimeError(
                    f"get_board_extents failed after rounded rectangle: {rounded_extents}"
                )
            rounded_box = rounded_extents.get("extents", {})
            require_close(rounded_box.get("width"), 20, "rounded rectangle extents width")
            require_close(rounded_box.get("height"), 10, "rounded rectangle extents height")

            polygon_project = parse_tool_json(
                call_tool(client, "create_project", {"path": temp_dir, "name": "board_outline_polygon"})
            )
            if not polygon_project.get("success"):
                raise RuntimeError(f"polygon create_project failed: {polygon_project}")

            polygon = parse_tool_json(
                call_tool(
                    client,
                    "add_board_outline",
                    {
                        "shape": "polygon",
                        "params": {
                            "x": 0,
                            "y": 0,
                            "points": [
                                {"x": 0, "y": 0},
                                {"x": 25, "y": 0},
                                {"x": 25, "y": 15},
                                {"x": 0, "y": 15},
                            ],
                            "unit": "mm",
                        },
                    },
                )
            )
            if not polygon.get("success"):
                raise RuntimeError(f"polygon add_board_outline failed: {polygon}")

            polygon_extents = parse_tool_json(call_tool(client, "get_board_extents", {"unit": "mm"}))
            if not polygon_extents.get("success"):
                raise RuntimeError(
                    f"get_board_extents failed after polygon outline: {polygon_extents}"
                )
            polygon_box = polygon_extents.get("extents", {})
            require_close(polygon_box.get("width"), 25, "polygon extents width")
            require_close(polygon_box.get("height"), 15, "polygon extents height")

            primary_project = parse_tool_json(call_tool(client, "open_project", {"filename": board_path}))
            if not primary_project.get("success"):
                raise RuntimeError(f"open_project failed when restoring primary board: {primary_project}")

            board_info = parse_tool_json(call_tool(client, "get_board_info"))
            if not board_info.get("success"):
                raise RuntimeError(f"get_board_info failed: {board_info}")
            board = board_info.get("board", {})
            if Path(board.get("filename", "")) != Path(board_path):
                raise RuntimeError(f"Unexpected board info filename: {board_info}")

            drc = parse_tool_json(call_tool(client, "run_drc"))
            if not drc.get("success"):
                raise RuntimeError(f"run_drc failed: {drc}")

            violations_file = drc.get("violationsFile")
            if not isinstance(violations_file, str) or not Path(violations_file).exists():
                raise RuntimeError(f"run_drc did not create violations file: {drc}")
            extra_files.append(violations_file)

            saved = parse_tool_json(call_tool(client, "save_project"))
            if not saved.get("success"):
                raise RuntimeError(f"save_project failed: {saved}")

            if not Path(board_path).exists():
                raise RuntimeError("Board file missing after board workflow")

            total_violations = drc.get("summary", {}).get("total", "unknown")
            if not quiet:
                print(
                    "Board workflow smoke test passed: "
                    f"project={project_name}, board={Path(board_path).name}, "
                    f"drc_violations={total_violations}, backend={backend}, "
                    "outlines=rectangle+rounded_rectangle+polygon."
                )
            success = True
        finally:
            preserved_path = artifacts.finalize(
                success=success,
                stderr_lines=list(session.stderr_lines),
                extra_files=extra_files,
            )
            if preserved_path and (not quiet or not success):
                print(f"Artifacts preserved at: {preserved_path}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser()
    add_standard_workflow_args(parser)
    args = parser.parse_args()

    try:
        run_board_workflow(
            Path(args.entrypoint),
            args.timeout,
            args.artifacts_dir,
            args.keep_temp,
            args.quiet,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=os.sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
