# KiCAD MCP Server - Client Configuration Guide

This guide shows how to configure the KiCAD MCP Server with various MCP-compatible clients.

---

## Quick Reference

| Client | Config File Location |
|--------|---------------------|
| **Claude Desktop** | Linux: `~/.config/Claude/claude_desktop_config.json`<br>macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`<br>Windows: `%APPDATA%\Claude\claude_desktop_config.json` |
| **Cline (VSCode)** | VSCode Settings → Extensions → Cline → MCP Settings |
| **Claude Code** | `~/.config/claude-code/mcp_config.json` |
| **Codex** | Use the generic STDIO client launch spec below in your local MCP/client config |
| **OpenCode** | Use the generic STDIO client launch spec below in your local MCP/client config |

---

## 1. Claude Desktop

### Linux Configuration

**File:** `~/.config/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "kicad": {
      "command": "node",
      "args": ["/home/YOUR_USERNAME/MCP/KiCAD-MCP-Server/dist/index.js"],
      "env": {
        "PYTHONPATH": "/usr/lib/kicad/lib/python3/dist-packages",
        "NODE_ENV": "production"
      }
    }
  }
}
```

**Important:** Replace `/home/YOUR_USERNAME` with your actual home directory path.

### macOS Configuration

**File:** `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "kicad": {
      "command": "node",
      "args": ["/Users/YOUR_USERNAME/MCP/KiCAD-MCP-Server/dist/index.js"]
    }
  }
}
```

**Note:** For standard KiCad installations in `/Applications/KiCad/`, the server auto-detects KiCad's bundled Python (versions 3.9-3.12). No `PYTHONPATH` configuration is required.

If KiCad is installed in a non-standard location, you can override the Python path:

```json
{
  "mcpServers": {
    "kicad": {
      "command": "node",
      "args": ["/Users/YOUR_USERNAME/MCP/KiCAD-MCP-Server/dist/index.js"],
      "env": {
        "KICAD_PYTHON": "/custom/path/to/python3"
      }
    }
  }
}
```

### Windows Configuration

**File:** `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "kicad": {
      "command": "node",
      "args": ["C:\\Users\\YOUR_USERNAME\\MCP\\KiCAD-MCP-Server\\dist\\index.js"],
      "env": {
        "PYTHONPATH": "C:\\Program Files\\KiCad\\9.0\\bin\\Lib\\site-packages",
        "NODE_ENV": "production"
      }
    }
  }
}
```

**Note:** Use double backslashes (`\\`) in Windows paths.

---

## 2. Cline (VSCode Extension)

### Configuration Steps

1. Open VSCode
2. Install Cline extension from marketplace
3. Open Settings (Ctrl+,)
4. Search for "Cline MCP"
5. Click "Edit in settings.json"

### settings.json Configuration

```json
{
  "cline.mcpServers": {
    "kicad": {
      "command": "node",
      "args": ["/home/YOUR_USERNAME/MCP/KiCAD-MCP-Server/dist/index.js"],
      "env": {
        "PYTHONPATH": "/usr/lib/kicad/lib/python3/dist-packages"
      }
    }
  }
}
```

### Alternative: Workspace Configuration

Create `.vscode/settings.json` in your project:

```json
{
  "cline.mcpServers": {
    "kicad": {
      "command": "node",
      "args": ["${workspaceFolder}/../KiCAD-MCP-Server/dist/index.js"],
      "env": {
        "PYTHONPATH": "/usr/lib/kicad/lib/python3/dist-packages"
      }
    }
  }
}
```

---

## 3. Claude Code CLI

### Configuration File

**File:** `~/.config/claude-code/mcp_config.json`

```json
{
  "mcpServers": {
    "kicad": {
      "command": "node",
      "args": ["/home/YOUR_USERNAME/MCP/KiCAD-MCP-Server/dist/index.js"],
      "env": {
        "PYTHONPATH": "/usr/lib/kicad/lib/python3/dist-packages",
        "LOG_LEVEL": "info"
      }
    }
  }
}
```

### Verify Configuration

```bash
# List available MCP servers
claude-code mcp list

# Test KiCAD server connection
claude-code mcp test kicad
```

---

## 4. Codex / OpenCode / Generic STDIO Client

For Codex, OpenCode, or any other MCP-compatible client that supports STDIO transport, use the same external MCP boundary: `node dist/index.js`.

### Codex Example

If your Codex setup accepts a plain MCP server launch object, this is the minimal Linux example:

```json
{
  "command": "node",
  "args": ["/home/YOUR_USERNAME/MCP/KiCAD-MCP-Server/dist/index.js"],
  "transport": "stdio",
  "env": {
    "PYTHONPATH": "/usr/lib/kicad/lib/python3/dist-packages",
    "LOG_LEVEL": "info"
  }
}
```

### OpenCode Example

If your OpenCode setup accepts the same MCP launch object shape, this example is directly usable:

```json
{
  "command": "node",
  "args": ["/home/YOUR_USERNAME/MCP/KiCAD-MCP-Server/dist/index.js"],
  "transport": "stdio",
  "env": {
    "PYTHONPATH": "/usr/lib/kicad/lib/python3/dist-packages",
    "NODE_ENV": "production"
  }
}
```

### Generic Launch Shape

For Codex, OpenCode, or any other MCP-compatible client that supports STDIO transport, use this canonical launch shape:

### Basic Configuration

```json
{
  "command": "node",
  "args": ["/path/to/KiCAD-MCP-Server/dist/index.js"],
  "transport": "stdio",
  "env": {
    "PYTHONPATH": "/path/to/kicad/python/packages"
  }
}
```

Canonical launch contract:
- `command`: `node`
- `args`: point to `dist/index.js`
- `transport`: `stdio`
- `env`: add `PYTHONPATH` only when KiCad Python modules are not auto-detected

This is the same external MCP boundary used by Claude Desktop, Claude Code, and Cline. Do not point clients directly at `python/kicad_interface.py`.

### With Custom Config File

```json
{
  "command": "node",
  "args": [
    "/path/to/KiCAD-MCP-Server/dist/index.js",
    "--config",
    "/path/to/custom-config.json"
  ],
  "transport": "stdio"
}
```

---

## Environment Variables

### Required

| Variable | Description | Example |
|----------|-------------|---------|
| `PYTHONPATH` | Path to KiCAD Python modules | `/usr/lib/kicad/lib/python3/dist-packages` |

### Optional

| Variable | Description | Default |
|----------|-------------|---------|
| `LOG_LEVEL` | Logging verbosity | `info` |
| `KICAD_MCP_PY_LOG_LEVEL` | Python bridge logging verbosity | `info` |
| `NODE_ENV` | Node environment | `development` |
| `KICAD_BACKEND` | Force backend (`swig` or `ipc`) | Auto-detect |

---

## Finding KiCAD Python Path

### Linux (Ubuntu/Debian)

```bash
# Method 1: dpkg query
dpkg -L kicad | grep "site-packages" | head -1

# Method 2: Python auto-detect
python3 -c "from pathlib import Path; import sys; print([p for p in Path('/usr').rglob('pcbnew.py')])"

# Method 3: Use platform helper
cd /path/to/KiCAD-MCP-Server
PYTHONPATH=python python3 -c "from utils.platform_helper import PlatformHelper; print(PlatformHelper.get_kicad_python_paths())"
```

### macOS

```bash
# Typical location
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/lib/python3.11/site-packages

# Find dynamically
find /Applications/KiCad -name "pcbnew.py" -type f
```

### Windows

```cmd
REM Typical location (KiCAD 9.0)
C:\Program Files\KiCad\9.0\bin\Lib\site-packages

REM Search for pcbnew.py
where /r "C:\Program Files\KiCad" pcbnew.py
```

---

## Testing Your Configuration

### 1. Verify Server Starts

```bash
# Start server manually
node dist/index.js

# Should see output like:
# [INFO] Using STDIO transport for local communication
# [INFO] Registering KiCAD tools, resources, and prompts...
# [INFO] Successfully connected to STDIO transport
```

Press Ctrl+C to stop.

If you want a protocol-level smoke test after building:

```bash
npm run test:smoke
```

That script checks the built `dist/index.js` entrypoint over STDIO and verifies:
- `initialize`
- `tools/list`
- `resources/list`
- `prompts/list`

For a minimal design workflow regression test after building:

```bash
npm run test:workflow
```

That script exercises a real MCP tool path:
- `create_project`
- `get_project_info`
- `add_schematic_component`
- `generate_netlist`
- `get_board_info`
- `save_project`

For a board-focused workflow regression test:

```bash
npm run test:workflow-board
```

That script exercises a real PCB path:
- `create_project`
- `set_board_size`
- `add_board_outline`
- `get_board_info`
- `run_drc`
- `save_project`

For a routing-focused workflow regression test:

```bash
npm run test:workflow-routing
```

That script exercises a real copper-routing path:
- `create_project`
- `set_board_size`
- `add_net`
- `route_trace`
- `add_via`
- `get_nets_list`
- `run_drc`
- `save_project`

For a component-placement workflow regression test:

```bash
npm run test:workflow-component
```

That script exercises a real placement path:
- `create_project`
- `set_board_size`
- `place_component`
- `move_component`
- `rotate_component`
- `get_component_list`
- `save_project`

To run the full end-to-end regression suite in one command:

```bash
npm run test:e2e
```

To retain failure artifacts for CI collection or local debugging:

```bash
python3 scripts/mcp_e2e_suite.py --artifacts-dir /tmp/kicad-mcp-artifacts --keep-temp on-failure
```

That writes failing workflow stderr logs and preserved temporary projects into the selected artifact directory.

To reduce local or CI noise when you only want the suite summary:

```bash
python3 scripts/mcp_e2e_suite.py --quiet
```

That suppresses per-test success output and leaves the final report visible.

If you emit a JSON report, each test result now includes `backend`, `warningLines`, and `actionableLines`, plus a suite-level `backendSummary`.
With the default `warn` log level, benign startup warnings stay collapsed in console output; use `LOG_LEVEL=info` or `LOG_LEVEL=debug` when you need those lines expanded during local debugging.
Each server start now emits a single `Startup summary: ...` capability line instead of repeating the same backend and credential warnings individually during startup.

For ad-hoc diagnosis, `get_backend_info` now includes IPC readiness, fallback reason, and a recovery suggestion when IPC is unavailable.
For the exact runtime differences between IPC and SWIG, see [BACKEND_BEHAVIOR.md](BACKEND_BEHAVIOR.md).
Successful SWIG board-mutation results now include `uiReloadRequired=true`, which is useful if your client wants to surface a manual reload hint.
Board-mutation results now also include `saveRequired`, `savedToDisk`, and `sessionProject`, which is useful if your client wants to distinguish unsaved in-memory edits from persisted board state.
Selected project/board tools also accept an optional `sessionId` if your client needs to keep multiple project contexts alive against one server process.
The SWIG `refill_zones` path is now blocked by default to avoid known KiCad crashes; only enable it intentionally with `KICAD_ALLOW_UNSAFE_SWIG_ZONE_FILL=true`.

To recreate the bundled reference project example:

```bash
npm run example:reference-project
```

That generates a small voltage-divider project under `examples/reference_voltage_divider/`.

To run the explicit IPC workflow test when KiCad is open with IPC enabled:

```bash
npm run test:workflow-ipc
```

To include the IPC check in the aggregated suite while allowing a clean skip on machines without IPC:

```bash
python3 scripts/mcp_e2e_suite.py --with-ipc
```

## First Successful Board

If you want the shortest path from "client can start the server" to "board workflow actually works", use this sequence.

### 1. Build the server

```bash
npm install
npm run build
```

### 2. Run the board smoke workflow

```bash
npm run test:workflow-board
```

This exercises a real PCB path end to end:

- `create_project`
- `set_board_size`
- `add_board_outline`
- `get_board_info`
- `run_drc`
- `save_project`

Expected outcome:

- the command exits successfully
- stdout ends with `Board workflow smoke test passed: ...`
- the result tells you which backend was actually used

### 3. Recreate a small reference project

```bash
npm run example:reference-project
```

That generates a concrete project under `examples/reference_voltage_divider/`:

- `reference_voltage_divider.kicad_pro`
- `reference_voltage_divider.kicad_sch`
- `reference_voltage_divider.kicad_pcb`

This is the simplest "known good" project you can inspect locally after the smoke workflow passes.

### 4. Optional: open the generated board in KiCad

If you are on SWIG:

- board edits succeeded on disk
- KiCad UI may need a manual reload
- successful board-mutation results now include `uiReloadRequired=true` when that applies

If you are on IPC:

- matching board-side commands can appear immediately in the KiCad UI

### 5. Optional: run the full suite

```bash
npm run test:e2e
```

That confirms the broader MCP workflow is healthy before you start relying on the server from a client session.

### 2. Test with Claude Desktop

1. Restart Claude Desktop
2. Start a new conversation
3. Look for a "hammer" icon or "Tools" indicator
4. The KiCAD tools should be listed

### 3. Test with Cline

1. Open Cline panel in VSCode
2. Start a new chat
3. Type: "List available KiCAD tools"
4. Cline should show KiCAD MCP tools are available

### 4. Test with Claude Code

```bash
# Start Claude Code with MCP
claude-code

# In the conversation, ask:
# "What KiCAD tools are available?"
```

### 5. Test with Codex / OpenCode / Other STDIO Clients

After adding the generic STDIO launch configuration:

1. Restart the client or reload its MCP configuration
2. Confirm the client sees the `kicad-mcp-server` toolset
3. Ask the client to list available KiCAD tools
4. Run one non-destructive call such as `get_backend_info` or `get_project_info`

---

## Troubleshooting

### Server Not Starting

**Error:** `Cannot find module 'pcbnew'`

**Solution:** Verify `PYTHONPATH` is correct:
```bash
python3 -c "import sys; sys.path.append('/usr/lib/kicad/lib/python3/dist-packages'); import pcbnew; print(pcbnew.GetBuildVersion())"
```

**Error:** `ENOENT: no such file or directory`

**Solution:** Check that `dist/index.js` exists:
```bash
cd /path/to/KiCAD-MCP-Server
npm run build
ls -lh dist/index.js
```

### Client Can't Connect

**Issue:** Claude Desktop doesn't show KiCAD tools

**Solutions:**
1. Restart Claude Desktop completely (quit, not just close window)
2. Check config file syntax with `jq`:
   ```bash
   jq . ~/.config/Claude/claude_desktop_config.json
   ```
3. Check Claude Desktop logs:
   - Linux: `~/.config/Claude/logs/`
   - macOS: `~/Library/Logs/Claude/`
   - Windows: `%APPDATA%\Claude\logs\`

### Python Module Errors

**Error:** `ModuleNotFoundError: No module named 'kicad_api'`

**Solution:** Server is looking for the wrong Python modules. This is an internal error. Check:
```bash
# Verify PYTHONPATH in server config includes both KiCAD and our modules
"PYTHONPATH": "/usr/lib/kicad/lib/python3/dist-packages:/path/to/KiCAD-MCP-Server/python"
```

### Common Client-Side Failures

#### 1. Wrong Entrypoint

**Symptom:**

- the client starts a process but no KiCad MCP tools appear
- the client is pointed at `python/kicad_interface.py`
- the client is pointed at the repository root instead of `dist/index.js`

**Correct launch target:**

- `command`: `node`
- `args`: `["/path/to/KiCAD-MCP-Server/dist/index.js"]`

**Fix:**

- point the client at `dist/index.js`
- do not point the client directly at `python/kicad_interface.py`
- if you changed the config, fully reload the client so it re-reads the MCP definition

#### 2. Missing `dist/index.js`

**Symptom:**

- the client reports `ENOENT`
- Node starts but cannot find the server entrypoint

**Checks:**

```bash
cd /path/to/KiCAD-MCP-Server
ls -lh dist/index.js
```

**Fix:**

```bash
npm install
npm run build
```

#### 3. Bad `PYTHONPATH`

**Symptom:**

- startup fails around `pcbnew`
- the server starts but Python-side KiCad imports fail

**Checks:**

```bash
python3 -c "import pcbnew; print(pcbnew.GetBuildVersion())"
```

If that fails, your Python environment cannot see KiCad's Python packages yet.

**Fix:**

- Linux typical value: `/usr/lib/kicad/lib/python3/dist-packages`
- Windows typical value: `C:\\Program Files\\KiCad\\9.0\\bin\\Lib\\site-packages`
- macOS often does not need `PYTHONPATH` for standard app installs; use `KICAD_PYTHON` only when auto-detection fails

#### 4. Wrong Python Executable

**Symptom:**

- Node starts, but the Python bridge fails prerequisite checks
- the machine has multiple Python installs and the wrong one is being selected

**Checks:**

```bash
which python3
python3 -c "import pcbnew; print(pcbnew.GetBuildVersion())"
```

**Fix:**

- set `KICAD_PYTHON` to the exact Python binary that can import `pcbnew`
- on standard Linux installs, `/usr/bin/python3` is often sufficient
- on macOS, prefer KiCad's bundled Python when auto-detection is not enough

#### 5. Client Config Changed but Nothing Happens

**Symptom:**

- you updated the config file but the client still behaves like the old config

**Fix:**

- completely restart the client, not just the current chat/session
- verify the config file the client actually reads
- run `node dist/index.js` manually once to confirm the server itself starts outside the client

---

## Advanced Configuration

### Multiple KiCAD Versions

If you have multiple KiCAD versions installed:

```json
{
  "mcpServers": {
    "kicad-9": {
      "command": "node",
      "args": ["/path/to/KiCAD-MCP-Server/dist/index.js"],
      "env": {
        "PYTHONPATH": "/usr/lib/kicad-9/lib/python3/dist-packages"
      }
    },
    "kicad-8": {
      "command": "node",
      "args": ["/path/to/KiCAD-MCP-Server/dist/index.js"],
      "env": {
        "PYTHONPATH": "/usr/lib/kicad-8/lib/python3/dist-packages"
      }
    }
  }
}
```

### Custom Logging

Create a custom config file `config/production.json`:

```json
{
  "logLevel": "debug",
  "python": {
    "executable": "python3",
    "timeout": 30000
  }
}
```

Then use it:

```json
{
  "command": "node",
  "args": [
    "/path/to/dist/index.js",
    "--config",
    "/path/to/config/production.json"
  ]
}
```

### Development vs Production

Development (verbose logging):
```json
{
  "env": {
    "NODE_ENV": "development",
    "LOG_LEVEL": "debug"
  }
}
```

Production (minimal logging):
```json
{
  "env": {
    "NODE_ENV": "production",
    "LOG_LEVEL": "info"
  }
}
```

---

## Platform-Specific Examples

### Ubuntu 24.04 LTS

```json
{
  "mcpServers": {
    "kicad": {
      "command": "node",
      "args": ["/home/chris/MCP/KiCAD-MCP-Server/dist/index.js"],
      "env": {
        "PYTHONPATH": "/usr/share/kicad/scripting/plugins:/usr/lib/kicad/lib/python3/dist-packages"
      }
    }
  }
}
```

### Arch Linux

```json
{
  "mcpServers": {
    "kicad": {
      "command": "node",
      "args": ["/home/user/KiCAD-MCP-Server/dist/index.js"],
      "env": {
        "PYTHONPATH": "/usr/lib/python3.12/site-packages"
      }
    }
  }
}
```

### Windows 11 with WSL2

Running server in WSL2, client on Windows:

```json
{
  "mcpServers": {
    "kicad": {
      "command": "wsl",
      "args": [
        "node",
        "/home/user/KiCAD-MCP-Server/dist/index.js"
      ],
      "env": {
        "PYTHONPATH": "/usr/lib/kicad/lib/python3/dist-packages"
      }
    }
  }
}
```

---

## Security Considerations

### File Permissions

Ensure config files are only readable by your user:

```bash
chmod 600 ~/.config/Claude/claude_desktop_config.json
```

### Network Isolation

The KiCAD MCP Server uses STDIO transport (no network ports), providing isolation by default.

### Code Execution

The server executes Python scripts from the `python/` directory. Only run servers from trusted sources.

---

## Next Steps

After configuration:

1. **Test Basic Functionality**
   - Ask: "Create a new KiCAD project called 'test'"
   - Ask: "What tools are available for PCB design?"

2. **Explore Resources**
   - Ask: "Show me board information"
   - Ask: "What layers are in my PCB?"

3. **Try Advanced Features**
   - Ask: "Add a resistor to my schematic"
   - Ask: "Route a trace between two points"

---

## Support

If you encounter issues:

1. Check logs in `~/.kicad-mcp/logs/` (if logging is enabled)
2. Verify KiCAD installation: `kicad-cli version`
3. Test Python modules: `python3 -c "import pcbnew; print(pcbnew.GetBuildVersion())"`
4. Review server startup logs (manual start with `node dist/index.js`)
5. Check client-specific logs (see Troubleshooting section)

For bugs or feature requests, open an issue on GitHub.

---

**Last Updated:** October 25, 2025
**Version:** 2.0.0-alpha.1
