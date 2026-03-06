#!/usr/bin/env python3
"""
Run an external multi-session workflow test against the built TypeScript MCP server.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from mcp_stdio_smoke_test import ManagedServerSession
from mcp_stdio_smoke_test import WorkflowRunArtifacts
from mcp_stdio_smoke_test import add_standard_workflow_args, call_tool, parse_tool_json
from mcp_stdio_smoke_test import ensure_prerequisites as ensure_stdio_prerequisites


def _require_success(payload: dict[str, object], context: str) -> None:
    if payload.get("success") is not True:
        raise RuntimeError(f"{context} failed: {payload}")


def _require_session(payload: dict[str, object], expected: str, context: str) -> dict[str, object]:
    session_id = payload.get("sessionId")
    if session_id != expected:
        raise RuntimeError(f"{context} returned unexpected sessionId: {payload}")
    session_project = payload.get("sessionProject")
    if not isinstance(session_project, dict):
        raise RuntimeError(f"{context} missing sessionProject: {payload}")
    return session_project


def run_workflow(
    entrypoint: Path,
    timeout: float,
    artifacts_dir: str | None = None,
    keep_temp: str = "on-failure",
    quiet: bool = False,
) -> None:
    ensure_stdio_prerequisites(entrypoint, require_pcbnew=True)

    artifacts = WorkflowRunArtifacts("session-workflow", artifacts_dir, keep_temp)
    success = False
    with ManagedServerSession(entrypoint, timeout, quiet=quiet) as session:
        temp_dir = str(artifacts.create_temp_dir(prefix="kicad-mcp-session-workflow-"))
        try:
            client = session.initialize_client("kicad-mcp-session-workflow")

            alpha_create = parse_tool_json(
                call_tool(
                    client,
                    "create_project",
                    {
                        "path": temp_dir,
                        "name": "session_alpha",
                        "sessionId": "alpha",
                    },
                )
            )
            _require_success(alpha_create, "create_project(alpha)")
            alpha_session = _require_session(alpha_create, "alpha", "create_project(alpha)")

            beta_create = parse_tool_json(
                call_tool(
                    client,
                    "create_project",
                    {
                        "path": temp_dir,
                        "name": "session_beta",
                        "sessionId": "beta",
                    },
                )
            )
            _require_success(beta_create, "create_project(beta)")
            beta_session = _require_session(beta_create, "beta", "create_project(beta)")

            if alpha_session.get("boardPath") == beta_session.get("boardPath"):
                raise RuntimeError(
                    f"alpha/beta sessions should not share boardPath: {alpha_create} {beta_create}"
                )

            alpha_resize = parse_tool_json(
                call_tool(
                    client,
                    "set_board_size",
                    {
                        "width": 20,
                        "height": 10,
                        "unit": "mm",
                        "sessionId": "alpha",
                    },
                )
            )
            _require_success(alpha_resize, "set_board_size(alpha)")
            _require_session(alpha_resize, "alpha", "set_board_size(alpha)")

            beta_resize = parse_tool_json(
                call_tool(
                    client,
                    "set_board_size",
                    {
                        "width": 30,
                        "height": 15,
                        "unit": "mm",
                        "sessionId": "beta",
                    },
                )
            )
            _require_success(beta_resize, "set_board_size(beta)")
            _require_session(beta_resize, "beta", "set_board_size(beta)")

            alpha_info = parse_tool_json(
                call_tool(client, "get_project_info", {"sessionId": "alpha"})
            )
            _require_success(alpha_info, "get_project_info(alpha)")
            alpha_project = alpha_info.get("project", {})
            if not isinstance(alpha_project, dict) or alpha_project.get("name") != "session_alpha":
                raise RuntimeError(f"alpha project switch failed: {alpha_info}")

            beta_info = parse_tool_json(
                call_tool(client, "get_project_info", {"sessionId": "beta"})
            )
            _require_success(beta_info, "get_project_info(beta)")
            beta_project = beta_info.get("project", {})
            if not isinstance(beta_project, dict) or beta_project.get("name") != "session_beta":
                raise RuntimeError(f"beta project switch failed: {beta_info}")

            alpha_board_info = parse_tool_json(
                call_tool(client, "get_board_info", {"sessionId": "alpha"})
            )
            _require_success(alpha_board_info, "get_board_info(alpha)")
            alpha_board_payload = alpha_board_info.get("board", {})
            if not isinstance(alpha_board_payload, dict):
                raise RuntimeError(f"alpha board info missing board payload: {alpha_board_info}")
            alpha_filename = alpha_board_payload.get("filename")
            if not isinstance(alpha_filename, str) or "session_alpha" not in alpha_filename:
                raise RuntimeError(f"alpha board context was not restored: {alpha_board_info}")

            alpha_save = parse_tool_json(
                call_tool(client, "save_project", {"sessionId": "alpha"})
            )
            _require_success(alpha_save, "save_project(alpha)")
            alpha_saved_session = _require_session(alpha_save, "alpha", "save_project(alpha)")
            if alpha_saved_session.get("dirty") is not False:
                raise RuntimeError(f"alpha session should be clean after save: {alpha_save}")

            beta_board_info = parse_tool_json(
                call_tool(client, "get_board_info", {"sessionId": "beta"})
            )
            _require_success(beta_board_info, "get_board_info(beta)")
            beta_board_payload = beta_board_info.get("board", {})
            if not isinstance(beta_board_payload, dict):
                raise RuntimeError(f"beta board info missing board payload: {beta_board_info}")
            beta_filename = beta_board_payload.get("filename")
            if not isinstance(beta_filename, str) or "session_beta" not in beta_filename:
                raise RuntimeError(f"beta board context was not restored after alpha save: {beta_board_info}")

            backend_info = parse_tool_json(call_tool(client, "get_backend_info"))
            _require_success(backend_info, "get_backend_info")
            backend = backend_info.get("backend", "unknown")

            if not quiet:
                print(
                    "Session workflow test passed: "
                    "alpha/beta external sessions isolated, "
                    "alpha/beta project and board contexts switch correctly, "
                    f"backend={backend}."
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
        run_workflow(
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
