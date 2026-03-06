# Tool Inventory

This document summarizes the current externally visible MCP surface.

## Current Surface

- Tools: `100`
- Resources: `13`
- Prompts: `17`

## Router Metadata Split

- Direct MVP tools: `27`
- Router tools: `4`
- Routed tools: `69`
- Visible routed categories: `11`

## Routed Category Counts

| Category | Routed tools |
|---|---:|
| `board` | 8 |
| `component` | 12 |
| `routing` | 9 |
| `drc` | 7 |
| `schematic` | 3 |
| `library` | 8 |
| `jlcpcb` | 5 |
| `datasheet` | 2 |
| `footprint` | 4 |
| `symbol` | 4 |
| `export` | 7 |

## Direct Surface Notes

The direct MVP surface is defined in `config/client-mvp-tools.json`.

The routed category surface is defined in `config/tool-categories.json`.

The runtime registry behavior is implemented in `src/tools/registry.ts`.

## Validation Source

The current counts above align with local smoke-test output from the current STDIO build:

- `100 tools`
- `13 resources`
- `17 prompts`
