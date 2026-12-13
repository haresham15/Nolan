"use client";

import React, { useEffect } from "react";
import { useNolanHudStore, WorkspaceId } from "@/store/hudStore";
import {
  Sparkles,
  FolderGit2,
  Cpu,
  Shield,
  PanelLeftClose,
  PanelLeftOpen,
} from "lucide-react";

const ALT_HOTKEY_MAP: Record<string, WorkspaceId> = {
  "1": "mission",
  "2": "work",
  "3": "fleet",
  "4": "system",
};

/**
 * Maps Alt+1..Alt+4 key presses to the corresponding 4-workspace ID.
 */
export function mapAltHotkeyToWorkspace(key: string, altKey: boolean): WorkspaceId | null {
  if (!altKey) return null;
  return ALT_HOTKEY_MAP[key] ?? null;
}

type AlertTone = "ember" | "telemetry" | null;

interface WorkspaceNavItem {
  id: WorkspaceId;
  label: string;
  shortcut: string;
  icon: React.ElementType;
}

const WORKSPACE_ITEMS: WorkspaceNavItem[] = [
  { id: "mission", label: "Mission", shortcut: "Alt+1", icon: Sparkles },
  { id: "work", label: "Work", shortcut: "Alt+2", icon: FolderGit2 },
  { id: "fleet", label: "Fleet", shortcut: "Alt+3", icon: Cpu },
  { id: "system", label: "System", shortcut: "Alt+4", icon: Shield },
];

export function NavigationRail() {
  const activeWorkspace = useNolanHudStore((s) => s.activeWorkspace);
  const setActiveWorkspace = useNolanHudStore((s) => s.setActiveWorkspace);
  const sidebarOpen = useNolanHudStore((s) => s.sidebarOpen);
  const toggleSidebar = useNolanHudStore((s) => s.toggleSidebar);
  const commandState = useNolanHudStore((s) => s.commandState);
  const pendingGatesLength = useNolanHudStore((s) => s.pendingGates.length);
  const escalationsLength = useNolanHudStore((s) => s.a2aEscalations.length);
  const activeLiveJobs = useNolanHudStore(
    (s) => s.liveJobs.filter((j) => j.status === "RUNNING" || j.status === "WAITING_APPROVAL").length
  );
  const activeNeonWorkers = useNolanHudStore(
    (s) => s.neonWorkers.filter((w) => w.status !== "COMPLETED" && w.status !== "FAILED").length
  );
  const computerUseActive = useNolanHudStore((s) => s.computerUseState.active);
  const orbMood = useNolanHudStore((s) => s.orbMood);
  const circuitOpen = useNolanHudStore((s) => Boolean(s.homelabStatus?.circuit_open));

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") {
        e.preventDefault();
        toggleSidebar();
        return;
      }

      if (e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
        const targetWorkspace = mapAltHotkeyToWorkspace(e.key, e.altKey);
        if (targetWorkspace) {
          e.preventDefault();
          setActiveWorkspace(targetWorkspace);
        }
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [toggleSidebar, setActiveWorkspace]);

  const getAlertTone = (id: WorkspaceId): AlertTone => {
    if (id === "mission") {
      if (orbMood === "APPROVAL_REQUIRED" || computerUseActive) return "ember";
      if (commandState === "executing" || commandState === "planning" || commandState === "classifying") {
        return "telemetry";
      }
      return null;
    }
    if (id === "fleet") {
      if (pendingGatesLength > 0 || escalationsLength > 0) return "ember";
      if (activeLiveJobs > 0 || activeNeonWorkers > 0) return "telemetry";
      return null;
    }
    if (id === "system") {
      return circuitOpen ? "ember" : null;
    }
    return null;
  };

  return (
    <aside
      aria-label="Workspace navigation rail"
      className={`h-full bg-[#0D1117]/90 border-r border-white/10 flex flex-col justify-between transition-[width,padding] duration-200 motion-reduce:transition-none select-none shrink-0 z-20 ${
        sidebarOpen ? "w-48 p-3" : "w-14 p-2"
      }`}
    >
      <div className="space-y-3">
        {sidebarOpen && (
          <div className="px-2.5 pb-1 text-[10px] font-mono uppercase tracking-wider text-[#8492A6] font-semibold">
            Workspaces
          </div>
        )}

        <nav aria-label="Workspace switcher" className="space-y-1">
          {WORKSPACE_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeWorkspace === item.id;
            const alertTone = getAlertTone(item.id);

            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveWorkspace(item.id)}
                aria-current={isActive ? "page" : undefined}
                aria-label={`${item.label} (${item.shortcut})`}
                title={`${item.label} (${item.shortcut})`}
                className={`w-full flex items-center gap-3 px-2.5 py-2.5 rounded-md text-xs font-sans font-medium transition-colors duration-150 motion-reduce:transition-none group relative cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
                  isActive
                    ? "text-[#F4F7FB] bg-white/[0.08]"
                    : "text-[#8492A6] hover:text-[#F4F7FB] hover:bg-white/[0.04]"
                } ${!sidebarOpen ? "justify-center px-2" : ""}`}
              >
                {isActive && (
                  <span
                    aria-hidden="true"
                    className="absolute left-0 top-1.5 bottom-1.5 w-0.5 rounded-full bg-[#2563EB]"
                  />
                )}

                <Icon
                  aria-hidden="true"
                  className={`w-4 h-4 shrink-0 transition-colors duration-150 motion-reduce:transition-none ${
                    isActive ? "text-[#00E5FF]" : "text-[#8492A6] group-hover:text-[#F4F7FB]"
                  }`}
                />

                {sidebarOpen && (
                  <>
                    <span className="truncate text-left flex-1">{item.label}</span>
                    <kbd className="text-[10px] font-mono text-[#8492A6]">{item.shortcut}</kbd>
                  </>
                )}

                {alertTone && (
                  <span
                    aria-label={alertTone === "ember" ? "Attention required" : "Active telemetry"}
                    className={`w-2 h-2 rounded-full shrink-0 ${
                      !sidebarOpen ? "absolute top-1.5 right-1.5" : ""
                    } ${alertTone === "ember" ? "bg-[#FF4D1C]" : "bg-[#00E5FF]"}`}
                  />
                )}
              </button>
            );
          })}
        </nav>
      </div>

      <div className="pt-3 border-t border-white/10 pb-1">
        <button
          type="button"
          onClick={toggleSidebar}
          className={`w-full flex items-center gap-2 px-2.5 py-1.5 rounded text-xs font-sans text-[#8492A6] hover:text-[#F4F7FB] hover:bg-white/[0.04] transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
            !sidebarOpen ? "justify-center px-1" : ""
          }`}
          aria-label={sidebarOpen ? "Collapse sidebar (Ctrl+B)" : "Expand sidebar (Ctrl+B)"}
          title={sidebarOpen ? "Collapse sidebar (Ctrl+B)" : "Expand sidebar (Ctrl+B)"}
        >
          {sidebarOpen ? (
            <>
              <PanelLeftClose className="w-4 h-4 text-[#8492A6]" aria-hidden="true" />
              <span>Collapse</span>
              <kbd className="ml-auto text-[10px] bg-[#121721] px-1.5 py-0.5 rounded border border-white/10 text-[#8492A6] font-mono">
                Ctrl+B
              </kbd>
            </>
          ) : (
            <PanelLeftOpen className="w-4 h-4 text-[#8492A6]" aria-hidden="true" />
          )}
        </button>
      </div>
    </aside>
  );
}
