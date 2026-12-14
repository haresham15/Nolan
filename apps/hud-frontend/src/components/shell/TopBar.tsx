"use client";

import React from "react";
import { useNolanHudStore, WorkspaceId } from "@/store/hudStore";
import {
  Search,
  PanelRightClose,
  PanelRightOpen,
  FolderGit2,
  Cpu,
  Minus,
  Square,
  X,
} from "lucide-react";

const WORKSPACE_TABS: { id: WorkspaceId; label: string }[] = [
  { id: "mission", label: "1.Mission" },
  { id: "work", label: "2.Work" },
  { id: "fleet", label: "3.Fleet" },
  { id: "system", label: "4.System" },
];

export function TopBar() {
  const activeWorkspace = useNolanHudStore((s) => s.activeWorkspace);
  const setActiveWorkspace = useNolanHudStore((s) => s.setActiveWorkspace);
  const connectionStatus = useNolanHudStore((s) => s.connectionStatus);
  const setSpotlightOpen = useNolanHudStore((s) => s.setSpotlightOpen);
  const inspectorOpen = useNolanHudStore((s) => s.inspectorOpen);
  const toggleInspector = useNolanHudStore((s) => s.toggleInspector);
  const activeProject = useNolanHudStore((s) => s.activeProject);
  const homelabTokensPerSec = useNolanHudStore((s) => s.homelabTokensPerSec);
  const homelabStatus = useNolanHudStore((s) => s.homelabStatus);

  const tokPerSecDisplay = Math.max(0, Math.round(homelabTokensPerSec));
  const homelabCircuitOpen = Boolean(homelabStatus?.circuit_open);

  const handleMinimize = () => {
    if (typeof window !== "undefined" && (window as any).__TAURI__?.core) {
      (window as any).__TAURI__.core.invoke("minimize_window");
    }
  };

  const handleToggleMaximize = () => {
    if (typeof window !== "undefined" && (window as any).__TAURI__?.core) {
      (window as any).__TAURI__.core.invoke("toggle_maximize_window");
    }
  };

  const handleClose = () => {
    if (typeof window !== "undefined" && (window as any).__TAURI__?.core) {
      (window as any).__TAURI__.core.invoke("close_window");
    } else {
      window.close();
    }
  };

  return (
    <header
      data-tauri-drag-region
      className="h-14 px-4 bg-[#0D1117]/95 border-b border-white/10 flex items-center justify-between gap-3 backdrop-blur-md select-none shrink-0 z-30"
    >
      {/* Left: [N.O.L.A.N.] Identity & Inline 4-Workspace Tabs */}
      <div className="flex items-center gap-3 min-w-0">
        <div className="flex items-center gap-2 px-2.5 py-1 rounded bg-[#121721] border border-white/10 shrink-0">
          <span className="font-mono font-bold text-xs tracking-wider text-[#F4F7FB]">
            [N.O.L.A.N.]
          </span>
        </div>

        <nav aria-label="Workspace tabs" className="hidden md:flex items-center gap-1 whitespace-nowrap shrink-0">
          {WORKSPACE_TABS.map((tab) => {
            const isActive = activeWorkspace === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveWorkspace(tab.id)}
                aria-current={isActive ? "page" : undefined}
                className={`px-2.5 py-1 rounded text-xs font-mono transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
                  isActive
                    ? "bg-[#2563EB]/25 border border-[#00E5FF]/50 text-[#F4F7FB] font-semibold"
                    : "border border-transparent text-[#8492A6] hover:text-[#F4F7FB] hover:bg-white/[0.04]"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>

        {/* Active Repo Badge */}
        <button
          type="button"
          onClick={() => setActiveWorkspace("work", "repos")}
          className="hidden lg:flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#121721] hover:bg-white/[0.06] border border-white/10 text-xs font-mono text-[#F4F7FB] cursor-pointer transition-colors duration-150 motion-reduce:transition-none truncate max-w-[230px]"
          title="Open Work / Repositories (Alt+2)"
        >
          <FolderGit2 className="w-3.5 h-3.5 text-[#00E5FF] shrink-0" aria-hidden="true" />
          <span className="truncate">{activeProject?.name || "CustomJarvisConnector"}</span>
          <span className="text-[#8492A6]">/</span>
          <span className="text-[#00E5FF] shrink-0">{activeProject?.branch || "master"}</span>
        </button>
      </div>

      {/* Right Cluster: HomeLab Telemetry + Search + Connection + Drawer + Window Controls */}
      <div className="flex items-center gap-2 shrink-0">
        {/* HomeLab Token Telemetry */}
        <button
          type="button"
          onClick={() => setActiveWorkspace("system", "environment")}
          className={`hidden md:flex items-center gap-1.5 px-2.5 py-1 rounded border text-xs font-mono transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
            homelabCircuitOpen
              ? "bg-[#FF4D1C]/15 border-[#FF4D1C]/50 text-[#FF4D1C]"
              : "bg-[#121721] border-white/10 hover:border-white/20 text-[#F4F7FB]"
          }`}
          title={
            homelabCircuitOpen
              ? `HomeLab circuit open: ${homelabStatus?.circuit_reason || "Check System"}`
              : "HomeLab inference throughput"
          }
        >
          <Cpu
            className={`w-3.5 h-3.5 ${homelabCircuitOpen ? "text-[#FF4D1C]" : "text-[#00E5FF]"}`}
            aria-hidden="true"
          />
          <span>[HomeLab: {tokPerSecDisplay} tok/s]</span>
        </button>

        {/* Command Palette Search */}
        <button
          type="button"
          onClick={() => setSpotlightOpen(true)}
          className="px-2.5 py-1 rounded bg-[#121721] border border-white/10 hover:border-white/20 flex items-center gap-2 text-xs font-sans text-[#F4F7FB] transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF]"
          title="Search or trigger command (Ctrl+K)"
        >
          <Search className="w-3.5 h-3.5 text-[#8492A6]" aria-hidden="true" />
          <span className="hidden xl:inline text-[#8492A6]">Search</span>
          <kbd className="hidden sm:inline text-[10px] bg-[#0D1117] px-1.5 py-0.5 rounded border border-white/10 text-[#8492A6] font-mono">
            Ctrl+K
          </kbd>
        </button>

        {/* Daemon Connection Status */}
        <div
          className="px-2 py-1 rounded bg-[#121721] border border-white/10 flex items-center gap-1.5 text-xs font-mono"
          title={`Daemon connection: ${connectionStatus}`}
          aria-label={`Daemon connection ${connectionStatus.toLowerCase()}`}
        >
          <span
            aria-hidden="true"
            className={`w-2 h-2 rounded-full ${
              connectionStatus === "CONNECTED"
                ? "bg-[#00E5FF]"
                : connectionStatus === "CONNECTING"
                ? "bg-[#2563EB]"
                : "bg-[#FF4D1C]"
            }`}
          />
          <span className="hidden sm:inline text-[#8492A6] text-[11px]">
            {connectionStatus === "CONNECTED"
              ? "Live"
              : connectionStatus === "CONNECTING"
              ? "Sync"
              : "Offline"}
          </span>
        </div>

        {/* Contextual Drawer Toggle */}
        <button
          type="button"
          onClick={toggleInspector}
          className={`p-1.5 rounded border transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
            inspectorOpen
              ? "bg-[#2563EB]/25 border-[#00E5FF]/50 text-[#00E5FF]"
              : "bg-[#121721] border-white/10 hover:bg-white/[0.06] text-[#8492A6] hover:text-[#F4F7FB]"
          }`}
          aria-label="Toggle contextual action drawer (Ctrl+I)"
          title="Toggle contextual drawer (Ctrl+I)"
        >
          {inspectorOpen ? (
            <PanelRightClose className="w-4 h-4" aria-hidden="true" />
          ) : (
            <PanelRightOpen className="w-4 h-4" aria-hidden="true" />
          )}
        </button>

        {/* Native Windows 11 Title Bar Controls */}
        <div className="flex items-center ml-1 border-l border-white/10 pl-1.5 gap-0.5">
          <button
            type="button"
            onClick={handleMinimize}
            className="w-7 h-7 flex items-center justify-center rounded hover:bg-white/10 text-[#8492A6] hover:text-[#F4F7FB] transition-colors duration-150 motion-reduce:transition-none cursor-pointer"
            aria-label="Minimize window"
            title="Minimize"
          >
            <Minus className="w-3.5 h-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={handleToggleMaximize}
            className="w-7 h-7 flex items-center justify-center rounded hover:bg-white/10 text-[#8492A6] hover:text-[#F4F7FB] transition-colors duration-150 motion-reduce:transition-none cursor-pointer"
            aria-label="Maximize or restore window"
            title="Maximize / Restore"
          >
            <Square className="w-3 h-3" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={handleClose}
            className="w-7 h-7 flex items-center justify-center rounded hover:bg-[#FF4D1C]/80 text-[#8492A6] hover:text-[#F4F7FB] transition-colors duration-150 motion-reduce:transition-none cursor-pointer"
            aria-label="Close window"
            title="Close to Tray"
          >
            <X className="w-3.5 h-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>
    </header>
  );
}
