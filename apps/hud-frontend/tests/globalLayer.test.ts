// apps/hud-frontend/tests/globalLayer.test.ts
import { describe, it, expect } from "vitest";
import { getMiniOrbTheme } from "../src/components/NolanMiniOrb";
import {
  parseSpotlightInput,
  filterSpotlightEntries,
} from "../src/components/SpotlightCommandBar";
import type { AgentCapability, AntigravityProject } from "../src/store/hudStore";

describe("Persistent Global Layer behavior", () => {
  it("selects cobalt, silver pulse, and reddish-orange Mini-Orb states", () => {
    expect(
      getMiniOrbTheme({
        isGated: false,
        isComputerUseActive: true,
        isHomelabWorking: false,
        isListening: false,
      }).core
    ).toBe("#FF4D1C");
    expect(
      getMiniOrbTheme({
        isGated: true,
        isComputerUseActive: false,
        isHomelabWorking: false,
        isListening: false,
      }).core
    ).toBe("#FF4D1C");
    expect(
      getMiniOrbTheme({
        isGated: false,
        isComputerUseActive: false,
        isHomelabWorking: true,
        isListening: false,
      }).core
    ).toBe("#E2E8F0");
    expect(
      getMiniOrbTheme({
        isGated: false,
        isComputerUseActive: false,
        isHomelabWorking: false,
        isListening: true,
      }).core
    ).toBe("#2563EB");
    expect(
      getMiniOrbTheme({
        isGated: false,
        isComputerUseActive: false,
        isHomelabWorking: false,
        isListening: false,
      }).core
    ).toBe("#00E5FF");
  });

  it("parses direct @agent A2A dispatch syntax in Spotlight", () => {
    expect(parseSpotlightInput("@homelab-qwen-35b audit telemetry broker")).toEqual({
      kind: "a2a",
      toAgent: "homelab-qwen-35b",
      message: "audit telemetry broker",
    });
    expect(parseSpotlightInput("switch repo apexis")).toEqual({
      kind: "command",
      text: "switch repo apexis",
    });
  });

  it("fuzzy-filters protocols, repos, A2A agents, and direct @agent dispatches", () => {
    const projects: AntigravityProject[] = [
      {
        id: "p1",
        name: "CustomJarvisConnector",
        path: "C:/repos/CustomJarvisConnector",
        branch: "feat/nolan-v3.1-spatial-hud",
        is_dirty: true,
        is_active: true,
        tech_stack: ["Next.js", "Tauri", "Python"],
        tech_stack_display: "Next.js · Tauri · Python",
        description: "N.O.L.A.N. spatial HUD",
        last_modified: "now",
        last_modified_ts: 1,
      },
      {
        id: "p2",
        name: "ApexisEngine",
        path: "C:/repos/ApexisEngine",
        branch: "main",
        is_dirty: false,
        is_active: false,
        tech_stack: ["Rust"],
        tech_stack_display: "Rust",
        description: "Core runtime",
        last_modified: "today",
        last_modified_ts: 2,
      },
    ];

    const capabilities: AgentCapability[] = [
      {
        agent_id: "homelab-qwen-35b",
        display_name: "HomeLab Qwen 35B",
        skills: ["code_audit", "telemetry"],
        cost_tier: "local_free",
        online: true,
        avg_latency_ms: 42,
      },
    ];

    const repoMatches = filterSpotlightEntries("apexis", projects, capabilities);
    expect(repoMatches.some((e) => e.kind === "repo" && e.label === "ApexisEngine")).toBe(true);

    const agentMatches = filterSpotlightEntries("@qwen", projects, capabilities);
    expect(agentMatches[0]).toMatchObject({
      kind: "agent",
      agentId: "homelab-qwen-35b",
    });

    const a2aMatches = filterSpotlightEntries(
      "@homelab-qwen-35b audit telemetry broker",
      projects,
      capabilities
    );
    expect(a2aMatches[0]).toMatchObject({
      kind: "a2a",
      toAgent: "homelab-qwen-35b",
      message: "audit telemetry broker",
    });

    const protocolMatches = filterSpotlightEntries("deep sprint", projects, capabilities);
    expect(protocolMatches.some((e) => e.kind === "protocol")).toBe(true);
  });
});
