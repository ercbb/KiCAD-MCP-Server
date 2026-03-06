# KiCAD MCP Optimization TODO

This document tracks the next practical improvements for the KiCAD MCP server after the current MCP/client compatibility work.

Current baseline:
- External MCP boundary is TypeScript only
- `Codex / Claude Code / OpenCode` can connect over STDIO
- `npm run verify:contracts` passes
- `npm run test:smoke` passes
- `npm run test:e2e` passes

## P0: Keep the Current Design Loop Stable

- [x] Add a single Python E2E suite runner instead of chaining 5 npm scripts
- [x] Merge repeated workflow startup summaries into one final test report
- [x] Add machine-readable E2E output (`json` or `junit`) for CI
- [x] Fail fast when a required KiCad dependency is missing
- [x] Make CI artifacts include generated logs and temporary test projects on failure

## P0: Improve Real Schematic -> PCB Workflow

- [x] Add one full cross-domain workflow regression:
  `create_project -> create schematic -> add components -> wire nets -> generate netlist -> place footprints -> route trace -> run drc`
- [x] Validate that schematic nets and PCB nets remain consistent after netlist generation
- [x] Add regression coverage for `add_schematic_wire`, `add_schematic_connection`, and `add_schematic_net_label`
- [x] Add a tested footprint-assignment step between schematic and board placement
- [x] Add one small reference project example that the MCP can recreate end to end

## P1: Reduce Remaining Runtime Noise

- [x] Convert repeated startup warnings into a single startup capability summary inside the server
- [x] Distinguish expected environment warnings from actionable failures in logs
- [x] Optionally suppress known benign warnings during E2E unless `LOG_LEVEL=info/debug`
- [x] Add a `--quiet` test mode for smoke and workflow scripts

## P1: Strengthen Backend Handling

- [x] Detect and report active backend clearly in every relevant workflow result
- [x] Improve IPC backend availability checks and recovery paths
- [x] Add explicit tests for IPC mode when KiCad IPC is enabled
- [x] Document the exact behavioral differences between IPC and SWIG
- [ ] Reduce SWIG-specific limitations that affect board editing workflows

## P1: Tighten Tool Contracts Further

- [x] Generate more of the TS tool schemas directly from the manifest layer
- [x] Generate Python dispatch/schema metadata from the same source where practical
- [x] Add contract checks for return payload shape, not just tool presence
- [x] Add a compatibility snapshot for the 27 MVP tools
- [x] Mark deprecated aliases explicitly in docs and eventually remove them

## P1: Improve Client Usability

- [x] Add copy-paste config examples specifically for Codex
- [x] Add copy-paste config examples specifically for OpenCode
- [x] Add a "first successful board" walkthrough for STDIO clients
- [x] Add a troubleshooting section for common client-side failures:
  wrong entrypoint, missing `dist`, bad `PYTHONPATH`, wrong Python executable

## P2: Expand Useful Design Operations

- [x] Add tested support for footprint search and selection during placement workflows
- [x] Add stronger board outline editing coverage
- [x] Add copper pour / zone workflow tests
- [x] Add export workflow coverage for Gerber, drill, and PDF outputs
- [x] Add BOM generation and validation tests

## P2: JLCPCB and Supply Chain Work

- [x] Separate "no credentials configured" from true JLCPCB integration errors
- [x] Add non-network local-library regression coverage
- [x] Add tested mapping from selected parts to KiCad footprints
- [x] Add BOM-cost optimization workflow examples

## P2: Documentation Cleanup

- [x] Reconcile `README.md`, `ROADMAP.md`, and status docs so they reflect the current architecture
- [x] Update tool counts and category counts wherever old numbers remain
- [x] Add an architecture doc focused on the current TS MCP -> Python bridge -> KiCad backend design
- [x] Add a maintenance doc describing how manifest/category/metadata generation works

## P3: Longer-Term Refactors

- [x] Move more repeated smoke-test helpers into shared Python utilities
- [ ] Consider session-scoped state instead of relying so heavily on one process-global project context
  Current progress:
  - Python bridge tracks multiple internal sessions
  - selected project/board tools now accept `sessionId`
  - external regression coverage exists for alpha/beta session switching
- [ ] Introduce richer structured errors from Python to Node
- [ ] Add performance benchmarks for larger boards and larger symbol libraries
- [ ] Evaluate whether router discovery still earns its complexity cost for code-first MCP clients

## Good Next Task

If resuming later, the best next engineering task is:

1. Continue reducing SWIG-specific limitations that affect board editing workflows.
2. Expand `sessionId` support beyond the current project/board subset and reduce remaining process-global assumptions.
3. Introduce richer structured errors from Python to Node.
