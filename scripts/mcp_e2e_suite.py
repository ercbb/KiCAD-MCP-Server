#!/usr/bin/env python3
"""
Run the E2E smoke/workflow scripts through one Python suite entrypoint.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from mcp_stdio_smoke_test import (
    DEFAULT_ENTRYPOINT,
    ensure_prerequisites,
    resolve_requested_log_level,
    should_emit_verbose_warnings,
)


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
STARTUP_SUMMARY_PREFIX = "Startup summary:"
STARTUP_ENTRY_PATTERN = re.compile(r"(.+?) x(\d+)$")
WARNING_LINE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bWARN(?:ING)?\b", re.IGNORECASE),
    re.compile(r"\busing SWIG backend\b", re.IGNORECASE),
    re.compile(r"\bkicad-python library not found\b", re.IGNORECASE),
)
BACKEND_PATTERN = re.compile(r"\bbackend=(ipc|swig)\b", re.IGNORECASE)


@dataclass
class SuiteResult:
    name: str
    script: str
    returncode: int
    duration_seconds: float
    stdout: str
    stderr: str

    @property
    def status(self) -> str:
        if " skipped:" in self.stdout.lower() or self.stdout.lower().startswith("ipc workflow test skipped:"):
            return "skipped"
        return "passed" if self.returncode == 0 else "failed"

    @property
    def backend(self) -> str | None:
        match = BACKEND_PATTERN.search(self.stdout)
        if not match:
            return None
        return match.group(1).lower()


def is_warning_line(line: str) -> bool:
    normalized = line.strip()
    if not normalized:
        return False
    if re.search(r"\b(ERROR|Traceback|Exception|FAILED|failure)\b", normalized, re.IGNORECASE):
        return False
    return any(pattern.search(normalized) for pattern in WARNING_LINE_PATTERNS)


def split_stderr(
    stderr: str,
) -> tuple[list[str], collections.Counter[str], list[str], list[str]]:
    passthrough: list[str] = []
    summaries: collections.Counter[str] = collections.Counter()
    warning_lines: list[str] = []
    actionable_lines: list[str] = []

    for raw_line in stderr.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if not line.startswith(STARTUP_SUMMARY_PREFIX):
            passthrough.append(line)
            continue

        payload = line[len(STARTUP_SUMMARY_PREFIX) :].strip().rstrip(".")
        for entry in payload.split(","):
            entry = entry.strip()
            match = STARTUP_ENTRY_PATTERN.match(entry)
            if match:
                summaries[match.group(1).strip()] += int(match.group(2))
            elif entry:
                summaries[entry] += 1

    for line in passthrough:
        if is_warning_line(line):
            warning_lines.append(line)
        else:
            actionable_lines.append(line)

    return passthrough, summaries, warning_lines, actionable_lines


def build_suite(with_ipc: bool = False) -> list[tuple[str, str]]:
    suite = [
        ("stdio-smoke", "mcp_stdio_smoke_test.py"),
        ("workflow-smoke", "mcp_workflow_smoke_test.py"),
        ("session-workflow", "mcp_session_workflow_test.py"),
        ("board-workflow", "mcp_board_workflow_smoke_test.py"),
        ("routing-workflow", "mcp_routing_workflow_smoke_test.py"),
        ("component-workflow", "mcp_component_workflow_smoke_test.py"),
        ("local-library-workflow", "mcp_local_library_workflow_test.py"),
        ("jlcpcb-mapping-workflow", "mcp_jlcpcb_mapping_workflow_test.py"),
        ("bom-cost-workflow", "mcp_bom_cost_workflow_test.py"),
        ("export-workflow", "mcp_export_workflow_smoke_test.py"),
        ("cross-domain-workflow", "mcp_cross_domain_workflow_test.py"),
    ]
    if with_ipc:
        suite.append(("ipc-workflow", "mcp_ipc_workflow_test.py"))
    return suite


def supports_workflow_artifacts(script_name: str) -> bool:
    return script_name not in ("mcp_stdio_smoke_test.py", "mcp_ipc_workflow_test.py")


def run_script(
    script_name: str,
    timeout: float | None,
    artifacts_dir: Path | None = None,
    keep_temp: str = "on-failure",
) -> SuiteResult:
    script_path = SCRIPTS_DIR / script_name
    started_at = time.perf_counter()
    command = [sys.executable, str(script_path)]
    if artifacts_dir and supports_workflow_artifacts(script_name):
        command.extend(["--artifacts-dir", str(artifacts_dir)])
        command.extend(["--keep-temp", keep_temp])
    if script_name == "mcp_ipc_workflow_test.py":
        command.append("--skip-if-unavailable")
    completed = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    duration_seconds = time.perf_counter() - started_at
    return SuiteResult(
        name=script_path.stem,
        script=script_name,
        returncode=completed.returncode,
        duration_seconds=duration_seconds,
        stdout=completed.stdout.strip(),
        stderr=completed.stderr.strip(),
    )


def print_case_output(
    result: SuiteResult, *, quiet: bool = False, verbose_warnings: bool = False
) -> None:
    if quiet and result.returncode == 0:
        return
    print(
        f"[{result.status.upper()}] {result.script} "
        f"({result.duration_seconds:.2f}s)"
    )
    if result.stdout:
        print(result.stdout)
    _, _, warning_lines, actionable_lines = split_stderr(result.stderr)
    if actionable_lines:
        print("\n".join(actionable_lines), file=sys.stderr)
    elif warning_lines and not quiet and verbose_warnings:
        print("\n".join(warning_lines), file=sys.stderr)


def print_final_report(
    results: list[SuiteResult],
    suite_startup_summary: collections.Counter[str],
    *,
    verbose_warnings: bool = False,
    requested_log_level: str = "warn",
) -> None:
    passed = sum(1 for result in results if result.status == "passed")
    failed = sum(1 for result in results if result.status == "failed")
    skipped = sum(1 for result in results if result.status == "skipped")
    total_duration = sum(result.duration_seconds for result in results)
    backend_counts: collections.Counter[str] = collections.Counter(
        result.backend for result in results if result.backend
    )

    print("\nFinal E2E report")
    total_warning_lines = 0
    total_actionable_lines = 0
    for result in results:
        _, _, warning_lines, actionable_lines = split_stderr(result.stderr)
        total_warning_lines += len(warning_lines)
        total_actionable_lines += len(actionable_lines)
        print(
            f"- {result.status.upper():6} {result.script:<32} "
            f"{result.duration_seconds:>6.2f}s"
        )
    print(
        f"Summary: passed={passed}, failed={failed}, skipped={skipped}, total={len(results)}, "
        f"duration={total_duration:.2f}s"
    )
    if backend_counts:
        formatted_backends = ", ".join(
            f"{backend} x{count}" for backend, count in sorted(backend_counts.items())
        )
        print(f"Backend summary: {formatted_backends}")
    print(
        f"Stderr classification: warnings={total_warning_lines}, actionable={total_actionable_lines}"
    )
    if total_warning_lines and not verbose_warnings:
        print(
            "Benign warning details suppressed at "
            f"LOG_LEVEL={requested_log_level}; use info/debug to expand them."
        )
    if suite_startup_summary:
        formatted = ", ".join(
            f"{summary} x{count}"
            for summary, count in sorted(suite_startup_summary.items())
        )
        print(f"Suite startup summary: {formatted}.")


def write_json_report(
    path: Path,
    results: list[SuiteResult],
    suite_startup_summary: collections.Counter[str],
) -> None:
    payload = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "summary": {
            "total": len(results),
            "passed": sum(1 for result in results if result.status == "passed"),
            "failed": sum(1 for result in results if result.status == "failed"),
            "skipped": sum(1 for result in results if result.status == "skipped"),
            "durationSeconds": round(sum(result.duration_seconds for result in results), 3),
        },
        "startupSummary": dict(sorted(suite_startup_summary.items())),
        "backendSummary": dict(
            sorted(
                collections.Counter(
                    result.backend for result in results if result.backend
                ).items()
            )
        ),
        "results": [
            {
                **asdict(result),
                "status": result.status,
                "backend": result.backend,
                "warningLines": split_stderr(result.stderr)[2],
                "actionableLines": split_stderr(result.stderr)[3],
            }
            for result in results
        ],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--entrypoint",
        default=str(DEFAULT_ENTRYPOINT),
        help="Path to the built MCP server entrypoint",
    )
    parser.add_argument(
        "--json-report",
        type=Path,
        help="Optional path to write the suite result as JSON",
    )
    parser.add_argument(
        "--per-test-timeout",
        type=float,
        default=None,
        help="Optional timeout in seconds applied to each test script",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help="Optional directory to collect failure artifacts from workflow scripts",
    )
    parser.add_argument(
        "--keep-temp",
        choices=["never", "on-failure", "always"],
        default="on-failure",
        help="Whether workflow scripts should preserve temporary projects",
    )
    parser.add_argument("--quiet", action="store_true", help="Reduce non-error output")
    parser.add_argument(
        "--with-ipc",
        action="store_true",
        help="Include the explicit IPC workflow test (skips cleanly if IPC is unavailable)",
    )
    args = parser.parse_args()

    try:
        ensure_prerequisites(
            Path(args.entrypoint),
            require_pcbnew=True,
            require_schematic_deps=True,
            require_kicad_cli=True,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    requested_log_level = resolve_requested_log_level()
    verbose_warnings = should_emit_verbose_warnings()

    results: list[SuiteResult] = []
    suite_startup_summary: collections.Counter[str] = collections.Counter()
    for _, script_name in build_suite(args.with_ipc):
        try:
            result = run_script(
                script_name,
                args.per_test_timeout,
                args.artifacts_dir,
                args.keep_temp,
            )
        except subprocess.TimeoutExpired as exc:
            duration_seconds = exc.timeout if exc.timeout is not None else 0.0
            result = SuiteResult(
                name=Path(script_name).stem,
                script=script_name,
                returncode=124,
                duration_seconds=duration_seconds,
                stdout=(exc.stdout or "").strip(),
                stderr=((exc.stderr or "").strip() + "\nTimed out").strip(),
            )
        results.append(result)
        _, startup_summary, _, _ = split_stderr(result.stderr)
        suite_startup_summary.update(startup_summary)
        print_case_output(result, quiet=args.quiet, verbose_warnings=verbose_warnings)
        if result.returncode != 0:
            break

    print_final_report(
        results,
        suite_startup_summary,
        verbose_warnings=verbose_warnings,
        requested_log_level=requested_log_level,
    )

    if args.json_report:
        write_json_report(args.json_report, results, suite_startup_summary)

    return 0 if all(result.status != "failed" for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
