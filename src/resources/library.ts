/**
 * Library resources for KiCAD MCP server
 *
 * Exposes a minimal, verified set of footprint/symbol library resources.
 */

import { McpServer, ResourceTemplate } from '@modelcontextprotocol/sdk/server/mcp.js';
import { logger } from '../logger.js';

type CommandFunction = (command: string, params: Record<string, unknown>) => Promise<any>;

export function registerLibraryResources(server: McpServer, callKicadScript: CommandFunction): void {
  logger.info('Registering library resources');

  server.resource(
    "footprint_library_list",
    "kicad://libraries/footprints",
    async (uri) => {
      logger.debug('Retrieving footprint library list');
      const result = await callKicadScript("list_libraries", {});

      if (!result.success) {
        logger.error(`Failed to retrieve footprint library list: ${result.errorDetails}`);
        return {
          contents: [{
            uri: uri.href,
            text: JSON.stringify({
              error: "Failed to retrieve footprint library list",
              details: result.errorDetails || result.message
            }),
            mimeType: "application/json"
          }]
        };
      }

      return {
        contents: [{
          uri: uri.href,
          text: JSON.stringify(result),
          mimeType: "application/json"
        }]
      };
    }
  );

  server.resource(
    "symbol_library_list",
    "kicad://libraries/symbols",
    async (uri) => {
      logger.debug('Retrieving symbol library list');
      const result = await callKicadScript("list_symbol_libraries", {});

      if (!result.success) {
        logger.error(`Failed to retrieve symbol library list: ${result.errorDetails}`);
        return {
          contents: [{
            uri: uri.href,
            text: JSON.stringify({
              error: "Failed to retrieve symbol library list",
              details: result.errorDetails || result.message
            }),
            mimeType: "application/json"
          }]
        };
      }

      return {
        contents: [{
          uri: uri.href,
          text: JSON.stringify(result),
          mimeType: "application/json"
        }]
      };
    }
  );

  server.resource(
    "footprint_library_contents",
    new ResourceTemplate("kicad://library/footprints/{library_name}", {
      list: undefined
    }),
    async (uri, params) => {
      const libraryName = String(params.library_name || '');
      logger.debug(`Retrieving footprints for library: ${libraryName}`);
      const result = await callKicadScript("list_library_footprints", {
        library_name: libraryName
      });

      if (!result.success) {
        logger.error(`Failed to retrieve footprints for library ${libraryName}: ${result.errorDetails}`);
        return {
          contents: [{
            uri: uri.href,
            text: JSON.stringify({
              error: `Failed to retrieve footprints for library ${libraryName}`,
              details: result.errorDetails || result.message
            }),
            mimeType: "application/json"
          }]
        };
      }

      return {
        contents: [{
          uri: uri.href,
          text: JSON.stringify(result),
          mimeType: "application/json"
        }]
      };
    }
  );

  server.resource(
    "footprint_details",
    new ResourceTemplate("kicad://footprint/{library_name}/{footprint_name}", {
      list: undefined
    }),
    async (uri, params) => {
      const libraryName = String(params.library_name || '');
      const footprintName = String(params.footprint_name || '');
      logger.debug(`Retrieving footprint info for ${libraryName}:${footprintName}`);
      const result = await callKicadScript("get_footprint_info", {
        library_name: libraryName,
        footprint_name: footprintName
      });

      if (!result.success) {
        logger.error(`Failed to retrieve footprint info for ${libraryName}:${footprintName}: ${result.errorDetails}`);
        return {
          contents: [{
            uri: uri.href,
            text: JSON.stringify({
              error: `Failed to retrieve footprint info for ${libraryName}:${footprintName}`,
              details: result.errorDetails || result.message
            }),
            mimeType: "application/json"
          }]
        };
      }

      return {
        contents: [{
          uri: uri.href,
          text: JSON.stringify(result),
          mimeType: "application/json"
        }]
      };
    }
  );

  logger.info('Library resources registered');
}
