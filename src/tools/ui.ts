/**
 * UI/Process management tools for KiCAD MCP server
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { z } from 'zod';
import { logger } from '../logger.js';
import { registerManifestBackedTool } from "./manifest.js";

export function registerUITools(server: McpServer, callKicadScript: Function) {
  registerManifestBackedTool(
    server,
    "get_backend_info",
    {},
    async () => {
      logger.info('Checking KiCad backend info');
      const result = await callKicadScript("get_backend_info", {});
      return {
        content: [{
          type: "text",
          text: JSON.stringify(result, null, 2)
        }]
      };
    }
  );

  // Check if KiCAD UI is running
  registerManifestBackedTool(
    server,
    "check_kicad_ui",
    {},
    async () => {
      logger.info('Checking KiCAD UI status');
      const result = await callKicadScript("check_kicad_ui", {});
      return {
        content: [{
          type: "text",
          text: JSON.stringify(result, null, 2)
        }]
      };
    }
  );

  // Launch KiCAD UI
  registerManifestBackedTool(
    server,
    "launch_kicad_ui",
    {
      projectPath: z.string().optional().describe("Optional path to .kicad_pcb file to open"),
      autoLaunch: z.boolean().optional().describe("Whether to launch KiCAD if not running (default: true)")
    },
    async (args: { projectPath?: string; autoLaunch?: boolean }) => {
      logger.info(`Launching KiCAD UI${args.projectPath ? ' with project: ' + args.projectPath : ''}`);
      const result = await callKicadScript("launch_kicad_ui", args);
      return {
        content: [{
          type: "text",
          text: JSON.stringify(result, null, 2)
        }]
      };
    }
  );

  logger.info('UI management tools registered');
}
