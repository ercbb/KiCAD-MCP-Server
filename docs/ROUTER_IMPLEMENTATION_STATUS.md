# Router Implementation Status

This file tracks the current router implementation state, not the older 59-tool phase.

## Current Status

- Router metadata: implemented
- Build status: passing in the current local workflow
- Backwards compatibility: preserved
- Token optimization via hard tool hiding: still pending

## Current Counts

- Total server tools: `100`
- Direct MVP tools: `27`
- Routed tools: `69`
- Router tools: `4`
- Visible routed categories: `11`

## What Is Implemented

- `src/tools/registry.ts`
  - loads direct-tool metadata from `client-mvp-tools.json`
  - loads routed category metadata from `tool-categories.json`
  - exposes stats/search/category lookup helpers
- `src/tools/router.ts`
  - `list_tool_categories`
  - `get_category_tools`
  - `search_tools`
  - `execute_tool`
- `src/server.ts`
  - registers router tools during startup

## Current Category Distribution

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

## What Clients Get Today

- full STDIO server tool surface remains available
- router tools provide an additional discovery layer
- direct tools are treated as the MVP client surface
- routed tools are grouped for search/browse/execute flows

## Still Pending

- stronger token optimization for clients that should not see the entire tool surface directly
- broader documentation cleanup across older router design notes
- keeping inventory docs aligned when tool metadata changes
