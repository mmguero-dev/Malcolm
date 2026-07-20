# Malcolm AI Demo — Video-as-Code

> ## ⚠️ STALE FOR THE 2026-07-19 STACK — automated pipeline NOT re-verified
>
> This README documents the **automated** render pipeline (`demo.yaml` → Playwright +
> VHS + ffmpeg). It was **not** dry-run during the 2026-07-19 script refresh — only
> `demo-script.md` was, and `demo-manual.md` received that refresh's critical
> corrections. **For a recording tomorrow, drive it manually from `demo-script.md`.**
>
> Known-broken inputs this pipeline still depends on, all verified 2026-07-19:
>
> | Dependency | State |
> |---|---|
> | `auth/langfuse.json`, `just auth-langfuse`, `LANGFUSE_URL`, act `act6-langfuse` | **Dead.** Langfuse dropped 2026-07-14; telemetry now terminates in Malcolm's own OpenSearch. The whole Langfuse SSO branch (TODO-2) is obsolete. |
> | `demo/.env` `MALCOLM_USER`/`MALCOLM_PASSWORD` | **Rejected — 401.** Stack rebuilt 2026-07-19 regenerated auth. |
> | Any clip POSTing `{"workflow":"alert_triage"}` | **Dead contract** → `{"error":"Empty query"}`. Now `{"query":"…","workflow_id":"…"}`. |
> | Any clip typing `open arkime` | **Misroutes ~5 times in 6.** Use `open arkime sessions`. |
> | Any clip asserting a tool result | **Cannot pass.** `tool_executor` is sync, all 19 `@tool`s are async (`prop-langgraph-0513/M4`, unfixed). |
> | Any MCP clip (`run_servers`) | **Crashes** — `ModuleNotFoundError: No module named 'ai'`; ports 8085/8088 not listening. |
>
> `demo.yaml` and `scripts/*.spec.ts` were **out of scope** for the 2026-07-19 refresh
> and have not been audited against the above. Assume every act needs re-verification
> before `just all` produces a usable `demo.mp4`.

A self-contained pipeline that renders a 15–20 min product demo of the
Malcolm AI / LangGraph POC from versioned source files. Edit a YAML, tweak
a `.env`, run one command, get a fresh `demo.mp4`.

```
demo.yaml                 ← single source of truth (acts, clips, narration)
.env                      ← environment-specific overrides (gitignored)
.env.example              ← committed reference of every supported variable
orchestrator/render.py    ← reads YAML, drives Playwright + VHS + ffmpeg
scripts/*.spec.ts         ← Playwright clips (browser acts)
tapes/*.tape              ← VHS clips (terminal acts)
auth/                     ← saved storageState (Langfuse SSO), gitignored
output/                   ← per-clip mp4s + _normalized/ + final demo.mp4
.pw-results/              ← Playwright test artefacts (webm, traces) — separate
                            from output/ so Playwright's per-run clean can't
                            destroy rendered demo clips
justfile                  ← task runner
```

## How the pipeline works

```
┌──────────────┐        ┌─────────────────────┐        ┌────────────┐
│  demo.yaml   │ ──►    │ orchestrator/       │ ──►    │ output/    │
│  + .env      │        │   render.py         │        │  *.mp4     │
└──────────────┘        │                     │        │  demo.mp4  │
                        │   ├─ Playwright ────┼──┐     └────────────┘
                        │   ├─ VHS ───────────┼──┤
                        │   └─ ffmpeg ────────┼──┘  normalize + xfade chain
                        └─────────────────────┘
```

1. **`demo.yaml`** declares acts and clips in order. Each clip names its
   tool (`playwright` or `vhs`), its source file, and the mp4 it produces.
2. The orchestrator reads the YAML, dispatches each clip:
   - **Playwright** runs the `.spec.ts`, records `video.webm` per test,
     ffmpeg-converts (or concatenates) to a mp4 at the clip's `output:`.
   - **VHS** runs the `.tape`; the tape's `Output` directive writes
     directly to the matching mp4 path.
3. The orchestrator normalizes every per-clip mp4 to common dimensions /
   fps (cached under `output/_normalized/`), then stitches them via
   ffmpeg — either an `xfade` chain (when `defaults.transition.duration > 0`
   in `demo.yaml`) or the `concat` demuxer for hard cuts.

`.env` provides environment-specific values (URLs, widget selectors,
viewport sizes) that flow into Playwright (via `dotenv`), into VHS tapes
(via shell variable expansion at `Type`/`Enter` time), and into the
orchestrator's pre-flight checks (via `just` auto-loading `.env`).

## Tooling

| Tool | Purpose | Install |
|------|---------|---------|
| **[just](https://github.com/casey/just)** | Task runner (replaces Make) | `cargo install just` or distro pkg |
| **[Playwright](https://playwright.dev/)** | Browser automation + video capture | `npm install && npx playwright install chromium` |
| **[VHS](https://github.com/charmbracelet/vhs)** | Declarative terminal recording | `go install github.com/charmbracelet/vhs@latest` |
| **[ffmpeg](https://ffmpeg.org/)** | webm → mp4 conversion, clip normalization, xfade stitching, VHS runtime | `apt install ffmpeg` |
| **[ttyd](https://github.com/tsl0922/ttyd)** | VHS runtime dep | `apt install ttyd` |
| **PyYAML** | Orchestrator config parsing | `pip install -r requirements.txt` |
| **dotenv** | `.env` loading inside Playwright | `npm install` |

## First-time setup

```bash
cd demo

# 1. Install everything `just install` covers
just install

# 2. Install VHS separately (Go binary)
go install github.com/charmbracelet/vhs@latest

# 3. Copy .env.example to .env and adjust values
cp .env.example .env
$EDITOR .env

# 4. Run the orchestrator smoke test
just smoke         # validates demo.yaml parses + orchestrator imports

# 5. Verify the stack + endpoints
just check         # docker, AI status endpoint, all tools on PATH

# 6. First render
just all
```

Output lands in `output/demo.mp4`.

## Daily workflow

```bash
just                    # list all recipes
just all                # render every clip + stitch
just render             # render every clip, skip the ffmpeg stitch
just stitch             # rebuild final mp4 from existing per-clip mp4s
just only act2          # iterate on just act 2's clips
just clean              # wipe output/
just env                # dump resolved demo-related env vars (excludes secrets)
```

After a code change:

1. Update `demo.yaml` (new clips, new ordering, updated narration text).
2. Update the relevant `scripts/*.spec.ts` or `tapes/*.tape` if the
   UI/CLI surface drifted.
3. `just only <prefix>` to iterate fast, then `just all` for the final.

## First-render configuration TODOs

These exist because the skeleton can't know your environment. All are
managed through `.env` — `.env.example` is the canonical list. Resolve
each TODO once by editing `.env`; never edit `.spec.ts`/`.tape` files
just to change endpoints or selectors.

### TODO-1 — Widget selectors — **RESOLVED 2026-06-11**

Real widget DOM uses the `maw-` class prefix (no Shadow DOM, no
`data-testid` layer). Captured from the rendered landing page and pinned
as committed defaults in both `.env.example` and the `helpers.ts`
fallback chain:

| Variable | Selector |
|---|---|
| `WIDGET_FAB_SELECTOR` | `.maw-btn` |
| `WIDGET_PANEL_SELECTOR` | `.maw-panel` |
| `WIDGET_INPUT_SELECTOR` | `.maw-input` |
| `WIDGET_SEND_SELECTOR` | `.maw-submit` |
| `WIDGET_RESPONSE_SELECTOR` | `.maw-msg-bot` |
| `WIDGET_RESIZE_HANDLE_SELECTOR` | `.maw-resize` |
| `WIDGET_COLLAPSE_SELECTOR` | `.maw-collapse` |
| `WIDGET_CMD_POPUP_SELECTOR` | `.maw-cmd-popup` |
| `WIDGET_THINKING_SELECTOR` | `.maw-msg-thinking` |

Only revisit if `nginx/landingpage/js/malcolm-ai-widget.js` changes the
class naming convention. When you do override, always wrap the value in
double quotes (CSS combinators have spaces; stricter dotenv parsers may
treat unquoted mid-line `#` as a comment).

### TODO-2 — Langfuse auth — **one-time interactive setup**

Langfuse authenticates via SMART AD SSO; there's no headless path through
Active Directory. We work around this with Playwright's `storageState`:
authenticate once in a headed browser, save the session to disk, reuse it
on every subsequent render.

```bash
just auth-langfuse
```

This opens a headed Chromium pointed at `$LANGFUSE_URL`. Complete SSO sign-in
the same way you would in your regular browser. Playwright detects the
post-login URL and saves the session to `auth/langfuse.json` (gitignored).

The act-6 spec loads that file via `test.use({ storageState })`. If the
file is missing, the spec **skips itself** with a clear message rather than
failing — so `just all` still produces a `demo.mp4` (sans the Langfuse
clip) when auth hasn't been set up.

**Re-run `just auth-langfuse` when the session expires** (typically
days/weeks, depending on Langfuse + SMART AD policies).

**Other Langfuse config:**
- `LANGFUSE_URL` — Langfuse base URL.
- `LANGFUSE_PROJECT_PATH` — pinned to `/project/cmq8hnwyc00138507putktfrh/traces`
  (SMART-langfuse-org/malcolm-ai). Update if the project is recreated.
- `LANGFUSE_EMAIL` / `LANGFUSE_PASSWORD` — unused by the storageState flow;
  retained in `.env.example` for future local-account auth if needed.

### TODO-3 — `MALCOLM_URL` must be the container bridge IP

The upstream Malcolm image's OpenResty/OpenSSL-3.5 nginx-proxy emits a
TLS `unrecognized_name` alert when SNI is `localhost`, which both Brave
and headless Chrome treat as fatal. The docker userland-proxy patch did
**not** resolve this — it's a server-side OpenSSL bug, not a routing one.

Until the upstream image is rebuilt against OpenSSL <3.5, browse via the
nginx-proxy container's bridge IP. `.env` and `.env.example` already
default to:
```bash
MALCOLM_URL=https://172.18.0.25
```

If the container IP drifts (rare — docker bridge is stable across stack
restarts), capture the current one:
```bash
docker inspect 31smart_malcolm-nginx-proxy-1 \
  -f '{{(index .NetworkSettings.Networks "31smart_malcolm_default").IPAddress}}'
```

### TODO-4 — Ollama relay reachable — **AUTOMATED**

`just check` probes `http://$OLLAMA_RELAY/api/tags` and fails early with
the exact `socat` line to run. If the check fails:

```bash
socat TCP-LISTEN:11434,bind=172.17.0.1,reuseaddr,fork TCP:127.0.0.1:11434 &
```

The relay is documented in memory as fragile on rlyeh — see
`reference_ollama_socat_relay.md` if probes start succeeding only to fail
mid-render.

### TODO-5 — Bare-tool availability — **AUTOMATED**

`just install` apt-installs `bat`, `ripgrep`, `tree`, `ffmpeg`, and `ttyd`,
and symlinks `batcat → /usr/local/bin/bat` if Ubuntu's naming bites.
`just check` enforces all three are on PATH before render.

If you don't have apt (non-Debian host), install equivalents however your
package manager prefers; `bat`/`rg`/`tree` need to resolve as those exact
names because the VHS tapes hard-code them.

## Editing the demo content

**Add a new clip:**
1. Add a new spec or tape under `scripts/` or `tapes/`.
2. Add a clip entry under the relevant act in `demo.yaml`, matching the
   spec/tape path and naming the output mp4.
3. `just only <new-clip-id> --no-stitch` — render just the new clip.
4. Eyeball `output/<new-clip>.mp4`. Iterate.
5. `just all` once happy.

**Reorder acts:**
Reorder them in `demo.yaml`. The orchestrator preserves YAML order all
the way through the ffmpeg xfade chain.

**Change transitions globally:**
Edit `defaults.transition` in `demo.yaml`. `name:` accepts any ffmpeg
`xfade` transition (`fade`, `dissolve`, `wipeleft`, `slideleft`,
`circlecrop`, `pixelize`, etc. — see the ffmpeg xfade docs for the full
list). Set `duration: 0` or `name: none` for hard cuts (concat demuxer).

**Override a single boundary:**
Add a `transition:` field on the clip *before* the boundary you want to
change. The override defines the transition going OUT of that clip.
Example — hard cut after the cold open, dissolve from architecture into
the widget tour:

```yaml
acts:
  - id: act0
    clips:
      - id: act0-landing
        type: playwright
        # ...
        transition: { name: none }              # hard cut after act 0
  - id: act1
    clips:
      - id: act1-arch-overview
        type: vhs
        # ...
        transition: { name: dissolve, duration: 0.8 }   # slow dissolve
  - id: act2
    clips:
      - id: act2-1-widget-tour
        # ... no transition: → uses defaults.transition
```

The last clip in the YAML never has its `transition:` field read (nothing
follows). Mixed boundaries — some xfade, some hard cut — render in one
filter graph; if every boundary ends up being a hard cut, the stitcher
takes the fast no-re-encode concat-demuxer path automatically.

**Change dimensions / FPS:**
Edit `defaults.width`/`height`/`fps` in `demo.yaml` AND the matching
`DEMO_*` vars in `.env`. The YAML controls the final stitched output;
`.env` controls Playwright's recording viewport. VHS tapes hard-code
their own `Set Width/Height` — bump them too if you change resolution,
and remember to `rm -rf output/_normalized/` so the cached normalized
clips re-render at the new size.

## Why no voiceover yet

Out of scope for this iteration — Playwright + VHS + ffmpeg only. The
`narration:` field in `demo.yaml` is documentation today. When voiceover
lands later, a TTS step (ElevenLabs / OpenAI) can read those fields per
clip and render `.wav` files; the ffmpeg stitcher already has the timing
info from `ffprobe` durations, so mixing audio in is one more filter
graph extension.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `just check` says "AI status endpoint not 200" | Stack down OR `MALCOLM_URL` wrong | `docker compose up` OR adjust `.env` |
| Playwright spec times out finding the FAB | Widget selectors wrong | TODO-1 |
| `act6-langfuse` opens login page and stalls | No SSO + creds unset | TODO-2 |
| VHS tape produces video but file is empty | `ttyd` or `ffmpeg` missing | `just install-system` |
| `xfade` filter errors `Inputs must have same resolution` | A clip skipped normalization | `rm -rf output/_normalized/` and re-run `just stitch` |
| Final mp4 plays out of order | YAML clip order edited but `--skip-render` used | Re-run `just stitch` after re-saving YAML |
