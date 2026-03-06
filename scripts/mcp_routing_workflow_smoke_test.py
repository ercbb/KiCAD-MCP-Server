#!/usr/bin/env python3
"""
Run a routing-oriented workflow smoke test against the built TypeScript MCP server.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import WorkflowRunArtifacts


ROOT = Path(__file__).resolve().parents[1]


def run_routing_workflow(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
    quiet: bool = False,
) -> None:
    ensure_stdio_prerequisites(
        entrypoint, require_pcbnew=True, require_kicad_cli=True
    )

    artifacts = WorkflowRunArtifacts("routing-workflow", artifacts_dir, keep_temp)
    success = False
    with ManagedServerSession(entrypoint, timeout, quiet=quiet) as session:
        temp_dir = str(artifacts.create_temp_dir(prefix="kicad-mcp-routing-"))
        try:
            client = session.initialize_client("kicad-mcp-routing-workflow-smoke")
            project_name = "routing_workflow_smoke"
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
                    {"width": 50, "height": 40, "unit": "mm"},
                )
            )
            if not sized.get("success"):
                raise RuntimeError(f"set_board_size failed: {sized}")

            net = parse_tool_json(call_tool(client, "add_net", {"name": "SIG1"}))
            if not net.get("success"):
                raise RuntimeError(f"add_net failed: {net}")

            gnd = parse_tool_json(call_tool(client, "add_net", {"name": "GND"}))
            if not gnd.get("success"):
                raise RuntimeError(f"add_net GND failed: {gnd}")

            trace = parse_tool_json(
                call_tool(
                    client,
                    "route_trace",
                    {
                        "start": {"x": 5, "y": 5, "unit": "mm"},
                        "end": {"x": 20, "y": 5, "unit": "mm"},
                        "layer": "F.Cu",
                        "width": 0.25,
                        "net": "SIG1",
                    },
                )
            )
            if not trace.get("success"):
                raise RuntimeError(f"route_trace failed: {trace}")

            via = parse_tool_json(
                call_tool(
                    client,
                    "add_via",
                    {
                        "position": {"x": 20, "y": 5, "unit": "mm"},
                        "net": "SIG1",
                    },
                )
            )
            if not via.get("success"):
                raise RuntimeError(f"add_via failed: {via}")

            copper_pour = parse_tool_json(
                call_tool(
                    client,
                    "add_copper_pour",
                    {
                        "layer": "F.Cu",
                        "net": "GND",
                        "clearance": 0.25,
                        "outline": [
                            {"x": 2, "y": 2},
                            {"x": 48, "y": 2},
                            {"x": 48, "y": 38},
                            {"x": 2, "y": 38},
                        ],
                    },
                )
            )
            if not copper_pour.get("success"):
                raise RuntimeError(f"add_copper_pour failed: {copper_pour}")

            if copper_pour.get("pour", {}).get("pointCount") != 4:
                raise RuntimeError(f"Unexpected copper pour payload: {copper_pour}")

            zone = parse_tool_json(
                call_tool(
                    client,
                    "add_zone",
                    {
                        "layer": "B.Cu",
                        "net": "GND",
                        "points": [
                            {"x": 5, "y": 5},
                            {"x": 20, "y": 5},
                            {"x": 20, "y": 15},
                            {"x": 5, "y": 15},
                        ],
                        "unit": "mm",
                        "clearance": 0.2,
                        "minWidth": 0.25,
                    },
                )
            )
            if not zone.get("success"):
                raise RuntimeError(f"add_zone failed: {zone}")

            if zone.get("pour", {}).get("pointCount") != 4:
                raise RuntimeError(f"Unexpected add_zone payload: {zone}")

            refill = parse_tool_json(call_tool(client, "refill_zones"))
            if backend == "swig":
                if refill.get("success"):
                    raise RuntimeError(f"refill_zones unexpectedly succeeded on SWIG: {refill}")
                if "disabled" not in str(refill.get("message", "")).lower():
                    raise RuntimeError(f"Unexpected SWIG refill_zones response: {refill}")
                if int(refill.get("zoneCount", 0)) < 1:
                    raise RuntimeError(f"Expected refill_zones to report zone count: {refill}")
            else:
                if not refill.get("success"):
                    raise RuntimeError(f"refill_zones failed on IPC: {refill}")

            nets = parse_tool_json(call_tool(client, "get_nets_list", {}))
            if not nets.get("success"):
                raise RuntimeError(f"get_nets_list failed: {nets}")
            net_names = {entry.get("name") for entry in nets.get("nets", [])}
            if "SIG1" not in net_names or "GND" not in net_names:
                raise RuntimeError(f"SIG1 missing from net list: {nets}")

            drc = parse_tool_json(call_tool(client, "run_drc"))
            if not drc.get("success"):
                raise RuntimeError(f"run_drc failed: {drc}")

            saved = parse_tool_json(call_tool(client, "save_project"))
            if not saved.get("success"):
                raise RuntimeError(f"save_project failed: {saved}")

            if not Path(board_path).exists():
                raise RuntimeError("Board file missing after routing workflow")

            if not quiet:
                print(
                    "Routing workflow smoke test passed: "
                    f"project={project_name}, nets=SIG1+GND, zones=2, board={Path(board_path).name}, backend={backend}."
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
        run_routing_workflow(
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
