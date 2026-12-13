"use client";

import React, { useState } from "react";
import {
  Activity,
  Hand,
  LayoutDashboard,
  MessageSquare,
  Monitor,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { MissionSubTab, useNolanHudStore } from "@/store/hudStore";
import { OrbView } from "@/components/views/OrbView";
import { CommandView } from "@/components/views/CommandView";
import { OverviewView } from "@/components/views/OverviewView";

const MISSION_TABS: { id: MissionSubTab; label: string; icon: React.ElementType }[] = [
  { id: "orb", label: "Orb", icon: Sparkles },
  { id: "command", label: "Stream", icon: MessageSquare },
  { id: "screen", label: "Screen", icon: Monitor },
  { id: "overview", label: "Overview", icon: LayoutDashboard },
];

function ComputerUseViewport({ expanded = false }: { expanded?: boolean }) {
  const computerUseState = useNolanHudStore((s) => s.computerUseState);
  const takeOverComputerUse = useNolanHudStore((s) => s.takeOverComputerUse);
  const [takingOver, setTakingOver] = useState(false);
  const [takeoverError, setTakeoverError] = useState<string | null>(null);

  const handleTakeOver = async () => {
    setTakingOver(true);
    setTakeoverError(null);
    try {
      const res = await takeOverComputerUse();
      if (res && res.success === false) {
        setTakeoverError(res.error || "Unable to release autonomous OS control.");
      }
    } finally {
      setTakingOver(false);
    }
  };

  return (
    <section
      aria-label="Screen and Computer Use viewport"
      className={`nolan-glass-panel rounded-xl p-4 space-y-3 ${
        computerUseState.active
          ? "border-[#FF4D1C]/60"
          : "border-white/10"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <span
            aria-hidden="true"
            className={`w-2.5 h-2.5 rounded-full shrink-0 ${
              computerUseState.active ? "bg-[#FF4D1C]" : "bg-[#8492A6]"
            }`}
          />
          <div className="min-w-0">
            <h2 className="font-mono text-xs uppercase tracking-wider text-[#F4F7FB] font-semibold">
              Screen / Computer Use Viewport
            </h2>
            <p className="text-[11px] font-mono text-[#8492A6] truncate">
              Desktop #{computerUseState.targetDesktop} · Mode: {computerUseState.mode} · {computerUseState.fps} fps
              {computerUseState.perimeterActive ? " · Perimeter Guard Active" : ""}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`px-2 py-0.5 rounded border text-[10px] font-mono font-semibold ${
              computerUseState.active
                ? "border-[#FF4D1C]/60 bg-[#FF4D1C]/15 text-[#FF4D1C]"
                : "border-white/10 bg-[#121721] text-[#8492A6]"
            }`}
          >
            {computerUseState.active ? "OS CONTROL ACTIVE" : "STANDBY"}
          </span>

          {computerUseState.active && (
            <button
              type="button"
              onClick={() => void handleTakeOver()}
              disabled={takingOver}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded bg-[#FF4D1C] text-[#06080C] text-xs font-mono font-bold hover:opacity-90 transition-opacity duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#FF4D1C] disabled:opacity-60"
            >
              <Hand className="w-3.5 h-3.5" aria-hidden="true" />
              <span>{takingOver ? "Releasing..." : "Take Over Control"}</span>
            </button>
          )}
        </div>
      </div>

      {takeoverError && (
        <div className="px-3 py-2 rounded border border-[#FF4D1C]/50 bg-[#FF4D1C]/10 text-xs font-mono text-[#FF4D1C]">
          {takeoverError}
        </div>
      )}

      <div
        className={`rounded-lg bg-[#06080C] border border-white/10 overflow-hidden flex items-center justify-center ${
          expanded ? "min-h-[360px]" : "min-h-[200px] max-h-[300px]"
        }`}
      >
        {computerUseState.latestFrameB64 ? (
          <img
            src={`data:image/png;base64,${computerUseState.latestFrameB64}`}
            alt={`Live autonomous computer use stream on desktop ${computerUseState.targetDesktop}`}
            className="w-full h-full object-contain max-h-[420px]"
          />
        ) : (
          <div className="p-6 text-center space-y-1.5">
            <Monitor className="w-7 h-7 text-[#00E5FF] mx-auto opacity-80" aria-hidden="true" />
            <p className="text-xs font-mono text-[#F4F7FB]">
              {computerUseState.active
                ? "Awaiting next computer-use video frame from daemon..."
                : "Autonomous OS control is idle. Live desktop frames appear here automatically when Computer Use starts."}
            </p>
            {computerUseState.lastUpdatedAt && (
              <p className="text-[11px] font-mono text-[#8492A6]">
                Last update: {new Date(computerUseState.lastUpdatedAt).toLocaleTimeString()}
              </p>
            )}
          </div>
        )}
      </div>
    </section>
  );
}

export function MissionWorkspace() {
  const subTab = useNolanHudStore((s) => s.workspaceSubTabs.mission);
  const setActiveWorkspace = useNolanHudStore((s) => s.setActiveWorkspace);
  const computerUseActive = useNolanHudStore((s) => s.computerUseState.active);
  const liveJobs = useNolanHudStore((s) => s.liveJobs);
  const messages = useNolanHudStore((s) => s.messages);
  const pendingGates = useNolanHudStore((s) => s.pendingGates);
  const setApprovalModalGate = useNolanHudStore((s) => s.setApprovalModalGate);

  const activeJobsCount = liveJobs.filter(
    (j) => j.status === "RUNNING" || j.status === "WAITING_APPROVAL"
  ).length;
  const latestMsg = messages[messages.length - 1];

  return (
    <div className="space-y-4 min-h-full">
      {/* Slim Mission Sub-Tab Strip + Live Stream Telemetry */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-2.5">
        <div role="tablist" aria-label="Mission views" className="flex items-center gap-1.5 flex-wrap">
          {MISSION_TABS.map((tab) => {
            const Icon = tab.icon;
            const isActive = subTab === tab.id;
            const showEmberDot = tab.id === "screen" && computerUseActive;

            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setActiveWorkspace("mission", tab.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-mono transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
                  isActive
                    ? "bg-[#2563EB]/25 border border-[#00E5FF]/50 text-[#F4F7FB] font-semibold"
                    : "border border-white/10 bg-[#0D1117] text-[#8492A6] hover:text-[#F4F7FB] hover:border-white/20"
                }`}
              >
                <Icon
                  className={`w-3.5 h-3.5 ${isActive ? "text-[#00E5FF]" : "text-[#8492A6]"}`}
                  aria-hidden="true"
                />
                <span>{tab.label}</span>
                {showEmberDot && (
                  <span
                    aria-label="Computer Use active"
                    className="w-2 h-2 rounded-full bg-[#FF4D1C]"
                  />
                )}
              </button>
            );
          })}
        </div>

        {/* Live Mission Telemetry Summary */}
        <div className="flex items-center gap-3 text-[11px] font-mono text-[#8492A6] min-w-0">
          {pendingGates.length > 0 && (
            <button
              type="button"
              onClick={() => setApprovalModalGate(pendingGates[0])}
              className="inline-flex items-center gap-1 px-2 py-1 rounded border border-[#FF4D1C]/60 bg-[#FF4D1C]/15 text-[#FF4D1C] cursor-pointer hover:bg-[#FF4D1C]/25 transition-colors duration-150 motion-reduce:transition-none"
            >
              <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
              <span>{pendingGates.length} Gate Pending</span>
            </button>
          )}
          <span className="inline-flex items-center gap-1.5 text-[#00E5FF]">
            <Activity className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{activeJobsCount} active jobs</span>
          </span>
          {latestMsg && (
            <span className="hidden xl:inline truncate max-w-[320px] text-[#F4F7FB]/80">
              {latestMsg.sender}: {latestMsg.text}
            </span>
          )}
        </div>
      </div>

      {/* Automatic Computer Use Viewport whenever OS control is active (outside dedicated Screen tab) */}
      {computerUseActive && subTab !== "screen" && <ComputerUseViewport />}

      {/* Active Mission Sub-View (OrbView remains mounted on 'orb' for Task 2 voice toggle) */}
      {subTab === "command" ? (
        <CommandView />
      ) : subTab === "overview" ? (
        <OverviewView />
      ) : subTab === "screen" ? (
        <ComputerUseViewport expanded />
      ) : (
        <OrbView />
      )}
    </div>
  );
}
