#!/usr/bin/env python3
"""
Verify that generated contract artifacts are up to date.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from generate_mvp_doc import OUTPUT_PATH as MVP_DOC_PATH, build_mvp_doc
from generate_mvp_snapshot import OUTPUT_PATH as MVP_SNAPSHOT_PATH, build_mvp_snapshot
from generate_python_mvp_metadata import (
    OUTPUT_PATH as PYTHON_MVP_METADATA_PATH,
    build_python_mvp_metadata,
)
from generate_tool_metadata import OUTPUT_PATH as TOOL_METADATA_PATH, build_tool_metadata


def verify_text(path: Path, expected: str, errors: list[str]) -> None:
    if not path.exists():
        errors.append(f"Missing generated file: {path}")
        return

    current = path.read_text()
    if current != expected:
        errors.append(f"Out-of-date generated file: {path}")


def main() -> int:
    errors: list[str] = []

    verify_text(
        TOOL_METADATA_PATH,
        json.dumps(build_tool_metadata(), indent=2) + "\n",
        errors,
    )
    verify_text(MVP_DOC_PATH, build_mvp_doc(), errors)
    verify_text(
        MVP_SNAPSHOT_PATH,
        json.dumps(build_mvp_snapshot(), indent=2) + "\n",
        errors,
    )
    verify_text(PYTHON_MVP_METADATA_PATH, build_python_mvp_metadata(), errors)

    if errors:
        print("Generated artifact verification failed:")
        for error in errors:
            print(f"- {error}")
        print("Run the generator scripts to refresh derived files.")
        return 1

    print("Generated artifact verification passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
