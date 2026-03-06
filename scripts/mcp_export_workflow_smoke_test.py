#!/usr/bin/env python3
"""
Run an export-oriented workflow smoke test against the built TypeScript MCP server.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites
from mcp_stdio_smoke_test import WorkflowRunArtifacts


ROOT = Path(__file__).resolve().parents[1]


def run_export_workflow(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
    quiet: bool = False,
) -> None:
    ensure_stdio_prerequisites(entrypoint, require_pcbnew=True, require_kicad_cli=True)

    artifacts = WorkflowRunArtifacts("export-workflow", artifacts_dir, keep_temp)
    success = False
    with ManagedServerSession(entrypoint, timeout, quiet=quiet) as session:
        temp_dir = str(artifacts.create_temp_dir(prefix="kicad-mcp-export-"))
        try:
            client = session.initialize_client("kicad-mcp-export-workflow-smoke")
            project_name = "export_workflow_smoke"
            project = parse_tool_json(
                call_tool(client, "create_project", {"path": temp_dir, "name": project_name})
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
                call_tool(client, "set_board_size", {"width": 30, "height": 20, "unit": "mm"})
            )
            if not sized.get("success"):
                raise RuntimeError(f"set_board_size failed: {sized}")

            for reference, x_pos in (("R1", 8), ("R2", 16)):
                placed = parse_tool_json(
                    call_tool(
                        client,
                        "place_component",
                        {
                            "componentId": "Resistor_SMD:R_0603_1608Metric",
                            "reference": reference,
                            "value": "10k",
                            "position": {"x": x_pos, "y": 10, "unit": "mm"},
                            "rotation": 0,
                            "layer": "F.Cu",
                        },
                    )
                )
                if not placed.get("success"):
                    raise RuntimeError(f"place_component failed for {reference}: {placed}")

            saved = parse_tool_json(call_tool(client, "save_project"))
            if not saved.get("success"):
                raise RuntimeError(f"save_project failed before export: {saved}")

            export_root = Path(temp_dir) / "exports"
            gerber_dir = export_root / "gerber"
            pdf_path = export_root / "board.pdf"
            bom_raw_path = export_root / "bom-raw.json"
            bom_grouped_path = export_root / "bom-grouped.json"

            gerber = parse_tool_json(
                call_tool(
                    client,
                    "export_gerber",
                    {
                        "outputDir": str(gerber_dir),
                        "generateDrillFiles": True,
                        "generateMapFile": True,
                    },
                )
            )
            if not gerber.get("success"):
                raise RuntimeError(f"export_gerber failed: {gerber}")
            if Path(gerber.get("outputDir", "")).resolve() != gerber_dir.resolve():
                raise RuntimeError(f"Unexpected export_gerber outputDir: {gerber}")

            generated_files = [path for path in gerber_dir.iterdir()] if gerber_dir.exists() else []
            if not generated_files:
                raise RuntimeError(f"export_gerber did not create files in {gerber_dir}: {gerber}")

            drill_files = gerber.get("files", {}).get("drill", [])
            if not isinstance(drill_files, list) or not drill_files:
                raise RuntimeError(f"export_gerber did not report drill files: {gerber}")
            for filename in drill_files:
                if not (gerber_dir / filename).exists():
                    raise RuntimeError(f"Missing drill file {filename} in {gerber_dir}")

            pdf = parse_tool_json(
                call_tool(
                    client,
                    "export_pdf",
                    {
                        "outputPath": str(pdf_path),
                        "layers": ["Edge.Cuts", "F.Cu"],
                        "pageSize": "A4",
                    },
                )
            )
            if not pdf.get("success"):
                raise RuntimeError(f"export_pdf failed: {pdf}")
            actual_pdf_path = pdf.get("file", {}).get("path")
            if not isinstance(actual_pdf_path, str) or not Path(actual_pdf_path).exists():
                raise RuntimeError(f"export_pdf did not create file: {pdf}")

            bom = parse_tool_json(
                call_tool(
                    client,
                    "export_bom",
                    {
                        "outputPath": str(bom_raw_path),
                        "format": "JSON",
                        "groupByValue": False,
                    },
                )
            )
            if not bom.get("success"):
                raise RuntimeError(f"export_bom failed: {bom}")
            bom_file = bom.get("file", {})
            if bom_file.get("format") != "JSON":
                raise RuntimeError(f"Unexpected BOM format payload: {bom}")
            if Path(bom_file.get("path", "")).resolve() != bom_raw_path.resolve():
                raise RuntimeError(f"Unexpected BOM output path: {bom}")
            if not bom_raw_path.exists():
                raise RuntimeError(f"export_bom did not create file: {bom}")

            bom_payload = json.loads(bom_raw_path.read_text(encoding="utf-8"))
            components = bom_payload.get("components")
            if not isinstance(components, list):
                raise RuntimeError(f"BOM JSON missing components array: {bom_payload}")
            if int(bom_file.get("componentCount", -1)) != len(components):
                raise RuntimeError(
                    f"BOM componentCount mismatch: reported={bom_file.get('componentCount')} actual={len(components)}"
                )
            if len(components) < 2:
                raise RuntimeError(f"Expected at least 2 BOM components, got: {bom_payload}")
            raw_refs = {component.get("reference") for component in components if isinstance(component, dict)}
            if not {"R1", "R2"}.issubset(raw_refs):
                raise RuntimeError(f"BOM raw export missing R1/R2: {bom_payload}")
            for component in components:
                if not isinstance(component, dict):
                    raise RuntimeError(f"BOM component entry is not an object: {component}")
                missing_keys = [
                    key for key in ("reference", "value", "footprint", "layer") if key not in component
                ]
                if missing_keys:
                    raise RuntimeError(f"BOM component missing keys {missing_keys}: {component}")

            bom_grouped = parse_tool_json(
                call_tool(
                    client,
                    "export_bom",
                    {
                        "outputPath": str(bom_grouped_path),
                        "format": "JSON",
                        "groupByValue": True,
                    },
                )
            )
            if not bom_grouped.get("success"):
                raise RuntimeError(f"grouped export_bom failed: {bom_grouped}")
            if not bom_grouped_path.exists():
                raise RuntimeError(f"Grouped BOM file missing: {bom_grouped}")
            grouped_payload = json.loads(bom_grouped_path.read_text(encoding="utf-8"))
            grouped_components = grouped_payload.get("components")
            if not isinstance(grouped_components, list) or not grouped_components:
                raise RuntimeError(f"Grouped BOM missing components: {grouped_payload}")
            grouped_entry = grouped_components[0]
            if not isinstance(grouped_entry, dict):
                raise RuntimeError(f"Grouped BOM entry is not an object: {grouped_entry}")
            missing_grouped = [
                key for key in ("value", "footprint", "quantity", "references") if key not in grouped_entry
            ]
            if missing_grouped:
                raise RuntimeError(f"Grouped BOM component missing keys {missing_grouped}: {grouped_entry}")
            if int(grouped_entry.get("quantity", -1)) != 2:
                raise RuntimeError(f"Grouped BOM quantity mismatch: {grouped_payload}")
            references = grouped_entry.get("references")
            if not isinstance(references, list) or sorted(references) != ["R1", "R2"]:
                raise RuntimeError(f"Grouped BOM references mismatch: {grouped_payload}")

            if not quiet:
                print(
                    "Export workflow smoke test passed: "
                    f"project={project_name}, gerber_files={len(generated_files)}, "
                    f"drill_files={len(drill_files)}, pdf={Path(actual_pdf_path).name}, "
                    f"bom_raw={len(components)}, bom_grouped={len(grouped_components)}, backend={backend}."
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
        run_export_workflow(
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
