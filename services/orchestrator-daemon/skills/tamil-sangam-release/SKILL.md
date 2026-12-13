---
name: tamil-sangam-release
description: Prepare OSU Tamil Sangam website link updates, event archiving boilerplate, and release verification checks.
allowed_tools:
  - mcp__mcp-devtools__git_status
  - mcp__mcp-tempo__upsert_task
required_mcps:
  - mcp-devtools
---

# OSU Tamil Sangam Release SOP

1. Check repository working tree state via `mcp__mcp-devtools__git_status`.
2. Draft `/links` updates or past-event archive entries cleanly without altering unrelated site sections.
3. Pause at Tier-2 HITL gate before pushing to remote or publishing live event announcements.
