---
id: OQ-007
title: Arkime identity-header trust boundary — should the agent keep asserting one static service identity, or propagate the requesting user?
status: open
raised-by: post-M4 trust-boundary review (2026-07-20)
raised-date: 2026-07-20
raised-during: post-execution review of `3f5e508b` (`fix(tools): Arkime needs a trusted identity HEADER, not Basic Auth`)
owner: null
decider: rcooley
blocks-issues: []
blocks-milestones: []
tags: [security, configuration, langgraph, audit, hitl, open-question]
resolved-date: null
resolution-decided-by: null
superseded-by: null
supersedes: null
---

# OQ-007: Arkime identity-header trust boundary — static service identity, or propagate the requesting user?

> **⚠️ RECORD-ONLY. No code was changed by this file.** The header mechanism shipped in `3f5e508b`
> is untouched and working. This file exists so the operator can decide **which identity the agent
> should assert**, and to make the follow-up named in `connections.py:85-88` a tracked planning item
> rather than a code comment. **The long-term fix described in §"The long-term fix" is NOT
> implemented, NOT scoped by the SOP's Phase-4 process, and NOT reviewed.**

## Evidence classes used below

This tree has repeatedly conflated evidence classes to its cost (see M4's completion criteria, which
separates *hermetic* from *live*). Three classes are kept distinct here:

- **VERIFIED-IN-PASS** — the file was opened at `aab879a5` during the authoring of this OQ and the
  cited line says what is claimed. All `file:line` anchors below are this class unless marked
  otherwise.
- **LIVE-VERIFIED (reported)** — an observation made against the running stack on rlyeh and recorded
  in a commit body. **Not re-run in this pass.** Marked inline.
- **INFERRED** — a design consequence that follows from the anchors but has not been built or tested.
  Marked inline. Nothing in the "long-term fix" section is better than INFERRED.

## The boundary

**Arkime does not use HTTP Basic Auth.** The viewer is configured to trust an identity **header**:

- `github.inl.gov:SMART/malcolm@aab879a5:arkime/etc/config.ini:L69` — `userNameHeader=x-forwarded-user`

In the browser path, Malcolm's nginx populates that header from the Basic-Auth user it just
authenticated. **The AI agent is not on that path.** It talks to `https://arkime:8005` directly
(`connections.py:64`), bypassing nginx entirely, so as of `3f5e508b` it sends the header itself:

- `github.inl.gov:SMART/malcolm@aab879a5:api/project/ai/connections.py:L89-L92` —
  `ARKIME_FORWARDED_USER` read from env; `ARKIME_HEADERS = {"X-Forwarded-User": ARKIME_FORWARDED_USER}`
  when set, `{}` otherwise.
- `github.inl.gov:SMART/malcolm@aab879a5:api/project/ai/agent/tools.py` — imported at `:L90` and
  passed as `headers=ARKIME_HEADERS` at **five** request callsites: `:L434`, `:L452`, `:L474`,
  `:L567`, `:L589`. *(Correction to the framing this OQ was raised from, which said six: `grep`
  returns six hits, but one is the import. Five calls actually carry the header.)*
- `github.inl.gov:SMART/malcolm@aab879a5:api/project/ai/connections.py:L96` — `ARKIME_AUTH` is
  retained but inert (its env vars are not Malcolm variables and are never set).

**LIVE-VERIFIED (reported, `3f5e508b` commit body, rlyeh, 2026-07-20; not re-run here):** in the api
container, no header → `HTTP 401`; `X-Forwarded-User: <user>` → `HTTP 200` with session data.

**The boundary itself:** Arkime trusts this header **unconditionally**. The value **asserts** an
identity; it does not **prove** one. Anything that can reach `arkime:8005` on the Docker network can
name any Arkime user and be believed.

### Consequences, stated plainly

1. **The AI service identity can act as any Arkime user** — including one holding more privilege
   than the human who actually asked. There is no check that the asserted user is the requester, and
   no check that the requester's own privileges are a superset of the asserted user's.
2. **Arkime-side forensics cannot attribute agent actions to a human.** Every agent-initiated call
   arrives under one static identity, so Arkime's own audit log records *that* something happened,
   not *who caused it*. Malcolm's in-graph audit trail does not close this gap either: `AuditEntry`
   (`api/project/ai/agent/state.py:L53-L60`) carries `tool_name`, `params`, `result_summary`,
   `timestamp`, `thread_id` and `user_decision_for_destructive_tools` — **no user field**. The
   legacy `audit.log(..., user=user_id, ...)` call at `routes.py:L966` does carry a user, but only
   on `/execute`.
3. **This is not a new class of risk for Malcolm.** It is the same trusted-network assumption nginx
   already relies on — the header is only meaningful because the Docker network is assumed
   non-hostile. What changed is **reachability, not the trust model**.
4. **But it became newly reachable on 2026-07-20.** Before M4, `tool_executor` could not dispatch
   anything (see `M4-async-tool-execution/iteration-1-async-tool-dispatch.md`), so **nothing had
   ever actually called Arkime**. The header path is live for the first time.
5. **The current dev-stack default names a human's account.**
   `github.inl.gov:SMART/malcolm@aab879a5:docker-compose.override.yml:L42` —
   `ARKIME_FORWARDED_USER=${ARKIME_FORWARDED_USER:-rcooley}`. Every agent action in the dev stack is
   therefore attributed to `rcooley` in Arkime regardless of who asked, and the agent inherits
   whatever privileges that account holds. **A dedicated, least-privileged service account is the
   recommended immediate posture** — it does not fix attribution, but it bounds blast radius and
   stops agent activity from being indistinguishable from a human's own session.

### Relationship to M4's most transferable lesson

M4's *Plan defects surfaced during execution* §5 records that its blast-radius analysis was
one-directional — it asked what was **broken** while dispatch was inert, never what became newly
**dangerous** once dispatch worked — and concludes: *"Any milestone that makes a previously-inert
destructive path live should carry a 'what becomes dangerous' analysis beside its 'what is broken'
analysis."*

**This OQ is the second finding of that exact class**, after `b38e4f35`'s unconstrained-`"*"`
export. Both were invisible before M4 for the same reason and became real on the same day. That
strengthens §5's recommendation from a retrospective observation to a repeated pattern.

## The long-term fix (NOT DONE)

**Propagate the requesting user's identity instead of one static service identity**, so Arkime's own
audit reflects who actually asked. Named as a FOLLOW-UP in-code at
`github.inl.gov:SMART/malcolm@aab879a5:api/project/ai/connections.py:L85-L88`.

### What exists today (VERIFIED-IN-PASS)

- **The Flask layer resolves a user — but only on two of four endpoints.**
  `routes.py:L935` (`/execute`) and `routes.py:L1287` (`/confirm`) both do
  `request.authorization.username if request.authorization else "anonymous"/"unknown"`.
  **`grep -n "request.authorization" api/project/ai/routes.py` returns exactly these two lines.**
  `/ask` (`routes.py:L239`) and `/workflow` (`routes.py:L619`) resolve **no** user at all.
  ⚠️ **This corrects the premise this OQ was raised from** ("`routes.py` already resolves a
  `user_id` per request"). It does so per *request* only on the two endpoints that already needed it
  for rate-limiting and HITL attribution. The other two — including `/ask`, the primary surface —
  would need new resolution, which makes the fix materially larger than "thread an existing value".
- **`AgentState` has no identity field.** `api/project/ai/agent/state.py:L275` onward declares
  `messages`, `workflow_ctx`, `pending_confirmation`, `safety_mode`, `audit_trail`, `investigation`,
  `routing_attempts`, `paged_handle`. No user, no principal, no request context.
- **The `InjectedState` / `InjectedToolCallId` carrier machinery is already composed into both
  middleware layers** — `agent/middleware/audit.py:L709-L710` and `:L741-L742` (sync and async
  wrappers), `agent/middleware/pagination.py:L298-L299` and `:L310-L311`, schema composition at
  `agent/middleware/_schema.py:L157-L161`. So the wrapper stack can already receive state at call
  time.
- **…but no tool consumes it.** `agent/tools.py:L66` states: *"State-injection: none of the 19 tools
  needs `InjectedState` today."*
- **`ARKIME_HEADERS` is a module-level constant evaluated at import time**
  (`connections.py:L89-L92`). A per-request identity cannot be expressed by it as written.

### Why the design is INFERRED, not settled

The plausible carriers are `AgentState` (add an identity field, populate at graph entry, read via
the existing `InjectedState` injection at the tool layer) and/or the `RunnableConfig` already
threaded to `_tool_executor` (`agent/graph.py:L321`) and on to `bound.ainvoke(envelope,
config=config)` (`:L551`). **Both are unproven.** Specifically unresolved:

- Whether identity belongs in `AgentState` (checkpointed, and therefore **persisted into
  `malcolm_ai_checkpoints-*`** and replayed on resume) or in `RunnableConfig` (per-invocation, not
  checkpointed). These have different security properties and the checkpoint case has a data-
  retention consequence that has not been assessed.
- **The HITL resume path is the hard case.** `/confirm` (`routes.py:L1287`) resolves the *approver*,
  who need not be the *asker*. Arkime can be told only one name. Which one is correct — and whether
  both belong in `AuditEntry` — is a policy question, not an implementation detail.
- **MCP clients carry no HTTP request context at all.** The two MCP graph drivers
  (`api/project/ai/mcp/malcolm_server.py:L218` and `:L606`) have no Flask request to resolve a user
  from. Any identity-propagation design must say what an MCP-originated call asserts. This is the
  same asymmetry M4's callsite census missed, and it must not be missed twice.
- Whether `AuditEntry` gains a user field in the same change (it currently cannot record one), and
  what that does to the telemetry drain's projection — the sync/async twins deliberately share one
  `AuditEntry`-shaping body (`audit.py:L571`) precisely so the shape cannot drift.

### Rough size (ESTIMATE ONLY — not SOP-decomposed, not reviewed)

Stated in this tree's units so it can be lifted into an iteration file if the operator picks
Option C. **These are first-pass estimates with no review pass behind them.**

| Sketch issue | Effort | Notes |
|---|---|---|
| Resolve a requester identity at **all four** Flask endpoints + decide the MCP answer | M (5–6h) | `/ask` and `/workflow` have none today; MCP has no request context |
| Add an identity field to `AgentState` (or `RunnableConfig`) + decide the checkpoint-persistence question | M (5–6h) | Blocked by the design decision above; touches `malcolm_ai_checkpoints-*` retention if state-borne |
| Thread identity to the tool layer via the existing `InjectedState` machinery | M (5–6h) | Machinery exists; no tool consumes it yet — this is the first consumer |
| Make Arkime headers per-call rather than a module constant | S (3–4h) | `connections.py:L89-L92` + the five `tools.py` callsites |
| Decide + implement the HITL approver-vs-asker policy; extend `AuditEntry` if chosen | M (5–6h) | Policy question first, code second |
| Acceptance gate through the compiled graph + live Phase-3 run | M (5–6h) | Must assert the header value reaching Arkime, not just the field reaching the tool |

**≈2.5–4d.** The spread is real: the design decision at the top collapses or inflates everything
below it.

**Dependencies:** M4 (executed) — the tool layer must be able to dispatch before threading anything
to it is meaningful. No other milestone blocks this. **Nothing blocks on it**; it is an improvement
to attribution, not a repair of a broken path.

**Verification note, learned from M4:** a hermetic test that asserts an identity field arrives at the
tool would be exactly the blind spot in
`[[feedback_hermetic_test_blind_spots]]` species 1 — *a seam always injected under test is never
tested*. The gate has to observe the header **Arkime actually receives**, which means a live run.

## Options (not decided)

| # | Option | Effect |
|---|---|---|
| A | **Do nothing.** Keep `ARKIME_FORWARDED_USER=rcooley`. | Zero cost. Agent acts as a human's account with that account's privileges; Arkime forensics cannot separate agent from human activity. Weakest posture. |
| B | **Dedicated least-privileged Arkime service account** (e.g. `malcolm-ai`) as the shipped default. | Cheap — a config change plus an Arkime account. Bounds privilege and makes agent activity *distinguishable* from human activity in Arkime's log. **Does not** restore per-human attribution. **Strictly dominates A**; no reason to prefer A over it. |
| C | **B, then propagate the requesting user** (the fix above). | Restores per-human attribution end-to-end. ≈2.5–4d, one unresolved design decision, one unresolved policy decision (HITL approver vs asker), and one unanswered question (MCP identity). |
| D | **Route agent traffic through nginx** so the existing browser trust path populates the header. | Superficially attractive — reuses Malcolm's own mechanism instead of adding one. Requires the agent to hold per-user credentials to authenticate *as* the user, which is a larger and worse problem than the one being solved. Not recommended, recorded so it is not re-proposed. |
| E | **Make Arkime verify rather than trust.** | Out of scope for this fork — an upstream Arkime change, and it would break Malcolm's own nginx path. Recorded for completeness. |

**Recommendation for the operator's consideration: adopt B now, decide C separately.** B is a
config change with no design risk and removes the "agent acts as a named human with that human's
privileges" property immediately. C is real work gated on a design decision that has not been made
and should not be made inside this file.

## Impact if left open

**Bounded, and it is an attribution gap rather than an access-control hole — provided the trusted-
network assumption holds.** The Arkime viewer is not reachable from outside the Docker network in
the shipped topology, so the header cannot be forged by an external party without first obtaining
network access, at which point this is not the weakest link.

The live cost while open:

- Arkime-side forensics cannot answer "which analyst caused this export?" for agent-initiated
  actions. Malcolm's own `AuditEntry` cannot answer it either — no user field.
- With the current default, the agent holds a human's privileges rather than a bounded set.
- The HITL gate still works: destructive tools are still gated by `interrupt_before=["tool_executor"]`
  and `/confirm` still records `user_decision_for_destructive_tools` and the approving operator in
  its `result_summary` (`routes.py:L1337`). **A human still approves; only Arkime's view of who that
  human was is lost.** That is what keeps this bounded rather than urgent.

## Investigation log

- **2026-07-20** — Raised. All anchors above opened at `aab879a5` in the same pass. Three claims in
  the framing this OQ was raised from were corrected against the files: six Arkime callsites → **five**
  (the sixth hit is the import); "`routes.py` already resolves a `user_id` per request" → **two of
  four endpoints only**, and not `/ask`; and the implicit assumption that the identity could simply
  be threaded → **`AgentState` has no identity field and no tool consumes `InjectedState` today**.
  The live 401-vs-200 result is carried forward from `3f5e508b`'s commit body and was **not re-run**.
</content>
</invoke>
