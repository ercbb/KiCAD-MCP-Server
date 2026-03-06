# Router Architecture

This document describes the current router metadata layer in the KiCAD MCP server.

## Current Shape

The current STDIO build exposes:

- `100` tools
- `13` resources
- `17` prompts

Inside that tool surface, the router metadata currently splits tools into:

- `27` direct MVP tools
- `69` routed tools
- `4` router tools
- `11` visible routed categories

Important: the server still exposes the full 100-tool STDIO surface today. The router metadata is used for discovery, grouping, and client guidance; it is not yet a hard visibility filter for every client.

## Router Layers

- Direct tools:
  - high-frequency MVP operations that clients can call directly
- Router tools:
  - `list_tool_categories`
  - `get_category_tools`
  - `search_tools`
  - `execute_tool`
- Routed tools:
  - grouped behind category metadata for discovery and narrowing

## Current Routed Categories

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

## Current Behavior

- `list_tool_categories` returns the visible routed categories and their tool counts
- `get_category_tools` returns the routed tools in a category
- `search_tools` searches category names plus tool metadata
- `execute_tool` runs a routed tool by name

Direct tools are excluded from routed category views so clients do not see the same tool twice in both surfaces.

## Current Tradeoff

The router metadata is useful today for:

- grouping a large tool surface into smaller conceptual buckets
- letting clients search by intent instead of memorizing every tool name
- preserving one TypeScript MCP boundary while still describing a more structured tool map

What is still pending:

- stricter tool-surface pruning for clients that benefit from fewer directly-advertised tools
- more aggressive token reduction based on routed-only visibility

## Source of Truth

Current counts come from:

- `config/client-mvp-tools.json`
- `config/tool-categories.json`
- `src/tools/registry.ts`
