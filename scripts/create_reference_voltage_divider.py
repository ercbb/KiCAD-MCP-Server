#!/usr/bin/env python3
"""
Create a small reference KiCAD project through the MCP server.
"""

from __future__ import annotations

import argparse
import collections
import json
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any

import sys

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from commands.pin_locator import PinLocator
from mcp_stdio_smoke_test import DEFAULT_ENTRYPOINT, McpStdioClient, assert_success
from mcp_stdio_smoke_test import emit_stderr_summary
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import start_server_process

RESISTOR_FOOTPRINT = "Resistor_SMD:R_0603_1608Metric"


def parse_tool_text(result: dict[str, Any]) -> str:
    content = result.get("content", [])
    if not isinstance(content, list) or not content:
        raise RuntimeError(f"Tool returned unexpected content payload: {result}")
    first = content[0]
    if not isinstance(first, dict) or first.get("type") != "text":
        raise RuntimeError(f"Tool returned unsupported content item: {first}")
    text = first.get("text")
    if not isinstance(text, str):
        raise RuntimeError(f"Tool returned non-text payload: {first}")
    return text


def parse_tool_json(result: dict[str, Any]) -> dict[str, Any]:
    text = parse_tool_text(result)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Expected JSON tool output, got: {text}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"Expected JSON object tool output, got: {payload}")
    return payload


def call_tool(
    client: McpStdioClient, name: str, arguments: dict[str, Any] | None = None
) -> dict[str, Any]:
    return assert_success(
        client.request("tools/call", {"name": name, "arguments": arguments or {}}),
        f"tools/call:{name}",
    )


def require_contains(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise RuntimeError(f"{context} missing '{needle}': {haystack}")


def create_reference_project(
    entrypoint: Path, output_dir: Path, project_name: str, timeout: float
) -> dict[str, str]:
    ensure_stdio_prerequisites(
        entrypoint,
        require_pcbnew=True,
        require_schematic_deps=True,
        require_kicad_cli=True,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    project_root = output_dir / project_name
    project_root.mkdir(parents=True, exist_ok=True)

    process = start_server_process(entrypoint)
    stderr_lines: collections.deque[str] = collections.deque(maxlen=200)

    def drain_stderr() -> None:
        if process.stderr is None:
            return
        for line in process.stderr:
            stderr_lines.append(line.decode("utf-8", errors="replace"))

    stderr_thread = threading.Thread(target=drain_stderr, daemon=True)
    stderr_thread.start()

    try:
        client = McpStdioClient(process)
        assert_success(
            client.request(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "clientInfo": {
                        "name": "kicad-mcp-reference-voltage-divider",
                        "version": "1.0.0",
                    },
                    "capabilities": {},
                },
            ),
            "initialize",
        )
        client.notify("notifications/initialized")

        project = parse_tool_json(
            call_tool(
                client,
                "create_project",
                {"path": str(project_root), "name": project_name},
            )
        )
        if not project.get("success"):
            raise RuntimeError(f"create_project failed: {project}")

        created_paths = project.get("project", {})
        schematic_path = created_paths.get("schematicPath")
        board_path = created_paths.get("boardPath")
        if not isinstance(schematic_path, str) or not isinstance(board_path, str):
            raise RuntimeError(f"Missing created project paths: {project}")

        for reference, value, x in (("R1", "10k", 100), ("R2", "10k", 130)):
            added = parse_tool_text(
                call_tool(
                    client,
                    "add_schematic_component",
                    {
                        "schematicPath": schematic_path,
                        "symbol": "Device:R",
                        "reference": reference,
                        "value": value,
                        "position": {"x": x, "y": 100},
                    },
                )
            )
            require_contains(added, f"Successfully added {reference}", "add_schematic_component")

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
            require_contains(updated, RESISTOR_FOOTPRINT, "edit_schematic_component")

        wire = parse_tool_json(
            call_tool(
                client,
                "add_wire",
                {
                    "schematicPath": schematic_path,
                    "start": {"x": 88, "y": 120},
                    "end": {"x": 112, "y": 120},
                },
            )
        )
        if not wire.get("success"):
            raise RuntimeError(f"add_wire failed: {wire}")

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
        require_contains(connected, "Successfully connected R1/2 to R2/1", "add_schematic_connection")

        for component_ref, pin_name, net_name in (("R1", "1", "VIN"), ("R2", "2", "GND")):
            connected_to_net = parse_tool_text(
                call_tool(
                    client,
                    "connect_to_net",
                    {
                        "schematicPath": schematic_path,
                        "componentRef": component_ref,
                        "pinName": pin_name,
                        "netName": net_name,
                    },
                )
            )
            require_contains(
                connected_to_net,
                f"Successfully connected {component_ref}/{pin_name} to net '{net_name}'",
                "connect_to_net",
            )

        locator = PinLocator()
        vout_label = locator.get_pin_location(Path(schematic_path), "R1", "2")
        if not vout_label:
            raise RuntimeError("Failed to locate VOUT label position")

        labeled = parse_tool_text(
            call_tool(
                client,
                "add_schematic_net_label",
                {
                    "schematicPath": schematic_path,
                    "netName": "VOUT",
                    "position": vout_label,
                },
            )
        )
        require_contains(
            labeled,
            "Successfully added net label 'VOUT'",
            "add_schematic_net_label",
        )

        netlist = parse_tool_text(
            call_tool(client, "generate_netlist", {"schematicPath": schematic_path})
        )
        for expected in ("VIN", "VOUT: R1/2, R2/1", "GND", RESISTOR_FOOTPRINT):
            require_contains(netlist, expected, "generate_netlist")

        sized = parse_tool_json(
            call_tool(client, "set_board_size", {"width": 60, "height": 40, "unit": "mm"})
        )
        if not sized.get("success"):
            raise RuntimeError(f"set_board_size failed: {sized}")

        for reference, position, rotation in (
            ("R1", {"x": 20, "y": 20, "unit": "mm"}, 0),
            ("R2", {"x": 40, "y": 20, "unit": "mm"}, 180),
        ):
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

        for net_name in ("VIN", "VOUT", "GND"):
            net = parse_tool_json(call_tool(client, "add_net", {"name": net_name}))
            if not net.get("success"):
                raise RuntimeError(f"add_net failed for {net_name}: {net}")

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
                    "net": "VOUT",
                },
            )
        )
        if not routed.get("success"):
            raise RuntimeError(f"route_pad_to_pad failed: {routed}")

        drc = parse_tool_json(call_tool(client, "run_drc"))
        if not drc.get("success"):
            raise RuntimeError(f"run_drc failed: {drc}")

        saved = parse_tool_json(call_tool(client, "save_project"))
        if not saved.get("success"):
            raise RuntimeError(f"save_project failed: {saved}")

        manifest_path = project_root / "reference-project.json"
        manifest = {
            "name": project_name,
            "description": "Two-resistor voltage divider reference project created through MCP",
            "schematicPath": schematic_path,
            "boardPath": board_path,
            "nets": ["VIN", "VOUT", "GND"],
            "components": [
                {"reference": "R1", "value": "10k", "footprint": RESISTOR_FOOTPRINT},
                {"reference": "R2", "value": "10k", "footprint": RESISTOR_FOOTPRINT},
            ],
        }
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        return {
            "project_dir": str(project_root),
            "schematic_path": schematic_path,
            "board_path": board_path,
            "manifest_path": str(manifest_path),
        }
    finally:
        try:
            if process.stdin:
                process.stdin.close()
        except OSError:
            pass

        if process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=timeout)

        stderr_thread.join(timeout=1.0)
        emit_stderr_summary(list(stderr_lines))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--entrypoint",
        default=str(DEFAULT_ENTRYPOINT),
        help="Path to the built MCP server entrypoint",
    )
    parser.add_argument(
        "--output-dir",
        default=str(ROOT / "examples"),
        help="Directory where the example project should be created",
    )
    parser.add_argument(
        "--project-name",
        default="reference_voltage_divider",
        help="Project directory/name to create inside output-dir",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Delete an existing project directory before recreating it",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Shutdown timeout in seconds",
    )
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    project_dir = output_dir / args.project_name
    if project_dir.exists():
        if not args.force:
            print(
                f"ERROR: Project directory already exists: {project_dir}. Use --force to recreate.",
                file=sys.stderr,
            )
            return 1
        shutil.rmtree(project_dir)

    try:
        result = create_reference_project(
            Path(args.entrypoint), output_dir, args.project_name, args.timeout
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print("Reference project created successfully:")
    print(f"- project_dir: {result['project_dir']}")
    print(f"- schematic: {result['schematic_path']}")
    print(f"- board: {result['board_path']}")
    print(f"- manifest: {result['manifest_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
