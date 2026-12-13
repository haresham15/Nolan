---
name: portfolio-sentinel
description: Tier-0 read-only portfolio drift, tax-loss harvesting, and volatility fuse briefing for Tuesday governance and Friday risk checks.
allowed_tools:
  - mcp__mcp-workspace__list_calendar_events
  - mcp__mcp-tempo__upsert_task
required_mcps:
  - mcp-workspace
---

# Portfolio & Risk Sentinel SOP (Strict Tier-0 Read-Only)

1. Compute allocation drift, tax-loss harvesting candidates, and volatility checks strictly as read-only analysis.
2. Summarize findings in a 30-second briefing suitable for Gemini Live narration.
3. HARD GUARDRAIL: Never place, modify, or cancel financial orders autonomously; order execution is permanently locked behind Tier-3 2FA / explicit human approval.
