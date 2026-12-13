---
name: github-pr-triage
description: Inspect a GitHub repository, pull request, or failing CI issue, check local git status, and draft an actionable engineering fix plan.
allowed_tools:
  - mcp__mcp-devtools__git_status
  - mcp__mcp-antigravity__gemini_argon_plan
  - mcp__github__list_issues
  - mcp__github__get_pull_request
required_mcps:
  - github
---

# GitHub PR & Issue Triage SOP

1. Gather local repository state via `mcp__mcp-devtools__git_status`.
2. Inspect open issues or PR metadata and compress diffs using Hydrogen AST slicing before reasoning.
3. Draft a concise, prioritized fix plan with concrete file paths and test verification commands.
4. Never push or open a PR without pausing at a Tier-1+ HITL confirmation gate.
