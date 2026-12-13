---
name: commute-quiz
description: Run an interactive spoken Canvas LMS & OSU digital pathology commute quiz over Gemini Live or Siri/Twilio.
allowed_tools:
  - mcp__mcp-academic-split__list_active_courses
  - mcp__mcp-academic-split__list_upcoming_assignments
  - mcp__mcp-tempo__upsert_task
required_mcps:
  - mcp-academic-split
---

# Academic Commute Quiz SOP

1. Fetch active courses and upcoming assignments via `mcp__mcp-academic-split__list_active_courses` and `list_upcoming_assignments`.
2. Ask one focused verbal concept question at a time, give crisp feedback, and record weak areas as follow-up study blocks in Tempo (`mcp__mcp-tempo__upsert_task`).
