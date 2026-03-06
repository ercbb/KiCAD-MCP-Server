#!/usr/bin/env python3
"""
Run a non-network JLCPCB part-to-footprint mapping workflow smoke test.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_text
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import WorkflowRunArtifacts


ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from commands.jlcpcb_parts import JLCPCBPartsManager  # type: ignore  # noqa: E402


def seed_test_database(db_path: Path) -> None:
    manager = JLCPCBPartsManager(db_path=str(db_path))
    manager.import_jlcsearch_parts(
        [
            {
                "lcsc": 900001,
                "category": "Power Management",
                "subcategory": "LDO Regulators",
                "mfr": "XC6206P332MR",
                "manufacturer": "Torex",
                "package": "SOT-23-5",
                "description": "3.3V low dropout regulator",
                "stock": 32000,
                "price": 0.021,
                "is_basic": True,
            },
            {
                "lcsc": 900002,
                "category": "Microcontrollers",
                "subcategory": "Wireless MCUs",
                "mfr": "ESP32-C3FH4",
                "manufacturer": "Espressif",
                "package": "QFN-32",
                "description": "RISC-V WiFi BLE MCU",
                "stock": 18000,
                "price": 0.62,
                "is_basic": False,
                "is_preferred": True,
            },
        ]
    )
    manager.close()


def expected_footprint_lines(footprints: list[str]) -> list[str]:
    return [f"  - {footprint}" for footprint in footprints]


def run_jlcpcb_mapping_workflow(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
    quiet: bool = False,
) -> None:
    ensure_stdio_prerequisites(entrypoint, require_pcbnew=True)

    artifacts = WorkflowRunArtifacts("jlcpcb-mapping-workflow", artifacts_dir, keep_temp)
    success = False
    temp_dir = artifacts.create_temp_dir(prefix="kicad-mcp-jlcpcb-map-")
    db_path = temp_dir / "jlcpcb_parts_test.db"
    seed_test_database(db_path)

    with ManagedServerSession(
        entrypoint,
        timeout,
        quiet=quiet,
        extra_env={"KICAD_MCP_JLCPCB_DB_PATH": str(db_path)},
    ) as session:
        try:
            client = session.initialize_client("kicad-mcp-jlcpcb-mapping-workflow-smoke")

            stats_text = parse_tool_text(call_tool(client, "get_jlcpcb_database_stats"))
            if "Total parts: 2" not in stats_text:
                raise RuntimeError(f"Unexpected database stats output: {stats_text}")

            test_cases = [
                {
                    "query": "XC6206P332MR",
                    "lcsc": "C900001",
                    "expected_package": "SOT-23-5",
                    "expected_footprints": ["Package_TO_SOT_SMD:SOT-23-5"],
                },
                {
                    "query": "ESP32-C3FH4",
                    "lcsc": "C900002",
                    "expected_package": "QFN-32",
                    "expected_footprints": [
                        "Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm"
                    ],
                },
            ]

            for case in test_cases:
                search_text = parse_tool_text(
                    call_tool(
                        client,
                        "search_jlcpcb_parts",
                        {"query": case["query"], "limit": 5, "in_stock": True},
                    )
                )
                if case["lcsc"] not in search_text:
                    raise RuntimeError(
                        f"search_jlcpcb_parts did not return {case['lcsc']}: {search_text}"
                    )

                part_text = parse_tool_text(
                    call_tool(client, "get_jlcpcb_part", {"lcsc_number": case["lcsc"]})
                )
                if f"LCSC: {case['lcsc']}" not in part_text:
                    raise RuntimeError(f"get_jlcpcb_part missing LCSC line: {part_text}")
                if f"Package: {case['expected_package']}" not in part_text:
                    raise RuntimeError(f"get_jlcpcb_part missing package line: {part_text}")
                if "Suggested KiCAD Footprints:" not in part_text:
                    raise RuntimeError(
                        f"get_jlcpcb_part missing footprint suggestions: {part_text}"
                    )
                for footprint_line in expected_footprint_lines(case["expected_footprints"]):
                    if footprint_line not in part_text:
                        raise RuntimeError(
                            f"get_jlcpcb_part missing suggested footprint {footprint_line}: {part_text}"
                        )

                for footprint_ref in case["expected_footprints"]:
                    library_name, footprint_name = footprint_ref.split(":", 1)
                    footprint_info_text = parse_tool_text(
                        call_tool(
                            client,
                            "get_footprint_info",
                            {
                                "library_name": library_name,
                                "footprint_name": footprint_name,
                            },
                        )
                    )
                    if f"Footprint: {footprint_name}" not in footprint_info_text:
                        raise RuntimeError(
                            f"get_footprint_info missing footprint {footprint_name}: {footprint_info_text}"
                        )
                    if f"Library: {library_name}" not in footprint_info_text:
                        raise RuntimeError(
                            f"get_footprint_info missing library {library_name}: {footprint_info_text}"
                        )

            if not quiet:
                print(
                    "JLCPCB mapping workflow smoke test passed: "
                    "seeded_db=2_parts, mapped=C900001->Package_TO_SOT_SMD:SOT-23-5, "
                    "C900002->Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm."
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
        run_jlcpcb_mapping_workflow(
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
