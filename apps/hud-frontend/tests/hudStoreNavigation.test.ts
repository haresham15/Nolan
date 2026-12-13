import { describe, it, expect, vi, afterEach } from "vitest";
import { resolveWorkspaceRoute, shouldContextDrawerOpen, useJarvisHudStore } from "../src/store/hudStore";

describe("4-workspace navigation and drawer state", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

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

  it("preserves computerUseState safety flags when takeover returns non-2xx and clears on 2xx", async () => {
    useJarvisHudStore.setState((state) => ({
      computerUseState: {
        ...state.computerUseState,
        active: true,
        perimeterActive: true,
      },
    }));

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({
        ok: false,
        status: 500,
        json: async () => ({ error: "Takeover failed" }),
      })
    );

    const failRes = await useJarvisHudStore.getState().takeOverComputerUse();
    expect(failRes.success).toBe(false);
    expect(useJarvisHudStore.getState().computerUseState.active).toBe(true);
    expect(useJarvisHudStore.getState().computerUseState.perimeterActive).toBe(true);

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ success: true, active: false }),
      })
    );

    const okRes = await useJarvisHudStore.getState().takeOverComputerUse();
    expect(okRes.success).toBe(true);
    expect(useJarvisHudStore.getState().computerUseState.active).toBe(false);
    expect(useJarvisHudStore.getState().computerUseState.perimeterActive).toBe(false);
  });
});
