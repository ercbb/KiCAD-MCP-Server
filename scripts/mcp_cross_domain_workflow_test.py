#!/usr/bin/env python3
"""
Run a cross-domain regression covering schematic -> netlist -> board -> routing -> drc.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any

import sys

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from commands.pin_locator import PinLocator
from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import parse_tool_text
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import WorkflowRunArtifacts

RESISTOR_FOOTPRINT = "Resistor_SMD:R_0603_1608Metric"


def require_contains(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise RuntimeError(f"{context} missing '{needle}': {haystack}")


def run_cross_domain_workflow(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
    quiet: bool = False,
) -> None:
    ensure_stdio_prerequisites(
        entrypoint,
        require_pcbnew=True,
        require_schematic_deps=True,
        require_kicad_cli=True,
    )

    artifacts = WorkflowRunArtifacts("cross-domain-workflow", artifacts_dir, keep_temp)
    success = False
    with ManagedServerSession(entrypoint, timeout, quiet=quiet) as session:
        temp_dir = str(artifacts.create_temp_dir(prefix="kicad-mcp-cross-domain-"))
        try:
            client = session.initialize_client("kicad-mcp-cross-domain-workflow")
            project_name = "cross_domain_workflow"

            project = parse_tool_json(
                call_tool(
                    client,
                    "create_project",
                    {"path": temp_dir, "name": project_name},
                )
            )
            if not project.get("success"):
                raise RuntimeError(f"create_project failed: {project}")

            created_paths = project.get("project", {})
            schematic_path = created_paths.get("schematicPath")
            board_path = created_paths.get("boardPath")
            if not isinstance(schematic_path, str) or not isinstance(board_path, str):
                raise RuntimeError(f"Missing created project paths: {project}")

            backend_info = parse_tool_json(call_tool(client, "get_backend_info"))
            if not backend_info.get("success"):
                raise RuntimeError(f"get_backend_info failed: {backend_info}")
            backend = backend_info.get("backend", "unknown")

            for reference, x in (("R1", 100), ("R2", 130)):
                added = parse_tool_text(
                    call_tool(
                        client,
                        "add_schematic_component",
                        {
                            "schematicPath": schematic_path,
                            "symbol": "Device:R",
                            "reference": reference,
                            "value": "10k",
                            "position": {"x": x, "y": 100},
                        },
                    )
                )
                require_contains(
                    added,
                    f"Successfully added {reference}",
                    "add_schematic_component",
                )

            wire = parse_tool_json(
                call_tool(
                    client,
                    "add_wire",
                    {
                        "schematicPath": schematic_path,
                        "start": {"x": 90, "y": 120},
                        "end": {"x": 110, "y": 120},
                    },
                )
            )
            if not wire.get("success"):
                raise RuntimeError(f"add_wire failed: {wire}")

            for reference in ("R1", "R2"):
                updated = parse_tool_text(
                    call_tool(
                        client,
                        "edit_schematic_component",
                        {
                            "schematicPath": schematic_path,
                            "reference": reference,
                            "footprint": RESISTOR_FOOTPRINT,
                        },
                    )
                )
                require_contains(
                    updated,
                    f"Successfully updated {reference}",
                    "edit_schematic_component",
                )
                require_contains(
                    updated, RESISTOR_FOOTPRINT, "edit_schematic_component"
                )

            connected = parse_tool_text(
                call_tool(
                    client,
                    "add_schematic_connection",
                    {
                        "schematicPath": schematic_path,
                        "sourceRef": "R1",
                        "sourcePin": "2",
                        "targetRef": "R2",
                        "targetPin": "1",
                    },
                )
            )
            require_contains(
                connected,
                "Successfully connected R1/2 to R2/1",
                "add_schematic_connection",
            )

            locator = PinLocator()
            label_position = locator.get_pin_location(Path(schematic_path), "R1", "2")
            if not label_position:
                raise RuntimeError("Unable to determine R1 pin 2 position for net label")

            labeled = parse_tool_text(
                call_tool(
                    client,
                    "add_schematic_net_label",
                    {
                        "schematicPath": schematic_path,
                        "netName": "SIG1",
                        "position": label_position,
                    },
                )
            )
            require_contains(
                labeled,
                "Successfully added net label 'SIG1'",
                "add_schematic_net_label",
            )

            connections = parse_tool_text(
                call_tool(
                    client,
                    "get_net_connections",
                    {"schematicPath": schematic_path, "netName": "SIG1"},
                )
            )
            require_contains(connections, "R1/", "get_net_connections")
            require_contains(connections, "R2/", "get_net_connections")

            netlist = parse_tool_text(
                call_tool(
                    client,
                    "generate_netlist",
                    {"schematicPath": schematic_path},
                )
            )
            require_contains(netlist, "R1: 10k", "generate_netlist")
            require_contains(netlist, "R2: 10k", "generate_netlist")
            require_contains(netlist, RESISTOR_FOOTPRINT, "generate_netlist")
            require_contains(netlist, "SIG1: R1/2, R2/1", "generate_netlist")

            sized = parse_tool_json(
                call_tool(
                    client,
                    "set_board_size",
                    {"width": 50, "height": 40, "unit": "mm"},
                )
            )
            if not sized.get("success"):
                raise RuntimeError(f"set_board_size failed: {sized}")

            placements = (
                ("R1", {"x": 15, "y": 20, "unit": "mm"}, 0),
                ("R2", {"x": 35, "y": 20, "unit": "mm"}, 180),
            )
            for reference, position, rotation in placements:
                placed = parse_tool_json(
                    call_tool(
                        client,
                        "place_component",
                        {
                            "componentId": RESISTOR_FOOTPRINT,
                            "reference": reference,
                            "value": "10k",
                            "position": position,
                            "rotation": rotation,
                            "layer": "F.Cu",
                        },
                    )
                )
                if not placed.get("success"):
                    raise RuntimeError(f"place_component failed for {reference}: {placed}")

            components = parse_tool_json(call_tool(client, "get_component_list"))
            if not components.get("success"):
                raise RuntimeError(f"get_component_list failed: {components}")
            refs = {component.get("reference") for component in components.get("components", [])}
            if {"R1", "R2"} - refs:
                raise RuntimeError(f"Board is missing placed components: {components}")

            net = parse_tool_json(call_tool(client, "add_net", {"name": "SIG1"}))
            if not net.get("success"):
                raise RuntimeError(f"add_net failed: {net}")

            routed = parse_tool_json(
                call_tool(
                    client,
                    "route_pad_to_pad",
                    {
                        "fromRef": "R1",
                        "fromPad": "2",
                        "toRef": "R2",
                        "toPad": "1",
                        "layer": "F.Cu",
                        "width": 0.25,
                        "net": "SIG1",
                    },
                )
            )
            if not routed.get("success"):
                raise RuntimeError(f"route_pad_to_pad failed: {routed}")

            nets = parse_tool_json(call_tool(client, "get_nets_list", {}))
            if not nets.get("success"):
                raise RuntimeError(f"get_nets_list failed: {nets}")
            net_names = {entry.get("name") for entry in nets.get("nets", [])}
            if "SIG1" not in net_names:
                raise RuntimeError(f"Board net SIG1 missing from net list: {nets}")

            drc = parse_tool_json(call_tool(client, "run_drc"))
            if not drc.get("success"):
                raise RuntimeError(f"run_drc failed: {drc}")

            saved = parse_tool_json(call_tool(client, "save_project"))
            if not saved.get("success"):
                raise RuntimeError(f"save_project failed: {saved}")

            if not Path(board_path).exists() or not Path(schematic_path).exists():
                raise RuntimeError("Expected project files do not exist after workflow execution")

            if not quiet:
                print(
                    "Cross-domain workflow test passed: "
                    f"project={project_name}, net=SIG1, refs=R1,R2, board={Path(board_path).name}, backend={backend}."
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
        run_cross_domain_workflow(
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
