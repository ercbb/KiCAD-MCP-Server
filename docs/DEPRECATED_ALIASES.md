# Deprecated Aliases

This document tracks command names that still work for compatibility but are no longer the preferred external client surface.

## Current Deprecated Aliases

| Deprecated Name | Preferred Name | Scope | Reason |
| --- | --- | --- | --- |
| `add_schematic_wire` | `add_wire` | external MCP naming | `add_wire` is the stable MVP client-facing name; `add_schematic_wire` remains as the backend/internal command name. |
| `add_text` | `add_board_text` | external MCP naming | `add_board_text` is clearer and matches the current board tool surface. `add_text` remains for compatibility with older internal or early client integrations. |

## Current Policy

- New client examples should use the preferred names only.
- Deprecated aliases may still appear in Python dispatch, IPC handler mappings, or older docs when they refer to internal/backend command names.
- When `tools/list` includes a deprecated alias, it is marked `deprecated: true` and its description points to the preferred replacement.

## Removal Criteria

Only remove a deprecated alias after:

1. the preferred name is documented everywhere user-facing
2. tests and examples no longer call the alias
3. compatibility impact is reviewed for existing MCP clients
