"use client";

import React from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import {
  Terminal,
  Search,
  PanelRightClose,
  PanelRightOpen,
  AlertOctagon,
  Monitor,
  FolderGit2,
  Cpu,
  Layers,
  Sparkles,
  Wifi,
  WifiOff,
} from "lucide-react";

export function TopBar() {
  const activeRoute = useJarvisHudStore((s) => s.activeRoute);
  const connectionStatus = useJarvisHudStore((s) => s.connectionStatus);
  const activeWindow = useJarvisHudStore((s) => s.activeWindow);
  const setSpotlightOpen = useJarvisHudStore((s) => s.setSpotlightOpen);
  const inspectorOpen = useJarvisHudStore((s) => s.inspectorOpen);
  const toggleInspector = useJarvisHudStore((s) => s.toggleInspector);
  const emergencyAbort = useJarvisHudStore((s) => s.emergencyAbort);
  const commandState = useJarvisHudStore((s) => s.commandState);

  const getRouteLabel = () => {
    switch (activeRoute) {
      case "overview":
        return "Mission desk";
      case "command":
        return "Command stream";
      case "runs":
        return "Execution history";
      case "projects":
        return "Projects & workspace";
      case "study":
        return "Canvas study hub";
      case "environment":
        return "Smart home & environment";
      case "agents":
        return "Agents & usage ledger";
      case "memory":
        return "Memory vault";
      case "integrations":
        return "MCP integrations";
      case "settings":
        return "Settings & security";
      default:
        return "Overview";
    }
  };

  const isExecuting = commandState === "executing" || commandState === "planning" || commandState === "classifying";

  return (
    <header className="h-14 px-4 bg-jarvis-surface/90 border-b border-jarvis-border/80 flex items-center justify-between gap-4 backdrop-blur-md select-none shrink-0 z-30">
      {/* Left: Workspace & Breadcrumb */}
      <div className="flex items-center gap-3 min-w-0">
        <div
          className="flex items-center gap-2 px-2.5 py-1 rounded-md bg-jarvis-panel border border-jarvis-border/60"
          title="N.O.L.A.N. — Nunu's Orchestrated Local Agent Network"
        >
          <div className="w-5 h-5 rounded bg-jarvis-cyan/15 border border-jarvis-cyan/40 flex items-center justify-center">
            <span className="font-mono text-xs font-bold text-jarvis-cyan">N</span>
          </div>
          <span className="font-mono text-xs font-semibold tracking-wide text-neutral-200">
            N.O.L.A.N.
          </span>
          <span className="text-[10px] font-mono text-neutral-400 border-l border-jarvis-border/80 pl-2">
            v2.0
          </span>
        </div>

        <div className="hidden sm:flex items-center gap-2 text-xs font-mono text-neutral-400">
          <span>/</span>
          <span className="text-neutral-200 font-medium capitalize">{getRouteLabel()}</span>
        </div>

        {/* Active Workspace / Repo tag */}
        <div className="hidden lg:flex items-center gap-1.5 px-2 py-0.5 rounded bg-jarvis-panel/70 border border-jarvis-border/50 text-[11px] font-mono text-neutral-300">
          <FolderGit2 className="w-3.5 h-3.5 text-jarvis-cyan" />
          <span>CustomJarvisConnector</span>
          <span className="text-neutral-500">•</span>
          <span className="text-emerald-400">master</span>
        </div>
      </div>

      {/* Middle: Situational Awareness (Foreground Window) */}
      {activeWindow && (
        <div
          className="hidden xl:flex items-center gap-2 px-3 py-1 rounded-md bg-jarvis-panel/60 border border-jarvis-border/50 text-xs font-mono text-neutral-300 max-w-sm truncate"
          title={`Active Window: ${activeWindow.title} (${activeWindow.process_name})`}
        >
          <Monitor className="w-3.5 h-3.5 text-neutral-400 shrink-0" />
          <span className="truncate">
            <span className="text-jarvis-cyan font-semibold">[{activeWindow.category}]</span>{" "}
            {activeWindow.title || activeWindow.process_name}
          </span>
        </div>
      )}

      {/* Right Toolbar Actions */}
      <div className="flex items-center gap-2 shrink-0">
        {/* Spotlight Command Palette Trigger */}
        <button
          onClick={() => setSpotlightOpen(true)}
          className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-jarvis-panel hover:bg-jarvis-border/60 border border-jarvis-border/80 text-xs font-mono text-neutral-300 transition-colors"
          title="Search anything or trigger a command (Ctrl+K)"
        >
          <Search className="w-3.5 h-3.5 text-jarvis-cyan" />
          <span className="hidden md:inline">Command palette</span>
          <kbd className="text-[10px] bg-jarvis-card px-1.5 py-0.5 rounded border border-jarvis-border text-neutral-400 font-mono">
            Ctrl+K
          </kbd>
        </button>

        {/* Honest Connection Health Indicator */}
        <div
          className={`flex items-center gap-2 px-2.5 py-1.5 rounded-lg border text-xs font-mono transition-colors ${
            connectionStatus === "CONNECTED"
              ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-400"
              : connectionStatus === "CONNECTING"
              ? "bg-amber-500/10 border-amber-500/30 text-amber-400 animate-pulse"
              : "bg-red-500/10 border-red-500/30 text-red-400"
          }`}
          title={
            connectionStatus === "CONNECTED"
              ? "Local Daemon connected on port 8420 via WebSocket"
              : connectionStatus === "CONNECTING"
              ? "Attempting reconnection to 127.0.0.1:8420..."
              : "Daemon offline. Retrying connection to port 8420..."
          }
        >
          {connectionStatus === "CONNECTED" ? (
            <Wifi className="w-3.5 h-3.5 text-emerald-400" />
          ) : (
            <WifiOff className="w-3.5 h-3.5" />
          )}
          <span className="hidden sm:inline">
            {connectionStatus === "CONNECTED"
              ? "Daemon online"
              : connectionStatus === "CONNECTING"
              ? "Connecting..."
              : "Daemon offline"}
          </span>
        </div>

        {/* Inspector Toggle Button */}
        <button
          onClick={toggleInspector}
          className={`p-1.5 rounded-lg border text-xs font-mono transition-colors ${
            inspectorOpen
              ? "bg-jarvis-cyan/15 text-jarvis-cyan border-jarvis-cyan/40"
              : "bg-jarvis-panel hover:bg-jarvis-border text-neutral-400 hover:text-neutral-200 border-jarvis-border/80"
          }`}
          title="Toggle execution inspector (Ctrl+I)"
        >
          {inspectorOpen ? (
            <PanelRightClose className="w-4 h-4" />
          ) : (
            <PanelRightOpen className="w-4 h-4" />
          )}
        </button>

        {/* Emergency Abort (Visible & Reachable) */}
        <button
          onClick={emergencyAbort}
          className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-mono font-medium transition-all ${
            isExecuting
              ? "bg-red-500 text-neutral-950 border-red-400 animate-pulse shadow-[0_0_12px_rgba(239,68,68,0.5)]"
              : "bg-red-500/10 hover:bg-red-500/20 text-red-400 border-red-500/30 hover:border-red-500/50"
          }`}
          title="Emergency Abort: Stop all subagents and active DAGs"
        >
          <AlertOctagon className="w-3.5 h-3.5" />
          <span>Abort</span>
        </button>
      </div>
    </header>
  );
}
