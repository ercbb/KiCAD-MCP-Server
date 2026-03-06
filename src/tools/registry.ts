/**
 * Tool Registry for KiCAD MCP Server
 *
 * Centralizes all tool definitions and provides lookup/search functionality
 */

import { readFileSync } from 'fs';
import { join, dirname } from 'path';
import { fileURLToPath } from 'url';
import { z } from 'zod';

export interface ToolDefinition {
  name: string;
  description: string;
  inputSchema: z.ZodObject<any> | z.ZodType<any>;
  // Handler will be registered separately in the existing tool files
}

export interface ToolCategory {
  name: string;
  description: string;
  tools: string[]; // Tool names in this category
}

interface MvpManifestEntry {
  tool_name: string;
  backend_command: string;
  direct: boolean;
}

interface MvpManifest {
  version: number;
  tools: MvpManifestEntry[];
}

interface ToolCategoryConfig {
  version: number;
  categories: ToolCategory[];
}

interface ToolMetadata {
  title: string;
  description: string;
}

interface ToolMetadataConfig {
  version: number;
  tools: Record<string, ToolMetadata>;
}

/**
 * Direct tools that are always visible (not routed)
 * These are the most frequently used tools
 */
const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const PROJECT_ROOT = dirname(dirname(__dirname));
const MVP_MANIFEST_PATH = join(PROJECT_ROOT, 'config', 'client-mvp-tools.json');
const TOOL_CATEGORIES_PATH = join(PROJECT_ROOT, 'config', 'tool-categories.json');
const TOOL_METADATA_PATH = join(PROJECT_ROOT, 'config', 'tool-metadata.json');

function loadDirectToolNames(): string[] {
  const raw = readFileSync(MVP_MANIFEST_PATH, 'utf-8');
  const manifest = JSON.parse(raw) as MvpManifest;
  return manifest.tools
    .filter((tool) => tool.direct)
    .map((tool) => tool.tool_name);
}

function loadToolCategories(): ToolCategory[] {
  const raw = readFileSync(TOOL_CATEGORIES_PATH, 'utf-8');
  const config = JSON.parse(raw) as ToolCategoryConfig;
  return config.categories;
}

function loadToolMetadata(): Map<string, ToolMetadata> {
  const raw = readFileSync(TOOL_METADATA_PATH, 'utf-8');
  const config = JSON.parse(raw) as ToolMetadataConfig;
  return new Map(Object.entries(config.tools));
}

export const toolCategories = loadToolCategories();
export const directToolNames = loadDirectToolNames();
const directToolNameSet = new Set(directToolNames);
const toolMetadataMap = loadToolMetadata();

// Build lookup maps at module load time
const categoryMap = new Map<string, ToolCategory>();
const toolCategoryMap = new Map<string, string>();

function toVisibleCategory(category: ToolCategory): ToolCategory {
  return {
    ...category,
    tools: category.tools.filter((toolName) => !directToolNameSet.has(toolName)),
  };
}

export function initializeRegistry() {
  // Build category map
  for (const category of toolCategories) {
    categoryMap.set(category.name, category);

    // Build tool -> category map
    for (const toolName of category.tools) {
      toolCategoryMap.set(toolName, category.name);
    }
  }
}

/**
 * Get a category by name
 */
export function getCategory(name: string): ToolCategory | undefined {
  const category = categoryMap.get(name);
  if (!category) {
    return undefined;
  }
  return toVisibleCategory(category);
}

/**
 * Get the category name for a tool
 */
export function getToolCategory(toolName: string): string | undefined {
  if (directToolNameSet.has(toolName)) {
    return undefined;
  }
  return toolCategoryMap.get(toolName);
}

/**
 * Get all categories
 */
export function getAllCategories(): ToolCategory[] {
  return toolCategories
    .map(toVisibleCategory)
    .filter((category) => category.tools.length > 0);
}

/**
 * Get all routed tool names (excludes direct tools)
 */
export function getRoutedToolNames(): string[] {
  const allRoutedTools: string[] = [];
  for (const category of getAllCategories()) {
    allRoutedTools.push(...category.tools);
  }
  return allRoutedTools;
}

/**
 * Check if a tool is a direct tool
 */
export function isDirectTool(toolName: string): boolean {
  return directToolNameSet.has(toolName);
}

/**
 * Check if a tool is a routed tool
 */
export function isRoutedTool(toolName: string): boolean {
  return toolCategoryMap.has(toolName) && !directToolNameSet.has(toolName);
}

/**
 * Search for tools by keyword
 * Searches tool names, descriptions, and category names
 */
export interface SearchResult {
  category: string;
  tool: string;
  title: string;
  description: string;
}

export function getToolMetadata(toolName: string): ToolMetadata | undefined {
  return toolMetadataMap.get(toolName);
}

export function searchTools(query: string): SearchResult[] {
  const q = query.toLowerCase();
  const matches: SearchResult[] = [];

  for (const category of getAllCategories()) {
    // Check if category name or description matches
    const categoryMatch =
      category.name.toLowerCase().includes(q) ||
      category.description.toLowerCase().includes(q);

    for (const toolName of category.tools) {
      const metadata = getToolMetadata(toolName);
      const title = metadata?.title || toolName;
      const description = metadata?.description || `${toolName} (${category.name})`;
      const metadataMatch =
        title.toLowerCase().includes(q) ||
        description.toLowerCase().includes(q);

      // Check if tool name matches or category matches
      if (toolName.toLowerCase().includes(q) || categoryMatch || metadataMatch) {
        matches.push({
          category: category.name,
          tool: toolName,
          title,
          description,
        });
      }
    }
  }

  return matches.slice(0, 20); // Limit results
}

/**
 * Get statistics about the tool registry
 */
export function getRegistryStats() {
  const routedToolCount = getRoutedToolNames().length;
  const directToolCount = directToolNames.length;

  return {
    total_categories: getAllCategories().length,
    total_routed_tools: routedToolCount,
    total_direct_tools: directToolCount,
    total_tools: routedToolCount + directToolCount,
    categories: getAllCategories().map(c => ({
      name: c.name,
      tool_count: c.tools.length
    }))
  };
}

// Initialize on module load
initializeRegistry();
