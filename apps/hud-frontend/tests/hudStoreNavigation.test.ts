import { describe, it, expect } from "vitest";
import { resolveWorkspaceRoute, shouldContextDrawerOpen } from "../src/store/hudStore";

describe("4-workspace navigation and drawer state", () => {
  it("maps all 12 legacy v2.1 routes into 4 workspaces with sub-tabs", () => {
    expect(resolveWorkspaceRoute("orb")).toEqual({ workspace: "mission", subTab: "orb" });
    expect(resolveWorkspaceRoute("projects")).toEqual({ workspace: "work", subTab: "repos" });
    expect(resolveWorkspaceRoute("runs")).toEqual({ workspace: "fleet", subTab: "runs" });
    expect(resolveWorkspaceRoute("settings")).toEqual({ workspace: "system", subTab: "settings" });
    expect(resolveWorkspaceRoute("fleet")).toEqual({ workspace: "fleet" });
  });

  it("opens context drawer only when gates, active computer use, or A2A escalations exist", () => {
    expect(shouldContextDrawerOpen({ pendingGates: [], computerUseActive: false, escalations: [] })).toBe(false);
    expect(shouldContextDrawerOpen({ pendingGates: [{ gate_id: "g1" }], computerUseActive: false, escalations: [] })).toBe(true);
    expect(shouldContextDrawerOpen({ pendingGates: [], computerUseActive: true, escalations: [] })).toBe(true);
    expect(shouldContextDrawerOpen({ pendingGates: [], computerUseActive: false, escalations: [{ msg_id: "a1" }] })).toBe(true);
  });
});
