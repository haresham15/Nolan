---
name: syntinuum-outreach
description: Discover, score, and stage personalized Season 3 guest outreach drafts for the Syntinuum podcast using the Home Lab Qwen worker.
allowed_tools:
  - mcp__mcp-creative-media__syntinuum_guest_outreach
  - mcp__mcp-tempo__upsert_task
required_mcps:
  - mcp-creative-media
  - mcp-tempo
---

# Syntinuum Podcast Guest Outreach SOP

1. Run `mcp__mcp-creative-media__syntinuum_guest_outreach` targeting Season 3 themes and candidate count.
2. Rank candidates by relevance against recent episode topics and audience metrics.
3. Stage outreach drafts strictly as Tier-1 drafts; NEVER send external emails or DMs without explicit Tier-2 HITL approval.
4. Optionally sync follow-up review reminders to Tempo via `mcp__mcp-tempo__upsert_task`.
