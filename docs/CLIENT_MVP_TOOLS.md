# Client MVP Tools

Generated from `config/client-mvp-tools.json`.

Total tools: 27

## Project

| Tool | Backend Command | Direct | Summary |
| --- | --- | --- | --- |
| `create_project` | `create_project` | yes | Create a KiCad project with board and schematic files. |
| `open_project` | `open_project` | yes | Open an existing KiCad project or board file. |
| `save_project` | `save_project` | yes | Save the active project, optionally to a new path. |
| `get_project_info` | `get_project_info` | yes | Read metadata about the current project. |

## Schematic

| Tool | Backend Command | Direct | Summary |
| --- | --- | --- | --- |
| `create_schematic` | `create_schematic` | yes | Create a schematic file for circuit capture. |
| `add_schematic_component` | `add_schematic_component` | yes | Place a symbol onto the schematic. |
| `add_wire` | `add_schematic_wire` | yes | Draw a wire segment between two schematic points. |
| `add_schematic_connection` | `add_schematic_connection` | yes | Connect two component pins with automatic routing. |
| `add_schematic_net_label` | `add_schematic_net_label` | yes | Apply a named net label in the schematic. |
| `get_net_connections` | `get_net_connections` | yes | Inspect all pins attached to a schematic net. |
| `generate_netlist` | `generate_netlist` | yes | Generate a netlist from the schematic. |

Preferred external name note:

- Use `add_wire` in client prompts and integrations.
- `add_schematic_wire` remains as the backend/internal command name for compatibility.

## PCB

| Tool | Backend Command | Direct | Summary |
| --- | --- | --- | --- |
| `get_board_info` | `get_board_info` | yes | Read board dimensions, layers, and general state. |
| `set_board_size` | `set_board_size` | yes | Set the target board size. |
| `add_board_outline` | `add_board_outline` | yes | Create the board outline on Edge.Cuts. |
| `place_component` | `place_component` | yes | Place a footprint on the PCB. |
| `move_component` | `move_component` | yes | Move an existing PCB component. |
| `rotate_component` | `rotate_component` | yes | Rotate an existing PCB component. |
| `get_component_list` | `get_component_list` | yes | List components placed on the PCB. |
| `add_net` | `add_net` | yes | Create a PCB net. |
| `route_trace` | `route_trace` | yes | Route a copper trace. |
| `add_via` | `add_via` | yes | Insert a via for layer changes. |
| `get_nets_list` | `get_nets_list` | yes | List nets currently present on the PCB. |

## Verification

| Tool | Backend Command | Direct | Summary |
| --- | --- | --- | --- |
| `run_drc` | `run_drc` | yes | Run design-rule checks on the PCB. |
| `export_gerber` | `export_gerber` | yes | Export fabrication Gerber output. |

## System

| Tool | Backend Command | Direct | Summary |
| --- | --- | --- | --- |
| `check_kicad_ui` | `check_kicad_ui` | yes | Check whether KiCad UI is running. |
| `launch_kicad_ui` | `launch_kicad_ui` | yes | Launch KiCad UI and optionally open a project. |
| `get_backend_info` | `get_backend_info` | yes | Report whether IPC or SWIG backend is active. |

