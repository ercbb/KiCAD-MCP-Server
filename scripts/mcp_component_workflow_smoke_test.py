#!/usr/bin/env python3
"""
Run a component-placement workflow smoke test against the built TypeScript MCP server.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import parse_tool_text
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import WorkflowRunArtifacts


ROOT = Path(__file__).resolve().parents[1]


def extract_listed_footprints(text: str) -> list[str]:
    footprints: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            footprints.append(stripped[2:].strip())
    return footprints


def extract_search_results(text: str) -> list[str]:
    results: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("Found "):
            continue
        results.append(stripped.split(" - ", 1)[0].strip())
    return results


def run_component_workflow(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
    quiet: bool = False,
) -> None:
    ensure_stdio_prerequisites(entrypoint, require_pcbnew=True)

    artifacts = WorkflowRunArtifacts("component-workflow", artifacts_dir, keep_temp)
    success = False
    with ManagedServerSession(entrypoint, timeout, quiet=quiet) as session:
        temp_dir = str(artifacts.create_temp_dir(prefix="kicad-mcp-component-"))
        try:
            client = session.initialize_client("kicad-mcp-component-workflow-smoke")
            project_name = "component_workflow_smoke"
            expected_library = "Resistor_SMD"
            expected_footprint = "R_0603_1608Metric"
            selected_component_id = f"{expected_library}:{expected_footprint}"
            project = parse_tool_json(
                call_tool(
                    client,
                    "create_project",
                    {"path": temp_dir, "name": project_name},
                )
            )
            if not project.get("success"):
                raise RuntimeError(f"create_project failed: {project}")

            board_path = project.get("project", {}).get("boardPath")
            if not isinstance(board_path, str):
                raise RuntimeError(f"Missing board path: {project}")

            backend_info = parse_tool_json(call_tool(client, "get_backend_info"))
            if not backend_info.get("success"):
                raise RuntimeError(f"get_backend_info failed: {backend_info}")
            backend = backend_info.get("backend", "unknown")

            sized = parse_tool_json(
                call_tool(
                    client,
                    "set_board_size",
                    {"width": 40, "height": 30, "unit": "mm"},
                )
            )
            if not sized.get("success"):
                raise RuntimeError(f"set_board_size failed: {sized}")

            search_text = parse_tool_text(
                call_tool(
                    client,
                    "search_footprints",
                    {
                        "search_term": expected_footprint,
                        "library": expected_library,
                        "limit": 10,
                    },
                )
            )
            search_results = extract_search_results(search_text)
            if selected_component_id not in search_results:
                raise RuntimeError(
                    f"search_footprints did not return {selected_component_id}: {search_text}"
                )

            library_text = parse_tool_text(
                call_tool(
                    client,
                    "list_library_footprints",
                    {
                        "library_name": expected_library,
                        "filter": expected_footprint,
                        "limit": 10,
                    },
                )
            )
            listed_footprints = extract_listed_footprints(library_text)
            if expected_footprint not in listed_footprints:
                raise RuntimeError(
                    f"list_library_footprints did not include {expected_footprint}: {library_text}"
                )

            footprint_info_text = parse_tool_text(
                call_tool(
                    client,
                    "get_footprint_info",
                    {
                        "library_name": expected_library,
                        "footprint_name": expected_footprint,
                    },
                )
            )
            if (
                f"Footprint: {expected_footprint}" not in footprint_info_text
                or f"Library: {expected_library}" not in footprint_info_text
            ):
                raise RuntimeError(
                    f"get_footprint_info returned unexpected text: {footprint_info_text}"
                )

            placed = parse_tool_json(
                call_tool(
                    client,
                    "place_component",
                    {
                        "componentId": selected_component_id,
                        "reference": "R1",
                        "value": "10k",
                        "position": {"x": 10, "y": 10, "unit": "mm"},
                        "rotation": 90,
                        "layer": "F.Cu",
                    },
                )
            )
            if not placed.get("success"):
                raise RuntimeError(f"place_component failed: {placed}")

            moved = parse_tool_json(
                call_tool(
                    client,
                    "move_component",
                    {
                        "reference": "R1",
                        "position": {"x": 12, "y": 11, "unit": "mm"},
                    },
                )
            )
            if not moved.get("success"):
                raise RuntimeError(f"move_component failed: {moved}")

            rotated = parse_tool_json(
                call_tool(client, "rotate_component", {"reference": "R1", "angle": 180})
            )
            if not rotated.get("success"):
                raise RuntimeError(f"rotate_component failed: {rotated}")

            components = parse_tool_json(call_tool(client, "get_component_list"))
            if not components.get("success"):
                raise RuntimeError(f"get_component_list failed: {components}")

            refs = {component.get("reference") for component in components.get("components", [])}
            if "R1" not in refs:
                raise RuntimeError(f"Placed component R1 missing from list: {components}")

            saved = parse_tool_json(call_tool(client, "save_project"))
            if not saved.get("success"):
                raise RuntimeError(f"save_project failed: {saved}")

            if not Path(board_path).exists():
                raise RuntimeError("Board file missing after component workflow")

            if not quiet:
                print(
                    "Component workflow smoke test passed: "
                    f"project={project_name}, footprint={selected_component_id}, component=R1, "
                    f"board={Path(board_path).name}, backend={backend}."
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
        run_component_workflow(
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
