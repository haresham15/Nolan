---
name: dia-page-audit
description: Inspect an active Dia browser webpage, pricing table, dashboard, or article and highlight key elements with amber overlays.
allowed_tools:
  - native__dia_extract_dom
  - native__hud_highlight_selector
  - native__hud_set_orb_mood
required_mcps: []
---

# Dia Page Audit SOP

1. Set the Nolan orb mood to `INSPECTING_PAGE` so the concentric cyan-amber scan ring activates.
2. Call `native__dia_extract_dom` to retrieve the PII-redacted accessibility/DOM outline and JPEG viewport screenshot.
3. Identify the top 3-5 `data-nolan-id` elements answering the user's question (e.g., pricing tiers, key metrics, primary CTAs).
4. Call `native__hud_highlight_selector` with the target `data-nolan-id` list and concise labels.
5. Return a compressed, structured summary suitable for concise vocal narration (<45 seconds).
