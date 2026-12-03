# Malcolm MCP servers

Two MCP servers ship in this package:

| name          | module                          | default HTTP port | env-var override          |
| ------------- | ------------------------------- | ----------------- | ------------------------- |
| `malcolm`     | `project.ai.mcp.malcolm_server` | 8085              | `AI_MCP_MALCOLM_PORT`     |
| `malcolm-api` | `project.ai.mcp.malcolm_api_server` | 8088          | `AI_MCP_MALCOLM_API_PORT` |

Both expose **two transports**:

- **streamable-HTTP** — the in-compose transport. The same-stack LangGraph
  process (`MultiServerMCPClient`) consumes these as HTTP, avoiding the
  cost of spawning a subprocess per server.
- **stdio** — the canonical entry point for external clients (Claude
  Desktop, Cursor, etc.). Point-to-point: one process per client.

## Running

### HTTP (default — in-compose use)

Starts **both** servers as threaded uvicorn apps:

```bash
python -m project.ai.mcp.run_servers
```

Restrict to a subset by passing positional names:

```bash
python -m project.ai.mcp.run_servers malcolm-api
```

### stdio (external clients)

stdio is point-to-point, so one process runs exactly one server. Pass
the server name with `--server`:

```bash
python -m project.ai.mcp.run_servers --transport stdio --server malcolm
python -m project.ai.mcp.run_servers --transport stdio --server malcolm-api
```

stdin/stdout carry the JSON-RPC MCP protocol; all logging is redirected
to stderr.

### List servers

```bash
python -m project.ai.mcp.run_servers --list
```

## External client configuration (Claude Desktop / Cursor)

`claude_desktop_config.json` example entry for the `malcolm` server:

```json
{
  "mcpServers": {
    "malcolm": {
      "command": "python",
      "args": [
        "-m",
        "project.ai.mcp.run_servers",
        "--transport",
        "stdio",
        "--server",
        "malcolm"
      ],
      "env": {
        "PYTHONPATH": "/path/to/malcolm/api",
        "MALCOLM_API_URL": "https://your-malcolm-host",
        "MALCOLM_API_USER": "...",
        "MALCOLM_API_PASSWORD": "...",
        "MALCOLM_API_VERIFY_SSL": "false",
        "OPENSEARCH_URL": "https://your-malcolm-host:9200",
        "OPENSEARCH_USER": "...",
        "OPENSEARCH_PASSWORD": "..."
      }
    },
    "malcolm-api": {
      "command": "python",
      "args": [
        "-m",
        "project.ai.mcp.run_servers",
        "--transport",
        "stdio",
        "--server",
        "malcolm-api"
      ],
      "env": {
        "PYTHONPATH": "/path/to/malcolm/api",
        "MALCOLM_API_URL": "https://your-malcolm-host",
        "MALCOLM_API_USER": "...",
        "MALCOLM_API_PASSWORD": "..."
      }
    }
  }
}
```

Cursor's `mcp.json` uses the same shape.

The HTTP-transport defaults (`localhost:443`, `localhost:9200`) are
suited for local dev with port-forwarded Malcolm containers; override
via env vars when pointing at a remote Malcolm instance.

## Env vars touched by these servers

| var                                | purpose                                          |
| ---------------------------------- | ------------------------------------------------ |
| `AI_MCP_MALCOLM_PORT`              | Override default HTTP port (8085) for `malcolm`  |
| `AI_MCP_MALCOLM_API_PORT`          | Override default HTTP port (8088) for `malcolm-api` |
| `MALCOLM_API_URL`                  | Malcolm API base URL                             |
| `MALCOLM_API_PREFIX`               | Malcolm API path prefix (default `mapi`)         |
| `MALCOLM_API_USER` / `_PASSWORD`   | Basic auth for Malcolm API                       |
| `MALCOLM_API_VERIFY_SSL`           | TLS verification toggle                          |
| `OPENSEARCH_URL`                   | OpenSearch base URL                              |
| `OPENSEARCH_USER` / `_PASSWORD`    | Basic auth for OpenSearch                        |
| `ARKIME_URL` / `ARKIME_VERIFY_SSL` | Arkime base URL + TLS toggle                     |
| `NETBOX_URL`                       | NetBox base URL                                  |

stdio mode adds **no new env vars** — invocation parameters and
credentials are passed via the client config's `env` block.
