#!/usr/bin/env python3
"""
Run a non-network local-library workflow smoke test against the built TypeScript MCP server.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import parse_tool_text
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import WorkflowRunArtifacts


def extract_listed_footprints(text: str) -> list[str]:
    return [
        line.strip()[2:].strip()
        for line in text.splitlines()
        if line.strip().startswith("- ")
    ]


def run_local_library_workflow(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
    quiet: bool = False,
) -> None:
    ensure_stdio_prerequisites(entrypoint, require_pcbnew=True)

    artifacts = WorkflowRunArtifacts("local-library-workflow", artifacts_dir, keep_temp)
    success = False
    with ManagedServerSession(entrypoint, timeout, quiet=quiet) as session:
        temp_dir = str(artifacts.create_temp_dir(prefix="kicad-mcp-local-lib-"))
        try:
            client = session.initialize_client("kicad-mcp-local-library-workflow-smoke")
            project_name = "local_library_workflow_smoke"
            footprint_library_name = "LocalMcpFp"
            footprint_name = "R_Local_0603"
            symbol_library_name = "LocalMcpSym"
            symbol_name = "LocalRegulator"
            footprint_ref = f"{footprint_library_name}:{footprint_name}"
            symbol_ref = f"{symbol_library_name}:{symbol_name}"

            project = parse_tool_json(
                call_tool(client, "create_project", {"path": temp_dir, "name": project_name})
            )
            if not project.get("success"):
                raise RuntimeError(f"create_project failed: {project}")

            board_path = project.get("project", {}).get("boardPath")
            if not isinstance(board_path, str):
                raise RuntimeError(f"Missing board path: {project}")
            project_dir = Path(board_path).parent
            project_file = project_dir / f"{project_name}.kicad_pro"
            if not project_file.exists():
                raise RuntimeError(f"Project file missing: {project_file}")

            backend_info = parse_tool_json(call_tool(client, "get_backend_info"))
            if not backend_info.get("success"):
                raise RuntimeError(f"get_backend_info failed: {backend_info}")
            backend = backend_info.get("backend", "unknown")

            footprint_library_path = project_dir / f"{footprint_library_name}.pretty"
            created_footprint = parse_tool_json(
                call_tool(
                    client,
                    "create_footprint",
                    {
                        "libraryPath": str(footprint_library_path),
                        "name": footprint_name,
                        "description": "Project-local test footprint",
                        "tags": "local regression resistor 0603",
                        "pads": [
                            {
                                "number": "1",
                                "type": "smd",
                                "shape": "rect",
                                "at": {"x": -0.8, "y": 0},
                                "size": {"w": 0.9, "h": 0.95},
                            },
                            {
                                "number": "2",
                                "type": "smd",
                                "shape": "rect",
                                "at": {"x": 0.8, "y": 0},
                                "size": {"w": 0.9, "h": 0.95},
                            },
                        ],
                        "courtyard": {"x1": -1.7, "y1": -0.9, "x2": 1.7, "y2": 0.9},
                        "fabLayer": {"x1": -0.8, "y1": -0.4, "x2": 0.8, "y2": 0.4},
                        "overwrite": True,
                    },
                )
            )
            if not created_footprint.get("success"):
                raise RuntimeError(f"create_footprint failed: {created_footprint}")

            registered_footprint_library = parse_tool_json(
                call_tool(
                    client,
                    "register_footprint_library",
                    {
                        "libraryPath": str(footprint_library_path),
                        "libraryName": footprint_library_name,
                        "scope": "project",
                        "projectPath": str(project_file),
                    },
                )
            )
            if not registered_footprint_library.get("success"):
                raise RuntimeError(
                    f"register_footprint_library failed: {registered_footprint_library}"
                )

            libraries_text = parse_tool_text(call_tool(client, "list_libraries"))
            if footprint_library_name not in libraries_text:
                raise RuntimeError(
                    f"list_libraries did not include {footprint_library_name}: {libraries_text}"
                )

            footprint_search_text = parse_tool_text(
                call_tool(
                    client,
                    "search_footprints",
                    {"search_term": footprint_name, "library": footprint_library_name, "limit": 10},
                )
            )
            if footprint_ref not in footprint_search_text:
                raise RuntimeError(
                    f"search_footprints did not return {footprint_ref}: {footprint_search_text}"
                )

            footprint_list_text = parse_tool_text(
                call_tool(
                    client,
                    "list_library_footprints",
                    {"library_name": footprint_library_name, "filter": footprint_name, "limit": 10},
                )
            )
            if footprint_name not in extract_listed_footprints(footprint_list_text):
                raise RuntimeError(
                    f"list_library_footprints missing {footprint_name}: {footprint_list_text}"
                )

            footprint_info_text = parse_tool_text(
                call_tool(
                    client,
                    "get_footprint_info",
                    {"library_name": footprint_library_name, "footprint_name": footprint_name},
                )
            )
            if f"Footprint: {footprint_name}" not in footprint_info_text:
                raise RuntimeError(
                    f"get_footprint_info returned unexpected text: {footprint_info_text}"
                )

            symbol_library_path = project_dir / f"{symbol_library_name}.kicad_sym"
            created_symbol = parse_tool_json(
                call_tool(
                    client,
                    "create_symbol",
                    {
                        "libraryPath": str(symbol_library_path),
                        "name": symbol_name,
                        "referencePrefix": "U",
                        "description": "Project-local test symbol",
                        "footprint": footprint_ref,
                        "keywords": "local regression symbol",
                        "pins": [
                            {"name": "IN", "number": "1", "type": "input", "at": {"x": -5.08, "y": 2.54, "angle": 0}},
                            {"name": "OUT", "number": "2", "type": "output", "at": {"x": 5.08, "y": 2.54, "angle": 180}},
                            {"name": "GND", "number": "3", "type": "power_in", "at": {"x": 0, "y": -5.08, "angle": 90}},
                        ],
                        "rectangles": [{"x1": -2.54, "y1": 5.08, "x2": 2.54, "y2": -2.54}],
                        "overwrite": True,
                    },
                )
            )
            if not created_symbol.get("success"):
                raise RuntimeError(f"create_symbol failed: {created_symbol}")

            raw_symbol_list = parse_tool_json(
                call_tool(client, "list_symbols_in_library", {"libraryPath": str(symbol_library_path)})
            )
            if symbol_name not in raw_symbol_list.get("symbols", []):
                raise RuntimeError(f"list_symbols_in_library missing {symbol_name}: {raw_symbol_list}")

            registered_symbol_library = parse_tool_json(
                call_tool(
                    client,
                    "register_symbol_library",
                    {
                        "libraryPath": str(symbol_library_path),
                        "libraryName": symbol_library_name,
                        "scope": "project",
                        "projectPath": str(project_file),
                    },
                )
            )
            if not registered_symbol_library.get("success"):
                raise RuntimeError(
                    f"register_symbol_library failed: {registered_symbol_library}"
                )

            symbol_libraries_text = parse_tool_text(call_tool(client, "list_symbol_libraries"))
            if symbol_library_name not in symbol_libraries_text:
                raise RuntimeError(
                    f"list_symbol_libraries did not include {symbol_library_name}: {symbol_libraries_text}"
                )

            symbol_search_text = parse_tool_text(
                call_tool(
                    client,
                    "search_symbols",
                    {"query": symbol_name, "library": symbol_library_name, "limit": 10},
                )
            )
            if symbol_ref not in symbol_search_text:
                raise RuntimeError(
                    f"search_symbols did not return {symbol_ref}: {symbol_search_text}"
                )

            library_symbol_list_text = parse_tool_text(
                call_tool(client, "list_library_symbols", {"library": symbol_library_name})
            )
            if f"- {symbol_name}" not in library_symbol_list_text:
                raise RuntimeError(
                    f"list_library_symbols missing {symbol_name}: {library_symbol_list_text}"
                )

            symbol_info_text = parse_tool_text(call_tool(client, "get_symbol_info", {"symbol": symbol_ref}))
            if symbol_ref not in symbol_info_text or f"Footprint: {footprint_ref}" not in symbol_info_text:
                raise RuntimeError(f"get_symbol_info returned unexpected text: {symbol_info_text}")

            sized = parse_tool_json(
                call_tool(client, "set_board_size", {"width": 40, "height": 30, "unit": "mm"})
            )
            if not sized.get("success"):
                raise RuntimeError(f"set_board_size failed: {sized}")

            placed = parse_tool_json(
                call_tool(
                    client,
                    "place_component",
                    {
                        "boardPath": board_path,
                        "componentId": footprint_ref,
                        "reference": "R1",
                        "value": "4k7",
                        "position": {"x": 10, "y": 10, "unit": "mm"},
                        "rotation": 0,
                        "layer": "F.Cu",
                    },
                )
            )
            if not placed.get("success"):
                raise RuntimeError(f"place_component failed: {placed}")

            components = parse_tool_json(call_tool(client, "get_component_list"))
            if not components.get("success"):
                raise RuntimeError(f"get_component_list failed: {components}")
            refs = {component.get("reference") for component in components.get("components", [])}
            if "R1" not in refs:
                raise RuntimeError(f"Placed component R1 missing from list: {components}")

            saved = parse_tool_json(call_tool(client, "save_project"))
            if not saved.get("success"):
                raise RuntimeError(f"save_project failed: {saved}")

            if not quiet:
                print(
                    "Local library workflow smoke test passed: "
                    f"project={project_name}, footprint={footprint_ref}, symbol={symbol_ref}, "
                    f"component=R1, backend={backend}."
                )
            success = True
        finally:
            preserved_path = artifacts.finalize(
                success=success,
                stderr_lines=list(session.stderr_lines),
            )
            if preserved_path and (not quiet or not success):
                print(f"Artifacts preserved at: {preserved_path}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser()
    add_standard_workflow_args(parser)
    args = parser.parse_args()

    try:
        run_local_library_workflow(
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
