# MCP tool-loading failure — investigation findings

> # 🛑 SUPERSEDED — DO NOT ACT ON THIS DOCUMENT
>
> **Every headline conclusion below has been fixed.** This is retained only as
> a record of how the defect was diagnosed. Do not use it to decide what to do.
>
> | This document says | Reality since 2026-07-20 |
> |---|---|
> | "Nothing ever starts the MCP servers" (§2, §3) | **Fixed in `dfc99b98`.** The api container launches `python -m project.ai.mcp.run_servers` in the background before gunicorn, logging to `/tmp/mcp_servers.log`. See `docker-compose.override.yml:16`. |
> | The launcher is broken — `SERVERS` registry paths never resolve (§4) | **Fixed in `f8c5a26a`.** The registry is now package-relative via `__package__`, so it resolves under either import root. See `run_servers.py:79-82`. |
> | `_tool_executor` is a sync `def` and cannot drive async tools (§5) | **Fixed in `ecbddbef` + `581ac14f`.** `_tool_executor` is `async def` (`agent/graph.py:321`) and dispatches with `await bound.ainvoke(...)` (`:551`); all five `routes.py` callsites now use `graph.ainvoke`. |
> | §6 "Recommended fix (**not applied**)" | **BOTH parts have been applied** — see the commits above. |
> | MCP tool count degrades to 0 | The registry now loads **14 MCP tools** (9 from `malcolm_server.py`, 5 from `malcolm_api_server.py`), for **34 total**. |
>
> A further schema defect found in the same pass — `compose_injected_schema`
> assumed Pydantic, but MCP tools carry a JSON Schema dict — was fixed in
> `7d7f7ba2`.
>
> For current operational guidance see [`DEV_STACK.md`](./DEV_STACK.md).

**Date:** 2026-07-19 (investigation) · **Base:** `langchain-poc @ 22dc3e28` · **Branch:** `mcp-investigation`
**Status:** ~~INVESTIGATION ONLY — no fix applied~~ → **SUPERSEDED; all findings fixed 2026-07-20.** Historical record only.

---

## 1. The real sub-exception

The reported wrapper —

```
MCP tools unavailable (graph degrades to direct + next_page): unhandled errors in a TaskGroup (1 sub-exception)
```

— unwraps to:

```
httpx.ConnectError: All connection attempts failed
  caused by httpcore.ConnectError: All connection attempts failed
  raised from mcp/client/streamable_http.py:340 _handle_post_request
    -> POST http://localhost:8085/mcp   (server key "malcolm")
    -> POST http://localhost:8088/mcp   (server key "malcolm_api")
```

**It is a plain TCP connection refusal, not an import error, not an API-shape mismatch.**

Independently confirmed from inside the api container:

```
curl http://localhost:8085/mcp -> curl: (7) Failed to connect ... Could not connect to server
curl http://localhost:8088/mcp -> curl: (7) Failed to connect ... Could not connect to server
```

The only listening socket in the api container is `00000000:1388` = **port 5000 (gunicorn)**. Nothing
listens on 8085 or 8088.

## 2. Root cause

**Nothing in the stack ever starts the MCP servers.** There is no MCP process, no MCP compose service,
and no entrypoint that launches one.

Evidence:

- `docker-compose.override.yml` `api.command` runs only `pip install ... ; [bootstrap] ; gunicorn ...`.
  It does not start `run_servers`.
- `git log --all -S'8085' -- docker-compose.override.yml docker-compose.yml` → **zero commits**.
  A compose service for MCP has never existed in this repo's history.
- `grep -rn 'run_servers|8085' --include='*.conf' --include='*.sh' --include='Dockerfile*'` → **no hits**.
  No supervisor/entrypoint launcher either.
- The consumer defaults are unoverridden: `env | grep -i mcp` in the container → **NONE**, so
  `api/project/ai/agent/mcp_client.py:139-146` falls back to `http://localhost:8085` / `:8088`.

The client code is correct and the design is coherent (`mcp_client.py:24-27` states the servers and the
graph share the compose stack, hence `localhost` + streamable HTTP). The servers were simply always
expected to be launched by hand per `api/project/ai/mcp/README.md:25` and never were.

### Secondary defect — the documented launcher is itself broken

Even if an operator runs the documented command, it fails:

```
$ docker exec ... python -m project.ai.mcp.run_servers
ModuleNotFoundError: No module named 'ai'
  at api/project/ai/mcp/run_servers.py:88 in _start_server -> importlib.import_module(module_path)
```

`api/project/ai/mcp/run_servers.py:75-78`:

```python
SERVERS = {
    "malcolm": ("ai.mcp.malcolm_server", 8085),
    "malcolm-api": ("ai.mcp.malcolm_api_server", 8088),
}
```

The registry uses import root `ai.*` (requires `PYTHONPATH=api/project`), while the README and every
documented invocation use `python -m project.ai.mcp.run_servers` (requires `PYTHONPATH=api`). The two
roots are mutually exclusive — **no single `PYTHONPATH` satisfies both**, so the HTTP path and the stdio
path are both unreachable as documented. Verified in-container:

- `import project.ai.mcp.malcolm_server` → **OK** (`FastMCP`, has `streamable_http_app`)
- `import ai.mcp.malcolm_server` → **ModuleNotFoundError: No module named 'ai'**

`git log --all -S'"ai.mcp.malcolm_server"'` → introduced in `a4a1f569` ("attempting to merge in AI feature
code"), and `-S'"project.ai.mcp.malcolm_server"'` returns **nothing** — the path has been wrong since the
code first landed and was never correct.

## 3. Not a dependency break

The `langchain-mcp-adapters` 0.2.0 broken-import hazard is **not** in play. Installed in-container:

| package | version | note |
| --- | --- | --- |
| `langchain-mcp-adapters` | **0.2.2** | satisfies the override pin `>=0.2.2,<0.3`; not the broken 0.2.0 |
| `langchain-core` | 1.4.3 | |
| `langchain` | 1.3.7 | |
| `langgraph` | 1.2.4 | |
| `mcp` | 1.27.2 | |
| `httpx` | 0.28.1 | |

`from langchain_mcp_adapters.client import MultiServerMCPClient` imports cleanly and the failure occurs at
the network layer, well past import.

**Positive proof the code path works.** I started both servers on throwaway ports (18085/18088 — chosen so
the real 8085/8088 stayed free and the parallel agent was unaffected) inside the running api container and
pointed a `MultiServerMCPClient` at them:

```
MCP TOOL COUNT: 14
 malcolm_ask, malcolm_explain_field, malcolm_list_dashboards, malcolm_get_dashboard_profile,
 malcolm_pivot, malcolm_list_investigations, malcolm_get_investigation, malcolm_workflow,
 malcolm_search_fields, malcolm_api_malcolm_list_fields, malcolm_api_malcolm_aggregate,
 malcolm_api_malcolm_ingest_health, malcolm_api_malcolm_document, malcolm_api_malcolm_version
```

Handshake, `ListToolsRequest`, and session teardown all returned HTTP 200 with adapter 0.2.2. The scratch
script was deleted and both ports are closed again.

**Sync vs async paths.** `tools_registry.build_all_tools` (sync, used by `graph.py:392` in `_tool_executor`,
which is a sync `def` at `graph.py:269`) and `abuild_all_tools` (async) both degrade identically here —
I reproduced the same `ConnectError` warning through each. The sync path's `asyncio.run` guard
(`mcp_client.py:build_mcp_tools`) is not implicated.

## 4. Regression or pre-existing?

**Pre-existing — it has never worked in this environment.** Not a regression from today's teardown/rebuild.

The rebuild wiped OpenSearch data and rebuilt only `dashboards-helper`; neither touches MCP. The two
causes (no launcher in compose, wrong import root in `run_servers.py`) are both original to the code and
provable from git history as never having been otherwise. The graph's graceful degradation
(`tools_registry.py:86-120`) is exactly why this stayed invisible.

## 5. Blast radius

**Lost:** the 14 MCP tools above. The graph runs on 20 direct tools (verified: `build_all_tools()` → 20).

- **4 are redundant** with direct tools already loaded: `malcolm_api_malcolm_list_fields` ≈ `malcolm_api:list_fields`,
  `malcolm_api_malcolm_aggregate` ≈ `malcolm_api:aggregate`, `malcolm_list_dashboards` ≈ `grounding:search_dashboards`,
  `malcolm_get_dashboard_profile` ≈ `grounding:get_dashboard_detail`.
- **10 have no direct equivalent**: `malcolm_ask`, `malcolm_workflow`, `malcolm_explain_field`, `malcolm_pivot`,
  `malcolm_list_investigations`, `malcolm_get_investigation`, `malcolm_search_fields`,
  `malcolm_api_malcolm_ingest_health`, `malcolm_api_malcolm_document`, `malcolm_api_malcolm_version`.

**Runtime consumers:** only `tools_registry` → `graph.py` (`_tool_selector` / `_tool_executor`). No Flask
route, widget, or shipped workflow calls `aget_mcp_tools` / `build_mcp_tools` directly. So `/ask`, the
widget, routing, safety, and telemetry are all fully functional on the direct set. Acts 1, 2, 3, and 5 of
the demo are unaffected.

The real loss is the **external-agent surface** — the thing Act 4 is about.

### Caution if MCP is enabled before the demo

`malcolm_server.ask` calls `compile_graph` (`api/project/ai/mcp/malcolm_server.py:22,151`). Once the servers
are up, the in-graph tool list gains `malcolm_ask` / `malcolm_workflow`, which re-enter `compile_graph`.
That re-entrancy has **never been exercised**, because MCP tools have never loaded. Enabling MCP therefore
changes graph behaviour on a previously untested path. This is a risk to weigh against demo value — it is
not a defect I observed, and I did not test it.

## 6. Recommended fix (not applied)

Two parts; part A is a prerequisite for part B.

**A. Correct the import root** — `api/project/ai/mcp/run_servers.py:75-78`. Make the module paths
package-relative so they are correct under either `PYTHONPATH`:

```python
SERVERS = {
    "malcolm": (f"{__package__}.malcolm_server", 8085),
    "malcolm-api": (f"{__package__}.malcolm_api_server", 8088),
}
```

(A literal `"project.ai.mcp.malcolm_server"` also works for the container, but breaks the local
`PYTHONPATH=api/project` workflow the current comment describes; `__package__` satisfies both.)
This also cleans up `--list`, which currently prints the wrong paths on screen. **2-line edit, ~5 min.**

**B. Actually start the servers.** Two options:

- *Immediate, zero-restart (demo unblock):* `run_servers.py` is bind-mounted, so after fix A,
  `docker exec -d -e PYTHONPATH=/malcolm/api 31smart_malcolm-api-1 python -m project.ai.mcp.run_servers`
  starts both servers in the running container. `localhost:8085/8088` then resolves and MCP tools load.
  Does not survive a container restart. **~2 min.**
- *Durable:* add the launcher to `api.command` in `docker-compose.override.yml` before `gunicorn`:
  `PYTHONPATH=/malcolm/api python -m project.ai.mcp.run_servers >/tmp/mcp.log 2>&1 &`.
  Requires `docker compose up -d api` — **must be coordinated with the parallel agent**. **~10 min.**

Keep the servers in the **same container**: `mcp_client` defaults to `http://localhost`. A separate compose
service would additionally require `AI_MCP_HTTP_BASE_URL=http://<service-name>`.

**Total effort: ~15-20 min including verification.** Verification is already proven — expect
`abuild_all_tools()` to return **34** (20 direct + 14 MCP).

**No dependency pin change is needed.** Installed versions are correct.

## 7. Verdict for Act 4

**Demoable with changes.** Per-beat:

| beat | as written | status |
| --- | --- | --- |
| 4.1 show `README.md` transport table | `cat` a file | **works**, no dependency |
| 4.2 `run_servers --transport stdio --server malcolm` | live command | **FAILS** — `ModuleNotFoundError: No module named 'ai'` |
| 4.3 `curl http://localhost:8085/` | live command | **FAILS** — nothing listening |

Important nuance: the **recorded tape** `demo/tapes/act4-mcp-stdio.tape` only runs `--help` and `--list`,
and I verified **both work today**. So if Act 4 ships as the tape, it plays fine as-is — with the cosmetic
wart that `--list` prints `ai.mcp.malcolm_server` seconds after the README on screen says
`project.ai.mcp.malcolm_server`. Fix A alone removes that inconsistency.

- **Tape-only Act 4:** demoable now; fix A recommended for the on-screen consistency.
- **Live Act 4.2 + 4.3 as scripted in `demo-script.md`:** requires fixes A **and** B. Both are small and
  verified to work.
- **Cut** is only necessary if neither fix can be landed and the live script is used verbatim.
