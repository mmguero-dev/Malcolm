# Stack rebuild + re-ingest runbook

Wiping and re-ingesting the dev stack, without losing anything that cannot be
rebuilt from git. Written 2026-07-31 while chasing a Suricata ingest failure;
the backup half is generic and applies to any rebuild.

Companion to [`DEV_STACK.md`](DEV_STACK.md) (day-to-day operation).

---

## 1. What a wipe actually destroys

`scripts/wipe` removes these bind-mounted paths (see the `boundPathsToWipe`
tuple in `scripts/wipe`):

| Path | Contents |
| --- | --- |
| `opensearch/nodes` | **every index** — `.kibana_1`, `malcolm-ai-grounding`, telemetry, traces, checkpoints, audit, all `arkime_*` |
| `pcap/` (`processed`, `upload`, `arkime-live`) | **the capture files themselves** |
| `zeek-logs/` (`current`, `processed`, `live`, `extract_files`) | Zeek output + extracted files |
| `suricata-logs/` | Suricata output |
| `valkey/data`, `filescan/data/logs`, `upload/.../files` | queue + scan state |

It does **not** touch `config/*.env`, the curlrc files, `nginx/htpasswd`,
any `certs/` directory, `.configured`, or `postgres/`.

### Two traps

**`wipe` deletes the test PCAPs.** They live only in `pcap/processed/`, which
is on the list. Wipe without copying them out and there is nothing left to
re-ingest. (`scripts/fetch-test-pcaps.sh` can re-download them, but that needs
network and the upstream repo.)

**`dashboards-helper` is a locally-built image with no registry copy.**
`docker image inspect ... --format '{{.RepoDigests}}'` returns `[]`. It has
both AI telemetry dashboards baked in (97 dashboards total, via
`ADD dashboards/dashboards` in `Dockerfiles/dashboards-helper.Dockerfile`).
A `docker compose pull` replaces it with the upstream image and silently drops
the AI dashboard provisioning. Either `docker save` it first or rebuild it from
the Dockerfile afterwards — the dashboard JSONs are in git, so a rebuild
reproduces it.

**`postgres/` (NetBox) survives a wipe.** For an honest test of
`NETBOX_AUTO_POPULATE` you must clear it deliberately, otherwise you cannot
tell whether the re-ingest populated NetBox or the old rows simply persisted.

---

## 2. Backup

Target a directory **outside** the Malcolm tree so `wipe` cannot reach it.

```bash
R=~/_workspace/50.projects/31.SMART_malcolm
B=~/malcolm-backup-$(date +%Y%m%d)
mkdir -p "$B"

# 1. The capture files — wipe deletes these, and without them there is
#    nothing to re-ingest.
cp -a "$R"/pcap/processed/*.pcap "$B"/
(cd "$B" && sha256sum *.pcap > pcaps.sha256)

# 2. Host-local config + auth. Not destroyed by `wipe`, but unreproducible
#    from git (all of config/*.env is gitignored) and regenerated with NEW
#    credentials if you ever re-run ./scripts/configure or auth_setup.
tar czf "$B"/config-and-auth.tgz -C "$R" \
  config/*.env .opensearch.primary.curlrc .opensearch.secondary.curlrc \
  .configured nginx/htpasswd nginx/certs nginx/nginx_ldap.conf \
  logstash/certs filebeat/certs htadmin/metadata arkime/etc/wise.ini demo/.env

# 3. The locally-built image — no registry copy exists.
docker save ghcr.io/idaholab/malcolm/dashboards-helper:26.04.1 \
  | gzip -1 > "$B"/dashboards-helper-image.tgz

# 4. OpenSearch indices. `logs` is Malcolm's pre-registered fs snapshot repo.
curl -s -K "$R"/.opensearch.primary.curlrc \
  -X PUT "https://localhost:9200/_snapshot/logs/prewipe-$(date +%Y%m%d)?wait_for_completion=true" \
  -H 'Content-Type: application/json' -d '{
    "indices": ".kibana_1,malcolm-ai-grounding,malcolm_ai_telemetry-*,malcolm_ai_traces-*,malcolm_ai_audit-*",
    "include_global_state": false
  }'
# The repo lives at opensearch-backup/, inside the tree — copy it out too.
tar czf "$B"/opensearch-snapshot-repo.tgz -C "$R"/opensearch-backup logs

# 5. NetBox, so clearing it for a clean auto-populate test is reversible.
docker exec 31smart_malcolm-postgres-1 pg_dump -U netbox -d netbox \
  | gzip > "$B"/netbox-db.sql.gz
```

Verify before wiping anything:

```bash
ls -lh "$B"                                   # expect ~200 MB total
curl -s -K "$R"/.opensearch.primary.curlrc \
  'https://localhost:9200/_cat/snapshots/logs?h=id,status,indices'   # SUCCESS
zcat "$B"/netbox-db.sql.gz | grep -c 'COPY public'                   # non-zero
```

### What is reproducible from git (backed up only as insurance)

* **The 2 AI telemetry dashboards** — `dashboards/dashboards/malcolm-ai-telemetry-{operator,introspection}.json`
  are **self-contained** export bundles (8 and 7 objects: both dashboards, all
  11 visualizations, the index-patterns). Also baked into the helper image.
* **`malcolm-ai-grounding`** — fully reproducible; **proven by destructive test
  2026-07-31** (see §6). Takes ~7 s. Restoring it from the snapshot is still
  the faster path, but rebuilding is safe.

### What to deliberately NOT restore

* **Session indices** (`arkime_sessions3-*`) — re-creating them is the point.
* **`postgres/` / NetBox** — restoring masks whether auto-populate worked.
* **Telemetry + traces** — the existing rows are from 2026-07-20 and the
  dashboards' saved 30-day window expires ~2026-08-19. Regenerating with a few
  `/ask` calls gives fresh timestamps.

---

## 3. Forcing a re-ingest (the part that is not obvious)

`shared/bin/pcap_watcher.py` (lines 68-70) queries the **`arkime_files`**
index "to avoid re-processing (duplicating sessions for) files that have
already been processed". So copying PCAPs back into `pcap/upload/` is a
**silent no-op** — the watcher moves them to `processed/` and publishes
nothing. Two supervisor processes are involved and only the first is a mover:

* `watch-upload` (`watch-pcap-uploads-folder.py`) — moves `upload/` → `processed/`
* `pcap-publisher` (`pcap_watcher.py --directory /pcap/processed`) — checks
  `arkime_files`, then publishes to Zeek / Suricata / Arkime

Recipe:

```bash
R=~/_workspace/50.projects/31.SMART_malcolm
# 1. drop the session data (targeted — NOT scripts/wipe)
curl -s -K "$R"/.opensearch.primary.curlrc -X DELETE \
  'https://localhost:9200/arkime_sessions3-2*'
# 2. make the watcher forget the files
curl -s -K "$R"/.opensearch.primary.curlrc -X POST \
  'https://localhost:9200/arkime_files_v30/_delete_by_query?refresh=true' \
  -H 'Content-Type: application/json' -d '{"query":{"match_all":{}}}'
# 3. re-present them
cp "$R"/pcap/processed/*.pcap "$R"/pcap/upload/
# 4. restart the monitor — it runs with `--ignore-existing false`, so it
#    rescans processed/ on boot rather than waiting on an inotify event
docker restart 31smart_malcolm-pcap-monitor-1
```

Expect ~15 min. Progress:

```bash
curl -s -K "$R"/.opensearch.primary.curlrc \
  -H 'Content-Type: application/json' \
  'https://localhost:9200/arkime_sessions3-*/_search?size=0' \
  -d '{"aggs":{"p":{"terms":{"field":"event.provider"}}}}'
```

Reference figures for the 6-PCAP set: **zeek 263,136 · arkime 10,058 ·
suricata 5,953** (total 279,147). Both zeek and arkime reproduce exactly, so a
mismatch localises the failure to one analyzer.

---

## 4. After the rebuild — re-provision checklist

1. `docker exec 31smart_malcolm-api-1 printenv AI_DEFAULT_TIME_FROM` → `now-6y`.
   Set in `docker-compose.override.yml` (tracked). **`docker compose restart`
   does not re-read env — use `up -d`.** Without it every dashboard the
   assistant opens is empty, because the capture is 2021-03..2022-03 and the
   product default is `now-1d`.
2. Confirm both AI dashboards exist:
   `GET .kibana_1/_doc/dashboard:malcolm-ai-telemetry-operator-dashboard`
   (and `…-introspection-dashboard`). If the helper did not import them,
   import the two JSONs from `dashboards/dashboards/` out of band.
3. Confirm `malcolm-ai-grounding` is populated (`_count` ≈ 6.6k). If empty,
   rebuild it — see §6. Retrieval degrades quietly without it (field hints go
   empty and the routing prompt loses the real field names), so nothing will
   fail loudly to tell you.
4. Set Trace Analytics' span index to `malcolm_ai_traces-*`.
5. Generate fresh telemetry with a handful of `/ask` calls, then re-check the
   dashboards render.
6. Re-verify in a **browser**, not just via the API — every dashboard defect
   found so far was invisible to API checks.

---

## 5. Restore

```bash
B=~/malcolm-backup-20260731; R=~/_workspace/50.projects/31.SMART_malcolm
cp "$B"/*.pcap "$R"/pcap/processed/                 # captures
tar xzf "$B"/config-and-auth.tgz -C "$R"            # config + auth
docker load < "$B"/dashboards-helper-image.tgz      # the local-only image
tar xzf "$B"/opensearch-snapshot-repo.tgz -C "$R"/opensearch-backup
zcat "$B"/netbox-db.sql.gz | docker exec -i 31smart_malcolm-postgres-1 psql -U netbox -d netbox
```

Restoring indices from the snapshot (the repo must be registered on the fresh
cluster — Malcolm registers `logs` itself):

```bash
curl -s -K "$R"/.opensearch.primary.curlrc -X POST \
  'https://localhost:9200/_snapshot/logs/prewipe-20260731/_restore' \
  -H 'Content-Type: application/json' \
  -d '{"indices":"malcolm-ai-grounding","include_global_state":false}'
```

`.kibana_1` will already exist on a fresh stack; close it or restore under a
rename before overwriting it. Restoring under a rename is also the clean way to
**diff** a rebuilt index against its backup without touching the live one:

```bash
curl -s -K "$R"/.opensearch.primary.curlrc -X POST \
  'https://localhost:9200/_snapshot/logs/prewipe-20260731/_restore?wait_for_completion=true' \
  -H 'Content-Type: application/json' -d '{
    "indices": "malcolm-ai-grounding", "include_global_state": false,
    "rename_pattern": "malcolm-ai-grounding",
    "rename_replacement": "grounding-baseline-check"
  }'
```

---

## 6. Rebuilding `malcolm-ai-grounding`

There is **no CLI** — both halves are library calls, run inside the api
container. The `@tool`-decorated MCP entry point needs `.fn` to reach the
underlying coroutine, and `_init()` first.

```bash
# Tier-1 (85 nav docs, embedded) + Tier-2 (795 per-panel docs) from the
# vendored corpus in git. Also (re)creates the index mapping AND the
# cluster-level `grounding-hybrid-pipeline` search pipeline.
docker exec 31smart_malcolm-api-1 python -c "
import asyncio
from project.ai.rag import create_grounding_index, ingest_grounding_corpus
asyncio.run(create_grounding_index()); asyncio.run(ingest_grounding_corpus())"

# tier:field docs, sourced from the LIVE Malcolm API field list.
# NB the tool is build_knowledge_base — `build_knowledge_index` appears only
# in a docstring and does not exist.
docker exec 31smart_malcolm-api-1 python -c "
import asyncio
from project.ai.mcp import malcolm_server as ms
ms._init(); asyncio.run(ms.build_knowledge_base.fn())"
```

**Verified 2026-07-31** by deleting both the index and the search pipeline
(a real wipe destroys cluster state too, so testing the index alone would have
been a weaker test) and rebuilding: Tier-1 **85** and Tier-2 **795** reproduced
exactly, mapping identical (9 properties, `embedding` `knn_vector`/768),
pipeline back, retrieval byte-identical (same top hit and the same 14 File
Scanning fields in the same order; `dns tunneling` → Tunnels/DNS/DNP3), live
`/ask` → `file.mime_type` 4/4. Whole rebuild: **~7 s**.

`tier:field` came back **5771 vs 5666** — 105 added, none removed, all
`.keyword` subfields and geo fields newly mapped by the preceding re-ingest.
That is correct: the corpus halves are git-stable, but `tier:field` is derived
from live cluster state and is *supposed* to track it. Do not treat a changed
`tier:field` count as a regression; diff it against the snapshot (§5) first.

### The defences are layered — verify them separately

With the grounding index deleted entirely, `/ask` still emitted the correct
`file.mime_type` 4/4. Field-name grounding has three independent layers and
only the first depends on this index:

1. **Retrieval** (`rag.dashboard_field_hints`) — needs `malcolm-ai-grounding`.
   Degrades to `[]` with a logged warning; nothing fails loudly.
2. **Canonicalisation** (`field_mappings.canonicalize_field`) — reads local
   `config/grounding/tier0.index.yml`. Survives a total OpenSearch outage.
3. **Flagging** — annotates whatever stays unresolved.

So a green `/ask` does **not** prove retrieval is healthy. Check the index
count directly.
