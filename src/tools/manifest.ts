import { readFileSync } from "fs";
import { dirname, join } from "path";
import { fileURLToPath } from "url";

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";

interface ManifestToolEntry {
  tool_name: string;
  direct: boolean;
  summary?: string;
}

interface ManifestConfig {
  version: number;
  tools: ManifestToolEntry[];
}

type ToolInputSchema = Record<string, z.ZodTypeAny> | z.ZodTypeAny;
type ToolHandler = (...args: any[]) => Promise<any>;

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const PROJECT_ROOT = dirname(dirname(__dirname));
const MVP_MANIFEST_PATH = join(PROJECT_ROOT, "config", "client-mvp-tools.json");

function loadDirectToolDescriptions(): Map<string, string> {
  const raw = readFileSync(MVP_MANIFEST_PATH, "utf-8");
  const manifest = JSON.parse(raw) as ManifestConfig;

  return new Map(
    manifest.tools
      .filter((tool) => tool.direct)
      .map((tool) => [tool.tool_name, tool.summary?.trim() || ""]),
  );
}

const directToolDescriptions = loadDirectToolDescriptions();

export function getDirectToolDescription(toolName: string): string {
  const description = directToolDescriptions.get(toolName);
  if (!description) {
    throw new Error(
      `Missing direct tool description in client-mvp-tools.json for ${toolName}`,
    );
  }
  return description;
}

export function registerManifestBackedTool(
  server: McpServer,
  toolName: string,
  inputSchema: ToolInputSchema,
  handler: ToolHandler,
): void {
  server.tool(
    toolName,
    getDirectToolDescription(toolName),
    inputSchema as any,
    handler as any,
  );
}

export function withOptionalSessionId(
  inputSchema: Record<string, z.ZodTypeAny>,
): Record<string, z.ZodTypeAny> {
  return {
    ...inputSchema,
    sessionId: z
      .string()
      .optional()
      .describe("Optional client-controlled session identifier"),
  };
}
