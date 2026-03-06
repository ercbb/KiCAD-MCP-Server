/**
 * Project management tools for KiCAD MCP server
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { z } from 'zod';
import { registerManifestBackedTool, withOptionalSessionId } from "./manifest.js";

export function registerProjectTools(server: McpServer, callKicadScript: Function) {
  // Create project tool
  registerManifestBackedTool(
    server,
    "create_project",
    withOptionalSessionId({
      path: z.string().optional().describe("Project directory path"),
      name: z.string().describe("Project name"),
      template: z.string().optional().describe("Optional template board path"),
    }),
    async (args: { path?: string; name: string; template?: string; sessionId?: string }) => {
      const result = await callKicadScript("create_project", args);
      return {
        content: [{
          type: "text",
          text: JSON.stringify(result, null, 2)
        }]
      };
    }
  );

  // Open project tool
  registerManifestBackedTool(
    server,
    "open_project",
    withOptionalSessionId({
      filename: z.string().describe("Path to .kicad_pro or .kicad_pcb file"),
    }),
    async (args: { filename: string; sessionId?: string }) => {
      const result = await callKicadScript("open_project", args);
      return {
        content: [{
          type: "text",
          text: JSON.stringify(result, null, 2)
        }]
      };
    }
  );

  // Save project tool
  registerManifestBackedTool(
    server,
    "save_project",
    withOptionalSessionId({
      path: z.string().optional().describe("Optional new path to save to"),
    }),
    async (args: { path?: string; sessionId?: string }) => {
      const result = await callKicadScript("save_project", {
        path: args.path,
        sessionId: args.sessionId,
      });
      return {
        content: [{
          type: "text",
          text: JSON.stringify(result, null, 2)
        }]
      };
    }
  );

  // Get project info tool
  registerManifestBackedTool(
    server,
    "get_project_info",
    withOptionalSessionId({}),
    async (args: { sessionId?: string }) => {
      const result = await callKicadScript("get_project_info", args);
      return {
        content: [{
          type: "text",
          text: JSON.stringify(result, null, 2)
        }]
      };
    }
  );
}
