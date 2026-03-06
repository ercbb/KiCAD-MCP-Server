# IPC vs SWIG Backend Behavior

This server has two KiCad execution paths:

- `IPC`: real-time operations against a running KiCad UI through `kicad-python` / `kipy`
- `SWIG`: file-oriented operations through `pcbnew` and the existing command modules

The implementation is intentionally hybrid. "IPC available" does not mean every tool runs through IPC.

## Selection Rules

Backend selection starts from `KICAD_BACKEND`:

- `auto`: try IPC first, then fall back to SWIG
- `ipc`: require IPC; startup fails if IPC is unavailable
- `swig`: use SWIG directly

Current decision rules:

- IPC is only considered active when all of these are true:
  - `kicad-python` is importable
  - KiCad is running with IPC enabled
  - a board API handle is available
- If `KICAD_BACKEND=auto` and IPC cannot satisfy those conditions, the server degrades to SWIG.
- If `KICAD_BACKEND=ipc` and IPC cannot satisfy those conditions, the Python bridge exits with an error instead of silently degrading.

Use `get_backend_info` to inspect the actual runtime state. It reports:

- `backend`
- `preferred_backend`
- `realtime_sync`
- `ipc_connected`
- `ipc_import_available`
- `ipc_board_api_ready`
- `reason`
- `suggestion`

## Operational Differences

| Area | IPC | SWIG |
|---|---|---|
| Requires running KiCad UI | Yes | No |
| Requires IPC API enabled in KiCad | Yes | No |
| Requires `kicad-python` | Yes | No |
| Requires `pcbnew` module | Not for the IPC path itself | Yes |
| UI updates appear immediately | Yes | No |
| Manual reload in KiCad UI | Not required | Usually required |
| Default behavior in `auto` mode | Preferred | Fallback |
| If explicitly requested and unavailable | Fail fast | N/A |

## Commands That Currently Use IPC

These commands have dedicated IPC handlers and can return `_backend=ipc` with `_realtime=true` when IPC is healthy:

- Routing:
  - `route_trace`
  - `add_via`
  - `add_net`
  - `delete_trace`
  - `get_nets_list`
- Zones:
  - `add_copper_pour`
  - `refill_zones`
- Board:
  - `add_text`
  - `add_board_text`
  - `set_board_size`
  - `get_board_info`
  - `add_board_outline`
  - `add_mounting_hole`
  - `get_layer_list`
- Components:
  - `place_component`
  - `move_component`
  - `rotate_component`
  - `delete_component`
  - `get_component_list`
  - `get_component_properties`
- Save:
  - `save_project`

If IPC is selected at startup but one of those commands loses IPC connectivity later, the bridge attempts a light recovery:

- reconnect IPC
- reacquire board API
- if recovery still fails, fall back to SWIG for that command path

That fallback is reflected in the returned `_backend` field and in `get_backend_info`.

## Commands That Still Depend on SWIG / File-Based Paths

The following workflows are still fundamentally file-based today:

- project creation
- most schematic editing
- netlist generation
- many export flows
- any command without an explicit IPC handler in `kicad_interface.py`

Important examples:

- `create_project` is not a true IPC operation today
- `open_project` via IPC only reports whether the project is already open in KiCad; it does not force the UI to open it
- schematic tools are still driven by the existing Python command layer and file manipulation libraries

This makes mixed workflows normal:

- schematic step runs through SWIG / file manipulation
- board placement or routing step runs through IPC if available
- the final workflow result reports the backend that was actually used

## Known Practical Limits

IPC-specific:

- requires KiCad UI availability and IPC enablement
- requires a board to be open before board-side IPC actions can succeed

SWIG-specific:

- board edits do not appear live in the KiCad UI
- successful SWIG board-mutation results now include `uiReloadRequired=true` so clients can surface the reload requirement explicitly
- successful board-mutation results now also include `saveRequired`, `savedToDisk`, and `sessionProject` so clients can distinguish "edited in memory" from "persisted on disk"
- some operations remain less robust or less ergonomic than the IPC equivalents
- `refill_zones` on the SWIG path is blocked by default because the legacy `ZONE_FILLER` path can crash the process; use IPC or the KiCad UI unless you explicitly set `KICAD_ALLOW_UNSAFE_SWIG_ZONE_FILL=true`

## Recommended Usage

- Use `KICAD_BACKEND=auto` for most local and CI workflows.
- Use `KICAD_BACKEND=ipc` only when you explicitly want real-time KiCad UI sync and are prepared for fail-fast behavior.
- Check `get_backend_info` before assuming a workflow is actually running on IPC.
- Treat `backend=swig` in workflow output as an observed execution fact, not just a preference mismatch.
