import { describe, it, expect } from "vitest";
import { mapAltHotkeyToWorkspace } from "../src/components/shell/NavigationRail";
import { isDoubleEscapeTrigger } from "../src/components/shell/BottomTelemetryBar";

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
