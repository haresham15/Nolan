---
name: davinci-ingest
description: Ingest Sony a6100 or iPhone ProRes 422 Log footage, dispatch Home Lab FFmpeg proxy encoding, and scaffold DaVinci Resolve 20 projects.
allowed_tools:
  - mcp__mcp-creative-media__dispatch_ffmpeg_proxy
  - mcp__mcp-creative-media__scaffold_davinci_project
  - mcp__mcp-creative-media__davinci_render_status
required_mcps:
  - mcp-creative-media
---

# DaVinci Resolve 20 Auto-Ingest & Proxy SOP

1. Queue Home Lab FFmpeg proxy generation via `mcp__mcp-creative-media__dispatch_ffmpeg_proxy`.
2. Scaffold the DaVinci Resolve 20 directory tree (`1.43:1_IMAX`, `9:16_REEL`, `16:9_MASTER`) via `mcp__mcp-creative-media__scaffold_davinci_project`.
3. Check active Resolve render queue with `mcp__mcp-creative-media__davinci_render_status` before starting heavy exports.
