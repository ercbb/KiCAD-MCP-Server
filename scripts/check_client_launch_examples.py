#!/usr/bin/env python3
"""
Validate client launch examples and generic stdio client documentation.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = ROOT / "config" / "client-launch-spec.json"
DOC_PATH = ROOT / "docs" / "CLIENT_CONFIGURATION.md"

CONFIG_PATHS = [
    ROOT / "config" / "linux-config.example.json",
    ROOT / "config" / "macos-config.example.json",
    ROOT / "config" / "windows-config.example.json",
    ROOT / "config" / "claude-desktop-config.json",
]


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_server_entry(
    label: str, entry: dict, command: str, entrypoint: str, optional_env: set[str]
) -> list[str]:
    errors: list[str] = []

    if entry.get("command") != command:
        errors.append(f"{label}: expected command '{command}'")

    args = entry.get("args")
    if not isinstance(args, list) or not any(
        isinstance(arg, str) and arg.replace("\\", "/").endswith(entrypoint)
        for arg in args
    ):
        errors.append(f"{label}: args must include '{entrypoint}'")

    env = entry.get("env", {})
    if not isinstance(env, dict):
        errors.append(f"{label}: env must be an object when present")
    else:
        unknown = sorted(set(env) - optional_env)
        if unknown:
            errors.append(f"{label}: unsupported env keys {unknown}")

    return errors


def validate_configs(spec: dict) -> list[str]:
    errors: list[str] = []
    command = spec["command"]
    entrypoint = spec["entrypoint"]
    optional_env = set(spec["optionalEnv"])

    for config_path in CONFIG_PATHS:
        data = load_json(config_path)
        servers = data.get("mcpServers")
        if not isinstance(servers, dict) or not servers:
            errors.append(f"{config_path.name}: missing mcpServers object")
            continue

        for name, entry in servers.items():
            if not isinstance(entry, dict):
                errors.append(f"{config_path.name}:{name}: server entry must be an object")
                continue
            errors.extend(
                validate_server_entry(
                    f"{config_path.name}:{name}",
                    entry,
                    command,
                    entrypoint,
                    optional_env,
                )
            )

    return errors


def validate_docs(spec: dict) -> list[str]:
    content = DOC_PATH.read_text(encoding="utf-8")
    errors: list[str] = []

    required_terms = [
        "Codex",
        "OpenCode",
        "Generic STDIO Client",
        spec["entrypoint"],
        spec["transport"],
    ]
    for term in required_terms:
        if term not in content:
            errors.append(f"CLIENT_CONFIGURATION.md is missing '{term}'")

    return errors


def main() -> int:
    spec = load_json(SPEC_PATH)
    errors = validate_configs(spec) + validate_docs(spec)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(
        "Client launch example check passed for "
        f"{len(CONFIG_PATHS)} config files and generic stdio client docs."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
