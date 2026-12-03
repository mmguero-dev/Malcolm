import { test } from '@playwright/test'
import { openWidget, ask, pause } from './helpers'

// Demo Act 2.2 — natural language /ask → auto-navigate.
// Headline: LLM picks the route, Python builds the URL.
//
// The small model (Llama 3.1 8B) is non-deterministic across runs — the
// same query may route to arkime:open one run and opensearch_dashboards:open
// the next. Both are auto-navigating routes; both demo the same concept.
// We assert only on the auto-nav happening, not on the destination.

// Empirically tested 3× → routes consistently to opensearch_dashboards:open
// on this stack with the default ollama-llama-3_1-8b. Stronger semantics
// than "open arkime" — SOC analyst would actually type this — and a
// security-themed destination dashboard works better visually for a demo.
const QUERY = 'lateral movement detections'

test('act 2.2 — natural language → auto-navigate', async ({ page }) => {
  await openWidget(page)
  await pause(page, 600)

  await ask(page, QUERY)

  // Wait for the widget's setTimeout-based navigation to fire. The URL
  // moves off the landing page to whichever surface the LLM chose.
  // If the LLM happens to classify as `unknown` (occasional 8B-model flake),
  // no auto-nav fires and the test fails — informative as that surfaces
  // model determinism issues rather than masking them.
  await page.waitForURL(/\/(arkime|dashboards)\//, { timeout: 20_000 })
  await pause(page, 3000)
})

test('act 2.2b — surface-aware vague query', async ({ page }) => {
  // Same vague query routes differently on different dashboards because
  // additional_kwargs.current_context.surface is threaded into the prompt.
  await page.goto('/dashboards/app/discover')
  await page.waitForLoadState('networkidle')
  await pause(page, 1500)
  await openWidget(page)
  await ask(page, "what's going on")

  // Hold on the response — viewer reads the routed dashboard.
  await pause(page, 4000)
})
