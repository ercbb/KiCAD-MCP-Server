#!/usr/bin/env python3
"""
Run a non-network BOM cost optimization workflow smoke test.
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path
from typing import Any

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import parse_tool_text
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import WorkflowRunArtifacts


ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from commands.jlcpcb_parts import JLCPCBPartsManager  # type: ignore  # noqa: E402


PART_SPECS = [
    {
        "lcsc": 910001,
        "category": "Resistors",
        "subcategory": "Chip Resistor - Surface Mount",
        "mfr": "RES-10K-0603-EXT",
        "manufacturer": "ExampleParts",
        "package": "0603",
        "description": "10k resistor 1% 0603",
        "stock": 50000,
        "price": 0.0008,
        "is_basic": False,
    },
    {
        "lcsc": 910002,
        "category": "Resistors",
        "subcategory": "Chip Resistor - Surface Mount",
        "mfr": "RES-10K-0603-BASIC",
        "manufacturer": "ExampleParts",
        "package": "0603",
        "description": "10k resistor 1% 0603",
        "stock": 42000,
        "price": 0.0010,
        "is_basic": True,
    },
    {
        "lcsc": 910101,
        "category": "Capacitors",
        "subcategory": "Multilayer Ceramic Capacitors MLCC - SMD/SMT",
        "mfr": "CAP-100N-0603-EXT",
        "manufacturer": "ExampleParts",
        "package": "0603",
        "description": "100nF capacitor X7R 0603",
        "stock": 38000,
        "price": 0.0007,
        "is_basic": False,
    },
    {
        "lcsc": 910102,
        "category": "Capacitors",
        "subcategory": "Multilayer Ceramic Capacitors MLCC - SMD/SMT",
        "mfr": "CAP-100N-0603-BASIC",
        "manufacturer": "ExampleParts",
        "package": "0603",
        "description": "100nF capacitor X7R 0603",
        "stock": 36000,
        "price": 0.0009,
        "is_basic": True,
    },
]

GROUP_CANDIDATES = {
    ("10k", "Resistor_SMD:R_0603_1608Metric"): ["C910001", "C910002"],
    ("100nF", "Capacitor_SMD:C_0603_1608Metric"): ["C910101", "C910102"],
}


def seed_test_database(db_path: Path) -> None:
    manager = JLCPCBPartsManager(db_path=str(db_path))
    manager.import_jlcsearch_parts(PART_SPECS)
    manager.close()


def get_unit_price(part: dict[str, Any]) -> float:
    price_breaks = part.get("price_breaks", [])
    if not price_breaks:
        return 999.0
    return float(price_breaks[0].get("price", 999.0))


def optimize_grouped_bom(
    manager: JLCPCBPartsManager, grouped_components: list[dict[str, Any]]
) -> dict[str, Any]:
    candidate_sets: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    for group in grouped_components:
        key = (group.get("value"), group.get("footprint"))
        lcsc_numbers = GROUP_CANDIDATES.get(key)
        if not lcsc_numbers:
            raise RuntimeError(f"No sourcing candidates configured for BOM group: {group}")

        parts = []
        for lcsc in lcsc_numbers:
            part = manager.get_part_info(lcsc)
            if not part:
                raise RuntimeError(f"Missing seeded JLCPCB part {lcsc}")
            parts.append(part)
        candidate_sets.append((group, parts))

    best_plan: dict[str, Any] | None = None
    for selected_parts in itertools.product(*(parts for _, parts in candidate_sets)):
        material_cost = 0.0
        selected_groups = []
        unique_extended = set()
        for (group, _), part in zip(candidate_sets, selected_parts):
            quantity = int(group.get("quantity", 0))
            unit_price = get_unit_price(part)
            line_cost = unit_price * quantity
            if part.get("library_type") == "Extended":
                unique_extended.add(part["lcsc"])
            selected_groups.append(
                {
                    "value": group["value"],
                    "footprint": group["footprint"],
                    "quantity": quantity,
                    "lcsc": part["lcsc"],
                    "library_type": part["library_type"],
                    "unit_price": unit_price,
                    "line_cost": line_cost,
                }
            )
            material_cost += line_cost

        setup_fee = 3.0 * len(unique_extended)
        total_cost = material_cost + setup_fee
        plan = {
            "groups": selected_groups,
            "material_cost": round(material_cost, 6),
            "extended_setup_fee": round(setup_fee, 6),
            "total_cost": round(total_cost, 6),
        }
        if best_plan is None or plan["total_cost"] < best_plan["total_cost"]:
            best_plan = plan

    if best_plan is None:
        raise RuntimeError("Failed to compute BOM optimization plan")
    return best_plan


def run_bom_cost_workflow(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
    quiet: bool = False,
) -> None:
    ensure_stdio_prerequisites(entrypoint, require_pcbnew=True)

    artifacts = WorkflowRunArtifacts("bom-cost-workflow", artifacts_dir, keep_temp)
    success = False
    temp_dir = artifacts.create_temp_dir(prefix="kicad-mcp-bom-cost-")
    db_path = temp_dir / "jlcpcb_parts_test.db"
    seed_test_database(db_path)

    with ManagedServerSession(
        entrypoint,
        timeout,
        quiet=quiet,
        extra_env={"KICAD_MCP_JLCPCB_DB_PATH": str(db_path)},
    ) as session:
        try:
            client = session.initialize_client("kicad-mcp-bom-cost-workflow-smoke")
            project_name = "bom_cost_workflow_smoke"
            project = parse_tool_json(
                call_tool(
                    client,
                    "create_project",
                    {"path": str(temp_dir), "name": project_name},
                )
            )
            if not project.get("success"):
                raise RuntimeError(f"create_project failed: {project}")

            board_path = project.get("project", {}).get("boardPath")
            if not isinstance(board_path, str):
                raise RuntimeError(f"Missing board path: {project}")

            sized = parse_tool_json(
                call_tool(
                    client,
                    "set_board_size",
                    {"width": 40, "height": 25, "unit": "mm"},
                )
            )
            if not sized.get("success"):
                raise RuntimeError(f"set_board_size failed: {sized}")

            placements = [
                ("R1", "10k", "Resistor_SMD:R_0603_1608Metric", 10, 10),
                ("R2", "10k", "Resistor_SMD:R_0603_1608Metric", 18, 10),
                ("C1", "100nF", "Capacitor_SMD:C_0603_1608Metric", 14, 16),
            ]
            for reference, value, component_id, x_pos, y_pos in placements:
                placed = parse_tool_json(
                    call_tool(
                        client,
                        "place_component",
                        {
                            "boardPath": board_path,
                            "componentId": component_id,
                            "reference": reference,
                            "value": value,
                            "position": {"x": x_pos, "y": y_pos, "unit": "mm"},
                            "rotation": 0,
                            "layer": "F.Cu",
                        },
                    )
                )
                if not placed.get("success"):
                    raise RuntimeError(f"place_component failed for {reference}: {placed}")

            search_resistors = parse_tool_text(
                call_tool(
                    client,
                    "search_jlcpcb_parts",
                    {"query": "10k resistor", "package": "0603", "limit": 5, "in_stock": True},
                )
            )
            if "C910001" not in search_resistors or "C910002" not in search_resistors:
                raise RuntimeError(f"Resistor search missing seeded parts: {search_resistors}")

            resistor_alternatives = parse_tool_text(
                call_tool(client, "suggest_jlcpcb_alternatives", {"lcsc_number": "C910001", "limit": 3})
            )
            if "Alternative parts for C910001" not in resistor_alternatives or "C910002" not in resistor_alternatives:
                raise RuntimeError(
                    f"suggest_jlcpcb_alternatives did not return expected resistor alternative: {resistor_alternatives}"
                )

            search_caps = parse_tool_text(
                call_tool(
                    client,
                    "search_jlcpcb_parts",
                    {"query": "100nF capacitor", "package": "0603", "limit": 5, "in_stock": True},
                )
            )
            if "C910101" not in search_caps or "C910102" not in search_caps:
                raise RuntimeError(f"Capacitor search missing seeded parts: {search_caps}")

            saved = parse_tool_json(call_tool(client, "save_project"))
            if not saved.get("success"):
                raise RuntimeError(f"save_project failed: {saved}")

            bom_path = temp_dir / "bom-grouped.json"
            bom = parse_tool_json(
                call_tool(
                    client,
                    "export_bom",
                    {
                        "outputPath": str(bom_path),
                        "format": "JSON",
                        "groupByValue": True,
                    },
                )
            )
            if not bom.get("success"):
                raise RuntimeError(f"export_bom failed: {bom}")
            if not bom_path.exists():
                raise RuntimeError(f"Grouped BOM file missing: {bom}")

            grouped_payload = json.loads(bom_path.read_text(encoding="utf-8"))
            grouped_components = grouped_payload.get("components")
            if not isinstance(grouped_components, list) or len(grouped_components) != 2:
                raise RuntimeError(f"Unexpected grouped BOM payload: {grouped_payload}")

            manager = JLCPCBPartsManager(db_path=str(db_path))
            optimization = optimize_grouped_bom(manager, grouped_components)
            manager.close()

            if optimization["extended_setup_fee"] != 0.0:
                raise RuntimeError(f"Expected Basic-only optimized plan, got: {optimization}")

            selected_lcscs = {group["lcsc"] for group in optimization["groups"]}
            if selected_lcscs != {"C910002", "C910102"}:
                raise RuntimeError(f"Unexpected optimized selection: {optimization}")
            if optimization["total_cost"] >= 0.003:
                raise RuntimeError(f"Optimized total cost too high: {optimization}")

            if not quiet:
                print(
                    "BOM cost workflow smoke test passed: "
                    "optimized_selection=C910002,C910102, "
                    f"total_cost=${optimization['total_cost']:.6f}, "
                    "extended_setup_fee=$0.00."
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
        run_bom_cost_workflow(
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
