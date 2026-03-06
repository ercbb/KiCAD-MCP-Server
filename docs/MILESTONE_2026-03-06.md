# Milestone Snapshot - 2026-03-06

This file records the current engineering checkpoint after the MCP compatibility, workflow, contract, and session-groundwork passes completed on 2026-03-06.

## Current Status

- Project state: usable development milestone
- External boundary: TypeScript MCP server over STDIO
- Default backend in this environment: SWIG
- IPC status in this environment: unavailable because `kicad-python` is not installed
- Public session support: partial

## Verified Today

The following checks were run successfully on 2026-03-06:

- `python3 scripts/mcp_stdio_smoke_test.py --quiet`
- `python3 scripts/mcp_e2e_suite.py --quiet`
- `npm run verify:contracts`

Observed result summary:

- smoke: passed
- E2E suite: `passed=11, failed=0, skipped=0`
- contract checks: passed

## What Is Working

The current checked-in state has regression coverage for:

- project lifecycle
- board workflow
- routing workflow
- component workflow
- cross-domain schematic -> PCB workflow
- export workflow
- local library workflow
- JLCPCB local mapping workflow
- BOM cost workflow
- external multi-session workflow

The current contract/tooling layer also validates:

- generated artifacts
- MVP tool contract
- category contract
- client launch examples
- return payload shape
- deprecated aliases

## Notable Capabilities Landed

- unified Python E2E suite runner
- machine-readable suite output
- startup warning consolidation into capability summary
- fail-fast prerequisite checks
- failure artifact preservation
- `--quiet` workflow/suite mode
- backend visibility in workflow and suite results
- documented IPC vs SWIG behavior
- manifest-backed TS tool registration
- Python metadata generation from shared manifest sources
- compatibility snapshot for MVP tools
- local-library and non-network supply-chain regressions
- partial public `sessionId` support on selected project/board tools

## Current Public `sessionId` Surface

The following tools now accept optional `sessionId`:

- `create_project`
- `open_project`
- `save_project`
- `get_project_info`
- `set_board_size`
- `get_board_info`
- `get_board_extents`

This is not full sessionization of the MCP surface yet. It is a controlled subset backed by regression coverage.

## Known Limits At This Milestone

- SWIG remains the active backend in this environment
- SWIG board editing still has real limitations compared with IPC
- KiCad UI does not get true real-time updates under SWIG
- zone refill remains intentionally constrained on SWIG to avoid known crashes
- session-scoped state is only partial; many tools still rely on process-global assumptions
- structured Python -> Node error modeling is still incomplete

## Recommended Interpretation

This milestone is suitable for:

- local MCP client usage over STDIO
- iterative development against the current tool surface
- CI-style contract and workflow validation
- non-network reproducible regression coverage

This milestone is not yet the same as:

- full IPC-ready interactive production UX
- fully session-scoped multi-project isolation across all tools
- fully normalized structured error contracts across the whole bridge

## Next Engineering Priorities

1. Reduce remaining SWIG-specific board-editing limitations.
2. Expand `sessionId` support beyond the current project/board subset.
3. Introduce richer structured errors from Python to Node.

## Related Documents

- [TODO_OPTIMIZATION.md](/home/sclock/KiCAD-MCP-Server/docs/TODO_OPTIMIZATION.md)
- [ARCHITECTURE.md](/home/sclock/KiCAD-MCP-Server/docs/ARCHITECTURE.md)
- [BACKEND_BEHAVIOR.md](/home/sclock/KiCAD-MCP-Server/docs/BACKEND_BEHAVIOR.md)
- [CLIENT_CONFIGURATION.md](/home/sclock/KiCAD-MCP-Server/docs/CLIENT_CONFIGURATION.md)
