# Malcolm AI Integration — Onboarding & State Audit (2026-05-08)

This document is two things stitched together:

1. **Onboarding** — what was added to this fork, where it lives, how to read it.
2. **Audit** — feature-by-feature comparison between the planning documents (`AI_BRANCH_OVERVIEW.md`, `malcolm-ai-integration.md`) and the code that actually exists, plus a catalog of code features that the planning docs never mentioned.

---

## Part 1 — Onboarding

### Branch state — 3 AI-related commits on top of upstream

| Commit | Date | What it did |
|---|---|---|
| `a4a1f569` — *attempting to merge in AI feature code* | 2026-05-01 | Bulk landing of 95 new files (~9,000 LOC) across `api/project/ai/`, `nginx/landingpage/js/malcolm-ai-widget.js`, `docker-compose.yml`/`override.yml` additions |
| `189d95da` — *Fixed widget visibility and ollama issues* | 2026-05-03 | Tweaks to `docker-compose.yml` and the dashboards rewrite nginx conf |
| `d559f28e` — *added pyyaml as a dependency* | 2026-05-04 | One-line `docker-compose.override.yml` fix |

These sit on top of upstream `0a7cf963` (Fix image links). Everything before that is upstream Malcolm and unrelated to AI.

### What was added

**Two consumer-facing surfaces, one engine.**

1. **Analyst widget** (`nginx/landingpage/js/malcolm-ai-widget.js`, 906 lines) — floating chat injected into every Malcolm page via nginx `sub_filter`. Talks to Flask routes at `/mapi/ai/v1/{ask,workflow,status,commands}`.
2. **MCP servers** (`api/project/ai/mcp/`) — `malcolm_server.py` (AI orchestrator) and `malcolm_api_server.py` (wraps `/mapi/`). External agents (Claude/Cursor/etc.) connect here.

**Engine (`api/project/ai/`)**
- `agent/` — hand-rolled agent loop (`loop.py`, ~419 lines), tool registry, YAML workflows. **No LangChain** — they tested it and rejected it (phi4 doesn't speak Ollama tool-calling, llama3.1:8b can't chain reliably).
- `llm/` — provider-agnostic via Mozilla `any-llm` SDK; `safety.py` is the SafetyGate that picks tools.
- `config/` — heavily YAML-driven, glob-discovered: 20+ model cards, 5 slash commands, 5 workflows, 61 dashboards, per-adapter prompt few-shots, single tool manifest.
- `enrichment.py`, `field_mappings.py`, `context.py` — deterministic Python (regex artifact extraction, ECS↔Arkime translation, filter merging) so the LLM only handles language, never facts.
- `routes.py` — Flask bridge for the widget.
- `tests/benchmark_models.py` + `results.jsonl` — 14-query routing benchmark across 19 models.

**Infra wiring**
- New `ollama` service in `docker-compose.yml` (16G memory cap, `ollama-models` volume).
- `docker-compose.override.yml` is dev-mode: bind-mounts `api/project/` for hot reload, pip-installs `any-llm-sdk[ollama] mcp pyyaml` on container start, sets `AI_ENABLED=true`, `OLLAMA_URL=http://172.19.0.1:11434`.
- nginx gets `nginx_ai_widget_injection.conf` to inject the widget JS into HTML pages.

### Two documents to read

Both live in `docs/ai-integration/` (and `malcolm-ai-integration.md` is also duplicated at the repo root — same 513 lines):

- **`AI_BRANCH_OVERVIEW.md`** — *what is built*. Architecture diagram, directory map, current behavior of SafetyGate (single vs two-step modes), the 7 UI tools, 5 commands, 5 workflows, design principles, and a candid "What's NOT here / Known issues" list.
- **`malcolm-ai-integration.md`** — *the original research/plan from March 2026*. Model strategy (Foundation-Sec-8B-Reasoning + Llama 3.1 8B / Phi-4 14B dual-model), why `any-llm` over LiteLLM (LiteLLM supply-chain attack, March 2026), MCP security concerns, and a phased roadmap (Phase 0 infra → Phase 3 detection-engineering).

### Headline divergences from the plan

| Plan said | Code does |
|---|---|
| Llama 3.1 8B / Phi-4 14B / Foundation-Sec-8B-Reasoning as defaults | Default is **llama3.2:3b** (`AI_DEFAULT_MODEL=llama-3_2-3b`) — picked for routing accuracy on the 14-query bench at low resource cost |
| LangGraph + `langchain-mcp-adapters` orchestrator | **Hand-rolled** agent loop in `agent/loop.py`; LangChain explicitly rejected |
| Build Arkime + Malcolm-API MCP sidecars | Only `malcolm_server.py` and `malcolm_api_server.py` exist; Arkime/OpenSearch/NetBox use **direct HTTP** from `agent/tools.py` |
| `any-llm-gateway` container | No gateway container — code uses the `any-llm` SDK directly |
| Three-step safety/routing/params split | Built **single mode + two-step mode**; three-step is deferred |
| Investigation IR / persistent investigations (Phase 2) | Not present — stateless API, widget scrapes context from URL |
| RAG over field docs | `rag.py` exists (247 lines); wiring depth audited below |

### Suggested first reads

1. `docs/ai-integration/AI_BRANCH_OVERVIEW.md` — current state of truth
2. `api/project/ai/config/tools/manifest.yml` — the 7-tool vocabulary everything routes through
3. `api/project/ai/agent/loop.py` + `llm/safety.py` — how a request actually flows
4. `docker-compose.override.yml` — how to run it locally
5. `docs/ai-integration/malcolm-ai-integration.md` — the "why" and the roadmap (aspirational, not as-built)

---

## Part 2 — Feature-by-Feature Audit

*Sections below are populated by deeper investigation of each subsystem. Each entry follows: **Plan said** → **Code shows** → **Gap / status**.*

