#!/usr/bin/env python3
"""Start Malcolm MCP servers locally for testing.

Runs each service MCP on its configured port (HTTP transport) or as a
single stdio process. Connects to Malcolm services via the nginx proxy
on localhost:443 by default.

Usage:
    # HTTP transport (default; starts all servers as threads):
    python -m project.ai.mcp.run_servers

    # HTTP transport, restrict to specific servers:
    python -m project.ai.mcp.run_servers malcolm-api

    # stdio transport (one server per process; for Claude Desktop / Cursor):
    python -m project.ai.mcp.run_servers --transport stdio --server malcolm
    python -m project.ai.mcp.run_servers --transport stdio --server malcolm-api

    # List available servers:
    python -m project.ai.mcp.run_servers --list
"""

import argparse
import logging
import os
import sys

logger = logging.getLogger("mcp-runner")

# When running outside Docker, point at the nginx proxy on localhost.
# Inside Docker these would resolve via container hostnames.
DEFAULTS = {
    "ARKIME_URL": "https://localhost:443/arkime",
    "ARKIME_VERIFY_SSL": "false",
    "OPENSEARCH_URL": "https://localhost:9200",
    "OPENSEARCH_SSL_CERTIFICATE_VERIFICATION": "false",
    "MALCOLM_API_URL": "https://localhost:443",
    "MALCOLM_API_PREFIX": "mapi",
    "NETBOX_URL": "https://localhost:443/netbox",
}

# Auth defaults (loaded from ai.env, or set manually)
AUTH_DEFAULTS = {
    "OPENSEARCH_USER": "",
    "OPENSEARCH_PASSWORD": "",
    "MALCOLM_API_USER": "",
    "MALCOLM_API_PASSWORD": "",
    "MALCOLM_API_VERIFY_SSL": "false",
}


def _load_env():
    """Set env vars from ai.env and defaults for local testing."""
    # Load ai.env if it exists
    ai_env_path = os.path.join(os.path.dirname(__file__), "../../../../config/ai.env")
    ai_env_path = os.path.normpath(ai_env_path)
    if os.path.exists(ai_env_path):
        logger.info("Loading %s", ai_env_path)
        with open(ai_env_path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, _, val = line.partition("=")
                    os.environ.setdefault(key.strip(), val.strip())

    # Apply defaults for local dev (don't override existing env vars)
    for key, val in {**DEFAULTS, **AUTH_DEFAULTS}.items():
        os.environ.setdefault(key, val)


# Server registry: name -> (module, default_port)
# Module paths are package-relative via __package__ so the registry resolves
# under EITHER import root: PYTHONPATH=api (documented `python -m
# project.ai.mcp.run_servers`) or PYTHONPATH=api/project. The previous
# hardcoded "ai.mcp.*" only resolved under the latter, so every documented
# invocation died with ModuleNotFoundError (found 2026-07-17).
SERVERS = {
    "malcolm": (f"{__package__}.malcolm_server", 8085),
    "malcolm-api": (f"{__package__}.malcolm_api_server", 8088),
    # Service MCPs (Arkime, OpenSearch, NetBox) are external — see docs/adr/007
}


def _start_server(name, module_path, port):
    """Import and start a single MCP server via uvicorn in a thread."""
    import importlib
    import threading
    import uvicorn

    mod = importlib.import_module(module_path)
    app = mod.mcp.streamable_http_app()
    logger.info("Starting %s MCP on port %d (http://localhost:%d/mcp)", name, port, port)

    config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    return thread


def run_all(names):
    """Start MCP servers in threads, block until interrupted (HTTP transport)."""
    threads = []
    for name in names:
        module_path, default_port = SERVERS[name]
        port_env = f"AI_MCP_{name.upper().replace('-', '_')}_PORT"
        port = int(os.environ.get(port_env, default_port))
        threads.append(_start_server(name, module_path, port))

    logger.info("All servers started. Press Ctrl+C to stop.")
    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        logger.info("Shutting down.")


def run_stdio(name):
    """Run a single MCP server over stdio (blocks until client disconnects).

    stdio is point-to-point: one process serves exactly one client over
    stdin/stdout. Logging must go to stderr — stdout is reserved for the
    line-oriented JSON-RPC MCP protocol stream.
    """
    import importlib

    module_path, _default_port = SERVERS[name]
    mod = importlib.import_module(module_path)
    logger.info("Starting %s MCP on stdio (module=%s)", name, module_path)
    # FastMCP.run(transport="stdio") blocks until the client disconnects.
    mod.mcp.run(transport="stdio")


def _build_parser():
    parser = argparse.ArgumentParser(
        prog="run_servers",
        description="Start Malcolm MCP servers (HTTP threaded, or single-process stdio).",
    )
    parser.add_argument(
        "--transport",
        choices=("http", "stdio"),
        default="http",
        help="Transport: 'http' (default) starts all servers as threaded uvicorn apps "
        "on their respective ports; 'stdio' runs ONE server in this process over "
        "stdin/stdout (use --server to pick which one).",
    )
    parser.add_argument(
        "--server",
        choices=tuple(SERVERS.keys()),
        default=None,
        help="Required with --transport stdio: which single server to run. "
        "Ignored (with a warning) when --transport http.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available MCP servers and exit.",
    )
    parser.add_argument(
        "names",
        nargs="*",
        help="HTTP mode only: optional positional list of server names to start "
        "(defaults to all). Ignored when --transport stdio.",
    )
    return parser


def main():
    parser = _build_parser()
    args = parser.parse_args()

    # Configure logging based on transport. In stdio mode, stdout is reserved
    # for the JSON-RPC protocol stream, so all logging MUST go to stderr.
    if args.transport == "stdio":
        logging.basicConfig(
            level=logging.INFO,
            format="%(name)s %(levelname)s: %(message)s",
            stream=sys.stderr,
        )
    else:
        logging.basicConfig(
            level=logging.INFO,
            format="%(name)s %(levelname)s: %(message)s",
        )

    _load_env()

    if args.list:
        print("Available MCP servers:")
        for name, (mod, port) in SERVERS.items():
            print(f"  {name:15s}  port {port}  ({mod})")
        return

    if args.transport == "stdio":
        if args.server is None:
            parser.error("--transport stdio requires --server {malcolm,malcolm-api}")
        if args.names:
            parser.error(
                "positional server names are not allowed with --transport stdio; "
                "use --server to pick exactly one"
            )
        logger.info("Starting MCP server %s on stdio transport", args.server)
        run_stdio(args.server)
        return

    # HTTP transport (default; preserves original behavior).
    if args.server is not None:
        logger.warning("--server is ignored with --transport http; use positional names")

    if args.names:
        unknown = [a for a in args.names if a not in SERVERS]
        if unknown:
            logger.error("Unknown servers: %s", ", ".join(unknown))
            logger.info("Available: %s", ", ".join(SERVERS.keys()))
            sys.exit(1)
        names = args.names
    else:
        names = list(SERVERS.keys())

    logger.info("Starting MCP servers: %s", ", ".join(names))
    run_all(names)


if __name__ == "__main__":
    main()
