#!/usr/bin/env python3
"""
Run a basic MCP stdio smoke test against the built TypeScript server.
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import json
import os
import re
import select
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any


VERBOSE_WARNING_LEVELS = {"info", "debug"}


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENTRYPOINT = ROOT / "dist" / "index.js"
MVP_MANIFEST_PATH = ROOT / "config" / "client-mvp-tools.json"

KNOWN_STDERR_SUMMARIES: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"Failed to resolve python3 via which command"),
        "python3 lookup fell back to system path",
    ),
    (
        re.compile(r"Python stderr: kicad-python library not found"),
        "IPC backend unavailable (kicad-python missing)",
    ),
    (
        re.compile(r"Python stderr: Using SWIG backend"),
        "SWIG backend active",
    ),
)


class McpStdioClient:
    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self.process = process
        self.next_id = 1

    def send(self, payload: dict[str, Any]) -> None:
        assert self.process.stdin is not None
        body = (json.dumps(payload) + "\n").encode("utf-8")
        self.process.stdin.write(body)
        self.process.stdin.flush()

    def recv(self, timeout: float = 10.0) -> dict[str, Any]:
        assert self.process.stdout is not None
        deadline = time.time() + timeout

        def read_available(count: int | None = None) -> bytes:
            while True:
                remaining = deadline - time.time()
                if remaining <= 0:
                    raise TimeoutError("Timed out waiting for MCP response from server")
                ready, _, _ = select.select([self.process.stdout], [], [], remaining)
                if ready:
                    if count is None:
                        chunk = self.process.stdout.readline()
                    else:
                        chunk = self.process.stdout.read(count)
                    if chunk:
                        return chunk
                if self.process.poll() is not None:
                    raise RuntimeError(
                        f"MCP process exited early with code {self.process.returncode}"
                    )

        line = read_available()
        return json.loads(line.decode("utf-8"))

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        request_id = self.next_id
        self.next_id += 1
        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        self.send(payload)

        while True:
            message = self.recv()
            if message.get("id") == request_id:
                return message

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self.send(payload)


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
        client.request(
            "tools/call",
            {"name": name, "arguments": arguments or {}},
        ),
        f"tools/call:{name}",
    )


def load_expected_tools() -> set[str]:
    manifest = json.loads(MVP_MANIFEST_PATH.read_text(encoding="utf-8"))
    return {entry["tool_name"] for entry in manifest["tools"]}


class WorkflowRunArtifacts:
    def __init__(
        self,
        test_name: str,
        artifacts_dir: str | None = None,
        keep_temp: str = "on-failure",
    ) -> None:
        self.test_name = test_name
        self.artifacts_dir = Path(artifacts_dir).resolve() if artifacts_dir else None
        self.keep_temp = keep_temp
        self.temp_dir: Path | None = None

    def create_temp_dir(self, prefix: str, base_dir: str = "/tmp") -> Path:
        self.temp_dir = Path(tempfile.mkdtemp(prefix=prefix, dir=base_dir))
        return self.temp_dir

    def finalize(
        self,
        *,
        success: bool,
        stderr_lines: list[str],
        extra_files: list[str] | None = None,
    ) -> Path | None:
        preserve = self.keep_temp == "always" or (
            self.keep_temp == "on-failure" and not success
        )

        if not preserve:
            if self.temp_dir and self.temp_dir.exists():
                shutil.rmtree(self.temp_dir, ignore_errors=True)
            return None

        if self.artifacts_dir:
            case_dir = self.artifacts_dir / self.test_name
            if case_dir.exists():
                shutil.rmtree(case_dir, ignore_errors=True)
            case_dir.mkdir(parents=True, exist_ok=True)

            if self.temp_dir and self.temp_dir.exists():
                shutil.copytree(self.temp_dir, case_dir / "project", dirs_exist_ok=True)
                shutil.rmtree(self.temp_dir, ignore_errors=True)

            stderr_path = case_dir / "stderr.log"
            stderr_path.write_text("".join(stderr_lines), encoding="utf-8")

            metadata = {
                "testName": self.test_name,
                "preserved": True,
                "sourceTempDir": str(self.temp_dir) if self.temp_dir else None,
                "extraFiles": [path for path in (extra_files or []) if path],
            }
            (case_dir / "artifacts.json").write_text(
                json.dumps(metadata, indent=2) + "\n",
                encoding="utf-8",
            )
            return case_dir

        return self.temp_dir


def _probe_python_dependencies(modules: list[str]) -> list[str]:
    if not modules:
        return []

    probe = (
        "import importlib.util, sys\n"
        "missing = [name for name in sys.argv[1:] if importlib.util.find_spec(name) is None]\n"
        "print('\\n'.join(missing))"
    )
    completed = subprocess.run(
        [sys.executable, "-c", probe, *modules],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        stderr = completed.stderr.strip() or completed.stdout.strip()
        raise RuntimeError(
            f"Failed to probe Python dependencies with {sys.executable}: {stderr}"
        )
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def ensure_prerequisites(
    entrypoint: Path,
    *,
    require_pcbnew: bool = False,
    require_schematic_deps: bool = False,
    require_kicad_cli: bool = False,
) -> None:
    if shutil.which("node") is None:
        raise RuntimeError("`node` is not installed or not on PATH")
    if not entrypoint.exists():
        raise RuntimeError(
            f"Built MCP entrypoint not found: {entrypoint}\n"
            "Run `npm install` and `npm run build` first."
        )

    required_modules: list[str] = []
    if require_pcbnew:
        required_modules.append("pcbnew")
    if require_schematic_deps:
        required_modules.extend(["skip", "sexpdata"])

    missing_modules = _probe_python_dependencies(required_modules)
    if missing_modules:
        missing_text = ", ".join(missing_modules)
        raise RuntimeError(
            "Required KiCad Python dependencies are missing: "
            f"{missing_text}. Ensure the KiCad Python environment is available to `{sys.executable}`."
        )

    if require_kicad_cli and shutil.which("kicad-cli") is None:
        raise RuntimeError(
            "`kicad-cli` is required for this workflow but was not found on PATH"
        )


def resolve_requested_log_level(env: dict[str, str] | None = None) -> str:
    source = env if env is not None else os.environ
    level_name = source.get("KICAD_MCP_PY_LOG_LEVEL") or source.get("LOG_LEVEL") or "warn"
    return str(level_name).strip().lower()


def should_emit_verbose_warnings(env: dict[str, str] | None = None) -> bool:
    return resolve_requested_log_level(env) in VERBOSE_WARNING_LEVELS


def build_server_env(extra_env: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env.setdefault("LOG_LEVEL", "warn")
    env.setdefault("KICAD_MCP_PY_LOG_LEVEL", "warn")
    if extra_env:
        env.update(extra_env)
    return env


def start_server_process(
    entrypoint: Path, extra_env: dict[str, str] | None = None
) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        ["node", str(entrypoint)],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=build_server_env(extra_env),
    )


class ManagedServerSession:
    def __init__(
        self,
        entrypoint: Path,
        timeout: float,
        *,
        extra_env: dict[str, str] | None = None,
        quiet: bool = False,
    ) -> None:
        self.entrypoint = entrypoint
        self.timeout = timeout
        self.extra_env = extra_env
        self.quiet = quiet
        self.process: subprocess.Popen[bytes] | None = None
        self.stderr_lines: collections.deque[str] = collections.deque(maxlen=200)
        self._stderr_thread: threading.Thread | None = None

    def __enter__(self) -> "ManagedServerSession":
        self.process = start_server_process(self.entrypoint, self.extra_env)

        def drain_stderr() -> None:
            if self.process is None or self.process.stderr is None:
                return
            for line in self.process.stderr:
                self.stderr_lines.append(line.decode("utf-8", errors="replace"))

        self._stderr_thread = threading.Thread(target=drain_stderr, daemon=True)
        self._stderr_thread.start()
        return self

    def initialize_client(
        self, client_name: str, client_version: str = "1.0.0"
    ) -> McpStdioClient:
        if self.process is None:
            raise RuntimeError("ManagedServerSession has not been started")

        client = McpStdioClient(self.process)
        assert_success(
            client.request(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "clientInfo": {"name": client_name, "version": client_version},
                    "capabilities": {},
                },
            ),
            "initialize",
        )
        client.notify("notifications/initialized")
        return client

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.process is not None:
            with contextlib.suppress(OSError):
                if self.process.stdin:
                    self.process.stdin.close()

            if self.process.poll() is None:
                try:
                    self.process.terminate()
                    self.process.wait(timeout=self.timeout)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=self.timeout)

        if self._stderr_thread is not None:
            self._stderr_thread.join(timeout=1.0)
        emit_stderr_summary(list(self.stderr_lines), quiet=self.quiet)


def add_standard_workflow_args(
    parser: argparse.ArgumentParser,
    *,
    default_timeout: float = 5.0,
    include_artifacts: bool = True,
    include_quiet: bool = True,
) -> argparse.ArgumentParser:
    parser.add_argument(
        "--entrypoint",
        default=str(DEFAULT_ENTRYPOINT),
        help="Path to the built MCP server entrypoint",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=default_timeout,
        help="Shutdown timeout in seconds",
    )
    if include_artifacts:
        parser.add_argument(
            "--artifacts-dir", help="Optional directory to save failure artifacts"
        )
        parser.add_argument(
            "--keep-temp",
            choices=["never", "on-failure", "always"],
            default="on-failure",
            help="Whether to preserve temporary test projects",
        )
    if include_quiet:
        parser.add_argument(
            "--quiet", action="store_true", help="Reduce non-error output"
        )
    return parser


def emit_stderr_summary(
    lines: list[str],
    *,
    quiet: bool = False,
    verbose_warnings: bool | None = None,
) -> None:
    summary_counts: collections.Counter[str] = collections.Counter()
    passthrough_lines: list[str] = []
    matched_warning_lines: list[str] = []

    if verbose_warnings is None:
        verbose_warnings = should_emit_verbose_warnings()

    for raw_line in lines:
        line = raw_line.strip()
        if not line or line == "KiCAD MCP SERVER READY":
            continue

        matched = False
        for pattern, summary in KNOWN_STDERR_SUMMARIES:
            if pattern.search(line):
                summary_counts[summary] += 1
                matched_warning_lines.append(line)
                matched = True
                break

        if not matched:
            passthrough_lines.append(line)

    if not quiet:
        for line in passthrough_lines:
            print(line, file=sys.stderr)
        if verbose_warnings:
            for line in matched_warning_lines:
                print(line, file=sys.stderr)

    if summary_counts and not quiet:
        formatted = ", ".join(
            f"{summary} x{count}" for summary, count in sorted(summary_counts.items())
        )
        print(f"Startup summary: {formatted}.", file=sys.stderr)


def assert_success(response: dict[str, Any], method: str) -> dict[str, Any]:
    if "error" in response:
        raise RuntimeError(f"{method} failed: {response['error']}")
    result = response.get("result")
    if not isinstance(result, dict):
        raise RuntimeError(f"{method} returned unexpected payload: {response}")
    return result


def run_smoke_test(entrypoint: Path, timeout: float, quiet: bool = False) -> None:
    ensure_prerequisites(entrypoint)
    expected_tools = load_expected_tools()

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

        init_result = assert_success(
            client.request(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "clientInfo": {"name": "kicad-mcp-smoke-test", "version": "1.0.0"},
                    "capabilities": {},
                },
            ),
            "initialize",
        )

        client.notify("notifications/initialized")

        server_info = init_result.get("serverInfo", {})
        if server_info.get("name") != "kicad-mcp-server":
            raise RuntimeError(f"Unexpected serverInfo.name: {server_info}")

        tools_result = assert_success(client.request("tools/list"), "tools/list")
        tools = tools_result.get("tools", [])
        tool_names = {tool.get("name") for tool in tools if isinstance(tool, dict)}
        missing_tools = sorted(expected_tools - tool_names)
        if missing_tools:
            raise RuntimeError(f"MVP tools missing from tools/list: {missing_tools}")

        resources_result = assert_success(
            client.request("resources/list"), "resources/list"
        )
        resources = resources_result.get("resources", [])
        if not isinstance(resources, list):
            raise RuntimeError("resources/list did not return a resource list")

        prompts_result = assert_success(client.request("prompts/list"), "prompts/list")
        prompts = prompts_result.get("prompts", [])
        if not isinstance(prompts, list):
            raise RuntimeError("prompts/list did not return a prompt list")

        if not quiet:
            print(
                "STDIO smoke test passed: "
                f"{len(tools)} tools, {len(resources)} resources, {len(prompts)} prompts."
            )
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

    emit_stderr_summary(list(stderr_lines), quiet=quiet)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--entrypoint",
        default=str(DEFAULT_ENTRYPOINT),
        help="Path to the built MCP server entrypoint",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Shutdown timeout in seconds",
    )
    parser.add_argument("--quiet", action="store_true", help="Reduce non-error output")
    args = parser.parse_args()

    try:
        run_smoke_test(Path(args.entrypoint), args.timeout, args.quiet)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
