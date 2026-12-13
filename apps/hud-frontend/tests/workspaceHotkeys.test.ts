import { describe, it, expect, vi, afterEach } from "vitest";
import { mapAltHotkeyToWorkspace } from "../src/components/shell/NavigationRail";
import { isDoubleEscapeTrigger } from "../src/components/shell/BottomTelemetryBar";
import { useNolanHudStore } from "../src/store/hudStore";

describe("Workspace Alt+1..4 hotkeys", () => {
  it("maps Alt+1 through Alt+4 to Mission, Work, Fleet, System", () => {
    expect(mapAltHotkeyToWorkspace("1", true)).toBe("mission");
    expect(mapAltHotkeyToWorkspace("2", true)).toBe("work");
    expect(mapAltHotkeyToWorkspace("3", true)).toBe("fleet");
    expect(mapAltHotkeyToWorkspace("4", true)).toBe("system");
    expect(mapAltHotkeyToWorkspace("1", false)).toBeNull();
  });
});

describe("Emergency abort double-Esc helper", () => {
  it("triggers only when two Escape presses occur within 350ms", () => {
    expect(isDoubleEscapeTrigger(null, 1000)).toBe(false);
    expect(isDoubleEscapeTrigger(1000, 1200)).toBe(true);
    expect(isDoubleEscapeTrigger(1000, 1349)).toBe(true);
    expect(isDoubleEscapeTrigger(1000, 1350)).toBe(false);
    expect(isDoubleEscapeTrigger(1000, 1600)).toBe(false);
  });
});

describe("BottomTelemetryBar shared voice-capture toggle", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    useNolanHudStore.setState({
      voiceState: "idle",
      voiceCaptureActive: false,
      pendingVoiceToggle: false,
      activeWorkspace: "mission",
    });
  });

  it("dispatches nolan:voice-toggle, routes to mission/orb, and toggles voiceState", () => {
    const dispatchEvent = vi.fn();
    const invoke = vi.fn().mockResolvedValue(undefined);
    class MockCustomEvent {
      type: string;
      detail: unknown;
      constructor(type: string, init?: { detail?: unknown }) {
        this.type = type;
        this.detail = init?.detail;
      }
    }

    vi.stubGlobal("CustomEvent", MockCustomEvent);
    vi.stubGlobal("window", {
      dispatchEvent,
      __TAURI__: { core: { invoke } },
    });

    useNolanHudStore.getState().setActiveWorkspace("work", "repos");
    useNolanHudStore.getState().requestVoiceToggle();

    const afterStart = useNolanHudStore.getState();
    expect(afterStart.voiceState).toBe("listening");
    expect(afterStart.voiceCaptureActive).toBe(true);
    expect(afterStart.pendingVoiceToggle).toBe(true);
    expect(afterStart.activeWorkspace).toBe("mission");
    expect(afterStart.workspaceSubTabs.mission).toBe("orb");
    expect(dispatchEvent).toHaveBeenCalledTimes(1);
    expect(dispatchEvent.mock.calls[0][0]).toMatchObject({
      type: "nolan:voice-toggle",
      detail: { active: true },
    });
    expect(invoke).toHaveBeenCalledWith("trigger_push_to_talk");

    useNolanHudStore.getState().requestVoiceToggle();

    const afterStop = useNolanHudStore.getState();
    expect(afterStop.voiceState).toBe("idle");
    expect(afterStop.voiceCaptureActive).toBe(false);
    expect(dispatchEvent).toHaveBeenCalledTimes(2);
    expect(dispatchEvent.mock.calls[1][0]).toMatchObject({
      type: "nolan:voice-toggle",
      detail: { active: false },
    });
  });

  it("updates voiceState and voiceCaptureActive without invoking trigger_push_to_talk when emitTauri is false", () => {
    const dispatchEvent = vi.fn();
    const invoke = vi.fn().mockResolvedValue(undefined);
    class MockCustomEvent {
      type: string;
      detail: unknown;
      constructor(type: string, init?: { detail?: unknown }) {
        this.type = type;
        this.detail = init?.detail;
      }
    }

    vi.stubGlobal("CustomEvent", MockCustomEvent);
    vi.stubGlobal("window", {
      dispatchEvent,
      __TAURI__: { core: { invoke } },
    });

    useNolanHudStore.getState().requestVoiceToggle({ emitTauri: false });

    const afterStart = useNolanHudStore.getState();
    expect(afterStart.voiceState).toBe("listening");
    expect(afterStart.voiceCaptureActive).toBe(true);
    expect(afterStart.pendingVoiceToggle).toBe(true);
    expect(invoke).not.toHaveBeenCalled();

    useNolanHudStore.getState().requestVoiceToggle({ emitTauri: false });

    const afterStop = useNolanHudStore.getState();
    expect(afterStop.voiceState).toBe("idle");
    expect(afterStop.voiceCaptureActive).toBe(false);
    expect(invoke).not.toHaveBeenCalled();
  });
});
