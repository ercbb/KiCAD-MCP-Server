#!/usr/bin/env python3
"""
Validate stable return-payload shapes for high-value MVP tools.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import WorkflowRunArtifacts
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites


ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"


def require_keys(payload: dict[str, object], keys: list[str], context: str) -> None:
    missing = [key for key in keys if key not in payload]
    if missing:
        raise RuntimeError(f"{context} missing keys {missing}: {payload}")


def require_string(payload: dict[str, object], key: str, context: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise RuntimeError(f"{context} expected non-empty string at '{key}': {payload}")
    return value


def require_bool(payload: dict[str, object], key: str, context: str) -> bool:
    value = payload.get(key)
    if not isinstance(value, bool):
        raise RuntimeError(f"{context} expected boolean at '{key}': {payload}")
    return value


def require_dict(payload: dict[str, object], key: str, context: str) -> dict[str, object]:
    value = payload.get(key)
    if not isinstance(value, dict):
        raise RuntimeError(f"{context} expected object at '{key}': {payload}")
    return value


def require_int(payload: dict[str, object], key: str, context: str) -> int:
    value = payload.get(key)
    if not isinstance(value, int):
        raise RuntimeError(f"{context} expected integer at '{key}': {payload}")
    return value


def require_session_project(payload: dict[str, object], context: str) -> dict[str, object]:
    session_project = require_dict(payload, "sessionProject", context)
    require_keys(
        session_project,
        ["projectPath", "boardPath", "projectRoot", "dirty"],
        f"{context}.sessionProject",
    )
    require_bool(session_project, "dirty", f"{context}.sessionProject")
    return session_project


def require_jlcpcb_integration_status(payload: dict[str, object], context: str) -> None:
    credential_status = require_string(payload, "credentialStatus", context)
    if credential_status not in {"configured", "not_configured"}:
        raise RuntimeError(f"{context} returned unexpected credentialStatus: {payload}")

    integration_status = require_dict(payload, "integrationStatus", context)
    official_api = require_dict(integration_status, "officialApi", f"{context}.integrationStatus")
    require_bool(official_api, "configured", f"{context}.integrationStatus.officialApi")
    require_string(official_api, "credentialStatus", f"{context}.integrationStatus.officialApi")

    public_source = require_dict(integration_status, "publicSource", f"{context}.integrationStatus")
    require_string(public_source, "name", f"{context}.integrationStatus.publicSource")
    require_bool(public_source, "credentialsRequired", f"{context}.integrationStatus.publicSource")

    local_database = require_dict(integration_status, "localDatabase", f"{context}.integrationStatus")
    require_string(local_database, "db_path", f"{context}.integrationStatus.localDatabase")
    require_bool(local_database, "populated", f"{context}.integrationStatus.localDatabase")
    require_int(local_database, "total_parts", f"{context}.integrationStatus.localDatabase")


def load_kicad_interface_class():
    if str(PYTHON_DIR) not in sys.path:
        sys.path.insert(0, str(PYTHON_DIR))
    from kicad_interface import KiCADInterface  # type: ignore

    return KiCADInterface


def run_payload_contract_check(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
) -> None:
    ensure_stdio_prerequisites(entrypoint, require_pcbnew=True, require_kicad_cli=True)

    artifacts = WorkflowRunArtifacts("return-payload-contracts", artifacts_dir, keep_temp)
    success = False
    with ManagedServerSession(entrypoint, timeout, quiet=True) as session:
        temp_dir = str(artifacts.create_temp_dir(prefix="kicad-mcp-payload-contracts-"))
        try:
            client = session.initialize_client("kicad-mcp-payload-contracts")
            project_name = "payload_contracts"

            create_project = parse_tool_json(
                call_tool(client, "create_project", {"path": temp_dir, "name": project_name})
            )
            require_bool(create_project, "success", "create_project")
            project = require_dict(create_project, "project", "create_project")
            require_string(project, "name", "create_project.project")
            require_string(project, "path", "create_project.project")
            board_path = require_string(project, "boardPath", "create_project.project")
            schematic_path = require_string(project, "schematicPath", "create_project.project")
            if not Path(board_path).exists() or not Path(schematic_path).exists():
                raise RuntimeError(f"create_project paths do not exist: {create_project}")

            get_project_info = parse_tool_json(call_tool(client, "get_project_info"))
            require_bool(get_project_info, "success", "get_project_info")
            info_project = require_dict(get_project_info, "project", "get_project_info")
            require_keys(
                info_project,
                ["name", "path", "title", "date", "revision", "company"],
                "get_project_info.project",
            )

            backend_info = parse_tool_json(call_tool(client, "get_backend_info"))
            require_bool(backend_info, "success", "get_backend_info")
            backend = require_string(backend_info, "backend", "get_backend_info")
            if backend not in {"swig", "ipc"}:
                raise RuntimeError(f"Unexpected backend value: {backend_info}")
            require_bool(backend_info, "ipc_connected", "get_backend_info")

            KiCADInterface = load_kicad_interface_class()
            jlcpcb_interface = KiCADInterface()

            jlcpcb_stats = jlcpcb_interface._handle_get_jlcpcb_database_stats({})
            require_bool(jlcpcb_stats, "success", "get_jlcpcb_database_stats")
            require_jlcpcb_integration_status(jlcpcb_stats, "get_jlcpcb_database_stats")
            stats = require_dict(jlcpcb_stats, "stats", "get_jlcpcb_database_stats")
            require_keys(
                stats,
                ["total_parts", "basic_parts", "extended_parts", "in_stock", "db_path"],
                "get_jlcpcb_database_stats.stats",
            )

            search_jlcpcb_parts = jlcpcb_interface._handle_search_jlcpcb_parts({"query": "resistor", "limit": 1})
            require_bool(search_jlcpcb_parts, "success", "search_jlcpcb_parts")
            require_jlcpcb_integration_status(search_jlcpcb_parts, "search_jlcpcb_parts")
            if search_jlcpcb_parts["success"]:
                if not isinstance(search_jlcpcb_parts.get("parts"), list):
                    raise RuntimeError(f"search_jlcpcb_parts.parts must be a list: {search_jlcpcb_parts}")
                require_int(search_jlcpcb_parts, "count", "search_jlcpcb_parts")
            else:
                require_string(search_jlcpcb_parts, "message", "search_jlcpcb_parts")
                error_kind = require_string(search_jlcpcb_parts, "errorKind", "search_jlcpcb_parts")
                if error_kind != "database_not_initialized":
                    raise RuntimeError(
                        f"Unexpected search_jlcpcb_parts error kind: {search_jlcpcb_parts}"
                    )

            board_info = parse_tool_json(call_tool(client, "get_board_info"))
            require_bool(board_info, "success", "get_board_info")
            board = require_dict(board_info, "board", "get_board_info")
            require_keys(board, ["filename", "size", "layers", "title"], "get_board_info.board")
            size = require_dict(board, "size", "get_board_info.board")
            require_keys(size, ["width", "height", "unit"], "get_board_info.board.size")
            if not isinstance(board.get("layers"), list):
                raise RuntimeError(f"get_board_info.board.layers must be a list: {board_info}")

            set_board_size = parse_tool_json(
                call_tool(client, "set_board_size", {"width": 20, "height": 10, "unit": "mm"})
            )
            require_bool(set_board_size, "success", "set_board_size")
            require_string(set_board_size, "message", "set_board_size")
            require_bool(set_board_size, "saveRequired", "set_board_size")
            require_bool(set_board_size, "savedToDisk", "set_board_size")
            require_session_project(set_board_size, "set_board_size")

            add_net = parse_tool_json(call_tool(client, "add_net", {"name": "SIG1"}))
            require_bool(add_net, "success", "add_net")
            net = require_dict(add_net, "net", "add_net")
            require_keys(net, ["name", "class", "netcode"], "add_net.net")
            require_bool(add_net, "saveRequired", "add_net")
            require_bool(add_net, "savedToDisk", "add_net")
            require_session_project(add_net, "add_net")

            alpha_project = parse_tool_json(
                call_tool(
                    client,
                    "create_project",
                    {
                        "path": temp_dir,
                        "name": "payload_contracts_alpha",
                        "sessionId": "alpha",
                    },
                )
            )
            require_bool(alpha_project, "success", "create_project(alpha)")
            alpha_session = require_session_project(alpha_project, "create_project(alpha)")
            if alpha_project.get("sessionId") != "alpha":
                raise RuntimeError(f"alpha session id mismatch: {alpha_project}")

            beta_project = parse_tool_json(
                call_tool(
                    client,
                    "create_project",
                    {
                        "path": temp_dir,
                        "name": "payload_contracts_beta",
                        "sessionId": "beta",
                    },
                )
            )
            require_bool(beta_project, "success", "create_project(beta)")
            beta_session = require_session_project(beta_project, "create_project(beta)")
            if beta_project.get("sessionId") != "beta":
                raise RuntimeError(f"beta session id mismatch: {beta_project}")
            if alpha_session.get("boardPath") == beta_session.get("boardPath"):
                raise RuntimeError(
                    f"expected different board paths for alpha/beta sessions: {alpha_project} {beta_project}"
                )

            alpha_project_info = parse_tool_json(
                call_tool(client, "get_project_info", {"sessionId": "alpha"})
            )
            alpha_info_project = require_dict(alpha_project_info, "project", "get_project_info(alpha)")
            if alpha_info_project.get("name") != "payload_contracts_alpha":
                raise RuntimeError(f"alpha session switch failed: {alpha_project_info}")

            beta_project_info = parse_tool_json(
                call_tool(client, "get_project_info", {"sessionId": "beta"})
            )
            beta_info_project = require_dict(beta_project_info, "project", "get_project_info(beta)")
            if beta_info_project.get("name") != "payload_contracts_beta":
                raise RuntimeError(f"beta session switch failed: {beta_project_info}")

            get_nets_list = parse_tool_json(call_tool(client, "get_nets_list", {}))
            require_bool(get_nets_list, "success", "get_nets_list")
            nets = get_nets_list.get("nets")
            if not isinstance(nets, list):
                raise RuntimeError(f"get_nets_list.nets must be a list: {get_nets_list}")

            run_drc = parse_tool_json(call_tool(client, "run_drc"))
            require_bool(run_drc, "success", "run_drc")
            require_string(run_drc, "message", "run_drc")
            require_string(run_drc, "violationsFile", "run_drc")
            summary = require_dict(run_drc, "summary", "run_drc")
            require_keys(summary, ["total", "by_severity", "by_type"], "run_drc.summary")
            if not isinstance(summary.get("by_severity"), dict):
                raise RuntimeError(f"run_drc.summary.by_severity must be an object: {run_drc}")
            if not isinstance(summary.get("by_type"), dict):
                raise RuntimeError(f"run_drc.summary.by_type must be an object: {run_drc}")

            save_project = parse_tool_json(call_tool(client, "save_project"))
            require_bool(save_project, "success", "save_project")
            saved_project = require_dict(save_project, "project", "save_project")
            require_keys(saved_project, ["name", "path"], "save_project.project")
            require_bool(save_project, "saveRequired", "save_project")
            require_bool(save_project, "savedToDisk", "save_project")
            saved_session = require_session_project(save_project, "save_project")
            if saved_session.get("dirty") is not False:
                raise RuntimeError(f"save_project.sessionProject.dirty should be false: {save_project}")

            print(
                "Return payload contract check passed: "
                f"project={project_name}, backend={backend}, board={Path(board_path).name}."
            )
            success = True
        finally:
            artifacts.finalize(success=success, stderr_lines=list(session.stderr_lines))


def main() -> int:
    parser = argparse.ArgumentParser()
    add_standard_workflow_args(parser, include_quiet=False)
    args = parser.parse_args()

    try:
        run_payload_contract_check(
            Path(args.entrypoint),
            args.timeout,
            args.artifacts_dir,
            args.keep_temp,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
