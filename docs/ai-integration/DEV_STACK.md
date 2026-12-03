# Malcolm AI dev stack — where it runs and how to reach it

The dev stack runs **on rlyeh**. You reach it **from carcossa over an ssh tunnel**.

Do not bring the full stack up on carcossa. It has 62 GiB of RAM and roughly
half of that is already spoken for by the desktop and the `aigentic-*` stack;
the 29-container Malcolm stack pushed it out of memory and took the host down
(2026-07-07). rlyeh has 503 GiB and 128 cores and carries the stack without
noticing it.

## Spin-up

The stack is normally already up on rlyeh — it survives for weeks at a time.
Check before you start anything:

```bash
ssh rlyeh 'docker ps --filter name=31smart_malcolm --format "{{.Names}}\t{{.Status}}"'
```

Expect 29 containers, all `healthy`. If they are not running, bring them up
**on rlyeh** (not here):

```bash
ssh rlyeh
cd /home/rcooley/_workspace/50.projects/31.SMART_malcolm
docker compose --profile malcolm \
  -f docker-compose.yml -f docker-compose-dev.yml -f docker-compose.override.yml up -d
```

Ollama runs natively on rlyeh's host (`127.0.0.1:11434`), and a `socat` relay
republishes it on rlyeh's docker0 so the api container can reach it — the api's
`OLLAMA_URL` is `http://172.17.0.1:11434`, which resolves *on rlyeh*. If `/ask`
starts returning `intent=unknown`, check that relay first:

```bash
ssh rlyeh 'pgrep -af socat; curl -s -o /dev/null -w "%{http_code}\n" http://172.17.0.1:11434/api/tags'
# if dead:
ssh rlyeh 'nohup socat TCP-LISTEN:11434,bind=172.17.0.1,reuseaddr,fork TCP:127.0.0.1:11434 &>/dev/null & disown'
```

(The stack also contains an unused `ollama-1` container. It publishes no ports
and nothing points at it. Ignore it.)

## The tunnel — required to reach the UI from carcossa

```bash
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
  -L 127.0.0.1:8443:172.18.0.25:443 rlyeh
```

Then browse **https://localhost:8443/**. You will get a cert warning (the
Malcolm cert has no SubjectAltName); click through. Basic Auth user is
`rcooley`, password is whatever you chose during `./scripts/auth_setup` on
rlyeh.

Leave that ssh in a terminal, or `nohup … & disown` it. It is deliberately not
a systemd unit — the tunnel is only needed when you actually want the UI.

### Why it must terminate on 172.18.0.25

`172.18.0.25` is the nginx-proxy **container bridge IP** on rlyeh. This is
load-bearing. rlyeh's nginx-proxy emits a fatal TLS `unrecognized_name` alert
(alert 112) on every non-bridge path — `127.0.0.1`, the physical NICs, the
nodelocaldns IP all fail, while the docker bridges and virbr0 all work. The
cause is almost certainly cilium's eBPF datapath on rlyeh, which carcossa does
not run. The full disproof matrix is in the `reference-rlyeh-docker-userland-proxy`
memory; do not re-debug nginx, certs, SNI, or userland-proxy.

The tunnel sidesteps this entirely: the TLS bytes travel *inside* the SSH
connection, so the only TLS-visible hop on rlyeh is `sshd → 172.18.0.25`, which
is a bridge path and therefore clean. Verify with:

```bash
echo Q | openssl s_client -connect 127.0.0.1:8443 -servername localhost 2>&1 \
  | grep -E 'Protocol|Verify return|unrecognized'
# want: TLSv1.3 + "Verify return code: 21" (self-signed) and NO "unrecognized name"

curl -sk -o /dev/null -w '%{http_code}\n' https://127.0.0.1:8443/
# want: 401  (nginx is serving; Basic Auth challenge)
```

Confirm the bridge IP if the stack was ever recreated — it is not guaranteed
stable across a `compose down`/`up`:

```bash
ssh rlyeh 'docker inspect 31smart_malcolm-nginx-proxy-1 \
  -f "{{(index .NetworkSettings.Networks \"31smart_malcolm_default\").IPAddress}}"'
```

## AI telemetry — where traces go

**Traces terminate in Malcolm's own OpenSearch.** There is no Langfuse, no OTel
collector, no Data Prepper, and nothing extra to deploy.

`tracing.py` registers an OpenSearch `_bulk` span exporter as the primary sink,
writing LangGraph spans to `malcolm_ai_traces-000001` in the Data Prepper
otel-trace schema (`traceId` / `spanId` / `parentSpanId` / `durationInNanos` /
`serviceName` / `traceGroup` / …). Roughly 13 spans per `/ask`.

View them in **OpenSearch Dashboards → Observability → Trace Analytics**:

    https://localhost:8443/dashboards/app/observability-traces

That works because the Dashboards advanced settings point Trace Analytics at our
index instead of its default `otel-v1-apm-span-*`:

```
observability:traceAnalyticsSpanIndices       = malcolm_ai_traces-*
observability:traceAnalyticsCustomModeDefault = true
```

These are saved objects, not code. If Dashboards' saved-object index is ever
wiped, re-apply them (from inside the compose network, since nginx fronts auth —
note the `/dashboards` basePath and the `osd-xsrf` header):

```bash
curl -u "$CREDS" -X POST "http://dashboards:5601/dashboards/api/opensearch-dashboards/settings" \
  -H "osd-xsrf: true" -H "Content-Type: application/json" \
  -d '{"changes":{"observability:traceAnalyticsSpanIndices":"malcolm_ai_traces-*",
                  "observability:traceAnalyticsCustomModeDefault":true}}'
```

The Service Map tab will be empty — that view needs an `otel-v1-apm-service-map`
index, which only Data Prepper produces. Traces and Spans views work.

### The traces-index mapping trap

`bootstrap.py:_ensure_traces_index` is idempotent — it no-ops if the index
exists. Index templates only apply **at index creation**. So if the concrete
index is ever created before its template is registered, it silently falls back
to dynamic mapping and `traceId` / `spanId` / `serviceName` come out as `text`
instead of `keyword` — spans still get stored, but they can never be grouped
into traces, and Trace Analytics shows nothing. This is exactly what had
happened (the traces template was added by a later fix than the index).

If Trace Analytics is empty, check this first:

```bash
curl -sk -K .opensearch.primary.curlrc \
  https://localhost:9200/malcolm_ai_traces-000001/_mapping | grep -o '"traceId":{"type":"[a-z]*"'
# want keyword. If it says text, the index predates its template — reindex it
# through a freshly-created (correctly-templated) index; do NOT just delete it.
```

### Known gap: Elasticsearch mode is unsupported

Malcolm supports `OPENSEARCH_PRIMARY=elasticsearch-remote`, but **the AI subtree
does not**. `grep -riE 'elasticsearch|OPENSEARCH_PRIMARY|DatabaseMode'
api/project/ai/` returns nothing — the AI datastore path is hardwired to
`opensearchpy`. In `elasticsearch-remote` mode, tracing **and checkpoints and
audit** all break, not just telemetry. This predates the telemetry work.

Concretely: `tracing.py:194` and `bootstrap.py:96` pass `http_auth` (an
opensearch-py-only kwarg; ES8 wants `basic_auth`), and `tracing.py:412` calls
`bulk(body=...)` where ES8 wants `operations=`. `opensearch_saver.py` also uses
`ignore=[404]`, dropped in ES8.

If this is ever needed, the fix is *not* new config — reuse Malcolm's existing
datastore seam at `api/project/__init__.py:189-249`, which already branches on
`DatabaseMode` and builds either client with the correct auth kwarg.
`elasticsearch==8.19.2` is already in `api/requirements.txt`, so the dependency
is present. Note Malcolm never runs Kibana (in ES mode the operator points
`DASHBOARDS_URL` at their own), and Kibana has no Trace Analytics equivalent —
Elastic APM expects a different schema entirely — so the UI story there would be
a data view over `malcolm_ai_traces-*`, not a waterfall.

## Running the tests

**You cannot run the test suite in the api container.** `pytest` is
deliberately not in `api/requirements.txt` (the production image ships without
it). Verified live on rlyeh (2026-07-20):

```
$ docker exec 31smart_malcolm-api-1 python --version
Python 3.14.5
$ docker exec 31smart_malcolm-api-1 python -m pytest --version
/usr/local/bin/python: No module named pytest
```

Run the suite on the host instead, from a venv built from
`api/requirements.txt` + `api/requirements-dev.txt`. No running stack is
needed — the suite is hermetic (live tests auto-skip).

### Building the dev venv

From the repo root (`.venv-*` is gitignored):

```bash
uv venv --python 3.12 .venv-dev
uv pip install --python .venv-dev/bin/python \
    -r api/requirements.txt -r api/requirements-dev.txt
.venv-dev/bin/python -m pytest api/project/ai/tests/ -q
```

Current baseline (fresh clone of `langchain-poc`, 2026-10-05, ~25s):

```
1671 passed, 18 skipped, 1 xfailed
```

Treat any deviation as a regression.

**Caveat: the venv is Python 3.12, while the api container is Python 3.14.5.**
The suite therefore does not run on the production interpreter.
Version-sensitive behaviour can pass here and fail in the container — pair a
green suite with a live run against the stack before trusting a behavioural
claim.

### Regenerating the telemetry dashboards

The two telemetry dashboard bundles under `dashboards/dashboards/` are
generated, and tests assert the committed JSON matches the generator
byte-for-byte. Regenerate on the **host** (`dashboards/` is not mounted into
the api container), with `scripts/` on `PYTHONPATH` so the `project` package
bootstrap can import `malcolm_utils`:

```bash
cd api
PYTHONPATH=../scripts ../.venv-dev/bin/python -m project.ai.tests.telemetry_operator_dashboards --write
PYTHONPATH=../scripts ../.venv-dev/bin/python -m project.ai.tests.telemetry_introspection_dashboards --write
```

When changing a bundle, bump `UPDATED_AT` in the generator first — the
dashboards helper only re-imports a dashboard whose `updated_at` is newer than
the installed copy.

### There is no CI for this work

`.github/workflows/` exists and holds 30 workflows, but **none of them touch
`api/project/ai`** — `grep -rl 'project/ai' .github/workflows/` returns nothing.
They are upstream Malcolm's build/release pipelines. Nothing runs these tests
automatically; nothing gates a merge on them. The baseline above is enforced by
you, by hand, or not at all.

## MCP servers start automatically — do not double-start them

Since `dfc99b98` the **api container starts the MCP servers itself**, before
gunicorn:

```yaml
# docker-compose.override.yml:15-17
PYTHONPATH=/malcolm/api nohup python -m project.ai.mcp.run_servers
  > /tmp/mcp_servers.log 2>&1 &
gunicorn --bind 0:5000 --chdir /malcolm/api manage:app
```

Both servers run as threaded uvicorn apps **inside the api container** (by
design — `mcp_client.py` defaults to `localhost:8085` / `localhost:8088`):

| Server | Port | Tools |
|---|---|---|
| `malcolm` | 8085 | 9 |
| `malcolm-api` | 8088 | 5 |

Before that commit nothing had *ever* started them, so `build_all_tools()`
silently degraded to 20 direct tools behind a graceful-degradation path. With
them running the registry loads **34** tools (19 direct + `core:next_page` + 14
MCP).

Check them with:

```bash
ssh rlyeh 'docker exec 31smart_malcolm-api-1 cat /tmp/mcp_servers.log'
ssh rlyeh 'docker exec 31smart_malcolm-api-1 curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8085/mcp'
```

⚠️ **`api/project/ai/mcp/README.md` still reads as though launching is manual.**
It predates this change. If you follow it inside a running api container you
will start a second copy and collide on ports 8085/8088. Launch by hand only
outside the container (e.g. for a Claude Desktop stdio client).

## Config: `config/ai.env` has no committed example

`docker-compose.override.yml:26` hard-requires `config/ai.env` via `env_file:`.
Compose **fails to start** if it is absent — and there is no `config/ai.env.example`
in the repo to copy from. The file is host-local and gitignored, so a fresh
clone cannot bring the stack up without someone telling you what belongs in it.

It no longer carries Langfuse keys (telemetry terminates in Malcolm's own
OpenSearch — see the telemetry section above); it is kept as the seam for any
operator secret that must stay out of the committed override. An empty file is
enough to satisfy compose if you have no such secrets.

## Keeping rlyeh's checkout in sync

`docker-compose.override.yml` bind-mounts `./api/project` into the api
container, so **rlyeh's working tree is the deployed code**. Keep it level with
carcossa.

### Topology: a bare hub on each host

Each host has **two** paths: a working tree and a sibling **bare** repo that
acts as its push target. Verified on both hosts 2026-07-20:

| Host | Working tree | Remotes it has |
|---|---|---|
| carcossa | `~/_workspace/50.projects/31.SMART_malcolm` | `origin` → `~/_workspace/50.projects/31.SMART_malcolm.git` (local bare hub) · `rlyeh` → `rlyeh:_workspace/50.projects/31.SMART_malcolm.git` (rlyeh's bare hub) |
| rlyeh | `~/_workspace/50.projects/31.SMART_malcolm` | `rlyeh` → `/home/rcooley/_workspace/50.projects/31.SMART_malcolm.git` (its own local bare hub) · `origin` → `git@github.inl.gov:SMART/malcolm.git` · `carcossa` → **dead, see below** |

**Direction is one-way: carcossa can reach rlyeh; rlyeh cannot reach carcossa.**
rlyeh's `carcossa` remote is a leftover and is **dead** — there is no reverse
ssh key, so `git fetch carcossa` on rlyeh fails. (Worse: a following
`git merge --ff-only FETCH_HEAD` will happily report "Already up to date" off a
*stale* FETCH_HEAD and silently do nothing. Don't trust it. Push from carcossa;
never try to pull from rlyeh.)

### The sync

Because the push target is a **bare** repo, there is no
`receive.denyCurrentBranch` problem and no remote-tracking-ref trick needed —
push the branch by name:

```bash
# on carcossa — push to rlyeh's bare hub
git push rlyeh langchain-poc

# on rlyeh — update the working tree from its own local bare hub
cd /home/rcooley/_workspace/50.projects/31.SMART_malcolm
git fetch rlyeh
git reset --hard rlyeh/langchain-poc
```

`reset --hard` rather than `merge --ff-only` is deliberate: rlyeh's working tree
is frequently dirty with **superseded committed copies** of files, which can
block a fast-forward. Verify the tree against history before you reset if you
are unsure anything there is unique — but in normal operation rlyeh is a
deployment target, not a place you author from, so nothing on it is precious.

> An earlier revision of this section documented pushing to rlyeh's **working
> tree** with a `refs/remotes/carcossa/...` ref to dodge `denyCurrentBranch`.
> That describes a topology that no longer exists. Use the bare-hub flow above.

`demo/` and `planning/` at rlyeh's repo root are **stale pre-reorg leftovers**
(superseded by the `docs/ai-integration/` relocation in `c2743b1b`). They are
untracked, so they neither block the fast-forward nor get clobbered by it.
`demo/` still holds a `node_modules/` and an `output/` — don't delete it blindly.

**gunicorn runs without `--reload`.** Files on disk change the instant you merge,
but the running workers keep the modules they imported at boot. After landing any
real code change, restart the api container:

```bash
ssh rlyeh 'cd /home/rcooley/_workspace/50.projects/31.SMART_malcolm && \
  docker compose -f docker-compose.yml -f docker-compose-dev.yml -f docker-compose.override.yml \
    up -d --force-recreate --no-deps api'
```

## Known rough edges on :8443

nginx forwards `Host $host` to its upstreams, and nginx's `$host` **strips the
port**; `X-Forwarded-Port` is `$server_port`, which is nginx's in-container
`443`, not `8443`. So an upstream that builds an absolute URL from those headers
emits `https://127.0.0.1/…` — portless — and your browser lands on carcossa's
port 443, where nothing listens.

Basic Auth is the active mode, so Keycloak (the usual offender) is out of the
redirect path, and the landing page / Arkime / Dashboards are predominantly
relative-URL. It should not bite. But if a click ever dumps you on a portless
`https://localhost/` that refuses to connect, this is why. The fix is to bind
the tunnel on 443 locally instead of 8443, which needs one of:

```bash
sudo sysctl -w net.ipv4.ip_unprivileged_port_start=0   # then -L 127.0.0.1:443:172.18.0.25:443
```

…or a socat container publishing `127.0.0.1:443`. Carcossa's port 443 is free.

## The demo harness does not work from carcossa as-is

`demo/.env` has been retargeted to `MALCOLM_URL=https://localhost:8443`, but two
things in `demo/justfile` still assume the stack is local:

- **`justfile:57`** runs `docker ps | grep -q 31smart_malcolm-nginx-proxy-1`
  against carcossa's *local* docker socket. It has no remote escape hatch and
  will hard-fail. This gates `check`, which gates every render target.
- **`justfile:69-73`** probes `OLLAMA_RELAY` (`172.17.0.1:11434`) from the
  *host*. On carcossa that bridge gateway means nothing. The AI path works
  anyway — rlyeh's api uses rlyeh's own relay — so this is a false negative.

Manual screen-capture recording needs neither of those, and needs no
`demo/.env` at all: the browser handles Basic Auth interactively. Only the
automated `just all` render is blocked. Fixing the harness for a remote stack is
unstarted work.
