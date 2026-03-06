# Current Architecture

This document describes the current production architecture of the KiCAD MCP server.

## Topology

The active runtime path is:

`MCP client -> TypeScript MCP server -> Python bridge -> KiCad backend -> KiCad data/UI`

The important boundary is:

- external MCP boundary: TypeScript only
- Python is an internal execution bridge, not a client-facing MCP server

## Main Components

### 1. TypeScript MCP entrypoint

Files:

- `src/index.ts`
- `src/server.ts`

Responsibilities:

- load config and log level
- create the MCP server
- register tools, resources, and prompts
- own the STDIO transport
- spawn and supervise the Python bridge
- validate startup prerequisites before serving requests
- collapse startup capability warnings into one `Startup summary: ...`

### 2. TypeScript MCP surface

The current STDIO build exposes:

- `100` tools
- `13` resources
- `17` prompts

The router metadata further divides the tool surface into:

- `27` direct MVP tools
- `69` routed tools
- `4` router tools
- `11` visible routed categories

This split is metadata for discovery and client guidance. The server still exposes the full STDIO tool surface today.

### 3. Python bridge

Primary file:

- `python/kicad_interface.py`

Responsibilities:

- initialize logging and environment diagnostics
- resolve backend preference from `KICAD_BACKEND`
- decide whether IPC is actually usable
- fall back to SWIG when allowed and necessary
- construct command handlers
- route internal `{command, params}` messages from Node to Python handlers
- annotate results with backend metadata such as `_backend`, `_realtime`, and `uiReloadRequired`

Important detail:

- when launched by the TypeScript server, Python runs in `KICAD_MCP_MODE=internal`
- in that mode it does not expose a separate external MCP boundary

### 4. KiCad backend layer

Files:

- `python/kicad_api/ipc_backend.py`
- `python/kicad_api/swig_backend.py`
- `python/kicad_api/factory.py`

Backend roles:

- IPC backend:
  - real-time operations against a running KiCad UI
  - requires `kicad-python` and IPC enablement in KiCad
- SWIG backend:
  - file-based operations through `pcbnew`
  - works without a running KiCad UI

Actual runtime behavior is hybrid:

- some commands have dedicated IPC handlers
- many schematic and file-oriented flows still rely on SWIG or file manipulation
- a single workflow can legitimately cross both execution styles

For exact backend behavior, see [BACKEND_BEHAVIOR.md](BACKEND_BEHAVIOR.md).

## Message Flow

### Startup

1. client launches `node dist/index.js`
2. `src/index.ts` loads config and constructs `KiCADMcpServer`
3. `src/server.ts` resolves the Python executable
4. `src/server.ts` validates prerequisites
5. `src/server.ts` spawns `python/kicad_interface.py`
6. Python evaluates IPC availability and SWIG fallback
7. Node connects MCP STDIO transport
8. Node emits a consolidated `Startup summary: ...` line if needed

### Request execution

1. MCP client sends a tool call over STDIO
2. TypeScript tool handler validates and normalizes parameters
3. TypeScript sends an internal command to Python
4. Python bridge selects:
   - IPC handler when available and healthy
   - otherwise SWIG / file-based handler
5. Python returns structured JSON
6. TypeScript wraps that result into MCP tool content
7. client receives the MCP response

### Result annotations

Python may add runtime metadata such as:

- `_backend`: `ipc` or `swig`
- `_realtime`: whether the command was served through an IPC real-time path
- `uiReloadRequired`: set on successful SWIG board mutations that require a manual KiCad UI reload to become visible
- `saveRequired`: whether the active board/project context has unsaved mutations
- `savedToDisk`: whether the current result reflects a saved-on-disk state
- `sessionProject`: current project/session context snapshot: `projectPath`, `boardPath`, `projectRoot`, `dirty`

The Python bridge also now supports a `sessionId` concept for its custom command transport.
It is exposed today on a small public TypeScript tool subset:

- `create_project`
- `open_project`
- `save_project`
- `get_project_info`
- `set_board_size`
- `get_board_info`
- `get_board_extents`

That is still partial session-scoped state, not a complete sessionized MCP surface.

## Backend Selection Model

The current backend selection is driven by `KICAD_BACKEND`:

- `auto`: prefer IPC, degrade to SWIG when IPC is not truly usable
- `ipc`: require IPC and fail fast if unavailable
- `swig`: use SWIG directly

IPC is only treated as active when:

- `kicad-python` imports successfully
- KiCad is running with IPC enabled
- the board API handle is available

The canonical runtime inspection tool is `get_backend_info`.

## Code Organization

### TypeScript side

- `src/index.ts`: process entrypoint
- `src/server.ts`: MCP server lifecycle and Python bridge management
- `src/tools/*.ts`: tool registration and parameter schemas
- `src/resources/*.ts`: MCP resource registration
- `src/prompts/*.ts`: MCP prompt registration
- `src/tools/registry.ts`: router metadata lookup
- `src/tools/router.ts`: routed discovery/execute tools

### Python side

- `python/kicad_interface.py`: bridge entrypoint and command router
- `python/commands/*.py`: implementation of project, board, routing, export, schematic, and related operations
- `python/kicad_api/*.py`: backend abstraction layer
- `python/resources/*`: Python-side resource support
- `python/schemas/*`: Python-side tool schema support

## Current Architectural Constraints

### 1. One process-global project context

A large portion of the Python command layer still assumes one active board/project context per process.

Implication:

- session-scoped concurrency is limited
- process restart can reset active in-memory state
- several TODO items still point at reducing this coupling

### 2. Mixed execution model

The server does not yet have one pure backend path.

Implication:

- board-side commands may run via IPC while schematic-side commands remain file-based
- "preferred backend" and actual command backend are not always the same thing

### 3. SWIG UI visibility gap

SWIG board edits succeed on disk but do not update the KiCad UI live.

Current mitigation:

- successful SWIG board mutations include `uiReloadRequired=true`
- risky SWIG `refill_zones` is blocked by default unless `KICAD_ALLOW_UNSAFE_SWIG_ZONE_FILL=true`

## Testing Surface

The current automated validation stack includes:

- `scripts/mcp_stdio_smoke_test.py`
- `scripts/mcp_workflow_smoke_test.py`
- `scripts/mcp_board_workflow_smoke_test.py`
- `scripts/mcp_routing_workflow_smoke_test.py`
- `scripts/mcp_component_workflow_smoke_test.py`
- `scripts/mcp_cross_domain_workflow_test.py`
- `scripts/mcp_ipc_workflow_test.py`
- `scripts/mcp_e2e_suite.py`

The suite validates:

- server startup and MCP handshake
- workflow execution across project, schematic, board, routing, and DRC paths
- backend reporting
- fail-fast prerequisites
- quiet mode, artifact capture, and JSON reporting

## Current Source-of-Truth Docs

Use these together:

- [BACKEND_BEHAVIOR.md](BACKEND_BEHAVIOR.md)
- [CLIENT_CONFIGURATION.md](CLIENT_CONFIGURATION.md)
- [TODO_OPTIMIZATION.md](TODO_OPTIMIZATION.md)
- this file
