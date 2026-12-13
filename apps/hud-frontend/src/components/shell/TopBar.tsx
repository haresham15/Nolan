"use client";

import React, { useState } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import {
  Search,
  PanelRightClose,
  PanelRightOpen,
  AlertOctagon,
  Monitor,
  FolderGit2,
  ChevronDown,
  Minus,
  Square,
  X,
} from "lucide-react";

export function TopBar() {
  const activeRoute = useJarvisHudStore((s) => s.activeRoute);
  const setActiveRoute = useJarvisHudStore((s) => s.setActiveRoute);
  const connectionStatus = useJarvisHudStore((s) => s.connectionStatus);
  const activeWindow = useJarvisHudStore((s) => s.activeWindow);
  const setSpotlightOpen = useJarvisHudStore((s) => s.setSpotlightOpen);
  const inspectorOpen = useJarvisHudStore((s) => s.inspectorOpen);
  const toggleInspector = useJarvisHudStore((s) => s.toggleInspector);
  const emergencyAbort = useJarvisHudStore((s) => s.emergencyAbort);
  const commandState = useJarvisHudStore((s) => s.commandState);
  const triggerProtocol = useJarvisHudStore((s) => s.triggerProtocol);
  const activeProject = useJarvisHudStore((s) => s.activeProject);

  const [modeMenuOpen, setModeMenuOpen] = useState(false);
  const [activeMode, setActiveMode] = useState<"GENERAL" | "DEEP SPRINT" | "CODE" | "STUDY">("GENERAL");

  const isExecuting = commandState === "executing" || commandState === "planning" || commandState === "classifying";

  const handleSelectMode = (mode: "GENERAL" | "DEEP SPRINT" | "CODE" | "STUDY") => {
    setActiveMode(mode);
    setModeMenuOpen(false);
    if (mode === "DEEP SPRINT") {
      triggerProtocol("PROTOCOL_02_DEEP_SPRINT");
    } else if (mode === "STUDY") {
      setActiveRoute("study");
    } else if (mode === "CODE") {
      setActiveRoute("projects");
    }
  };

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
      className="h-14 px-4 bg-[#0A0D14]/95 border-b border-white/10 flex items-center justify-between gap-4 backdrop-blur-md select-none shrink-0 z-30"
    >
      {/* Left: Identity Block & Monospace Git Badge */}
      <div className="flex items-center gap-3 min-w-0">
        <div
          className="flex items-center gap-2 px-2.5 py-1 rounded bg-[#0D1117] border border-white/10"
        >
          <div className="w-5 h-5 rounded bg-[#00E5FF]/20 border border-[#00E5FF]/50 flex items-center justify-center">
            <span className="font-mono text-xs font-bold text-[#00E5FF]">N</span>
          </div>
          <span className="font-display font-bold text-xs tracking-wide text-neutral-100">
            NOLAN
          </span>
        </div>

        {/* Active Workspace / Repo tag */}
        <button
          type="button"
          onClick={() => setActiveRoute("projects")}
          className="hidden lg:flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#0A0E15] hover:bg-[#121721] border border-white/10 text-xs font-mono text-neutral-300 cursor-pointer transition-colors"
          title="Switch workspace"
        >
          <FolderGit2 className="w-3.5 h-3.5 text-[#00E5FF]" />
          <span className="font-medium text-neutral-200">{activeProject?.name || "CustomJarvisConnector"}</span>
          <span className="text-neutral-500">•</span>
          <span className="text-emerald-400">{activeProject?.branch || "master"}</span>
        </button>
      </div>

      {/* Middle: Interactive Mode Switcher & Active Window */}
      <div className="flex items-center gap-3">
        {/* Profile / Context Mode Switcher */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setModeMenuOpen(!modeMenuOpen)}
            className="px-2.5 py-1 rounded bg-[#0D1117] border border-white/10 hover:border-white/20 flex items-center gap-2 text-xs font-sans text-neutral-200 transition-all cursor-pointer"
          >
            <span className="w-2 h-2 rounded-full bg-[#00E5FF]" />
            <span className="font-medium text-neutral-200">{activeMode}</span>
            <ChevronDown className="w-3 h-3 text-neutral-400" />
          </button>

          {modeMenuOpen && (
            <div className="absolute top-full left-0 mt-1.5 w-40 rounded-lg bg-[#0D1117] border border-white/10 p-1 shadow-xl z-50 text-xs">
              {(["GENERAL", "DEEP SPRINT", "CODE", "STUDY"] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => handleSelectMode(m)}
                  className={`w-full text-left px-2.5 py-1.5 rounded transition-colors flex items-center justify-between ${
                    activeMode === m
                      ? "bg-[#00E5FF]/15 text-[#00E5FF] font-medium"
                      : "text-neutral-300 hover:bg-white/5"
                  }`}
                >
                  <span>{m}</span>
                  {activeMode === m && <span className="text-[#00E5FF]">✓</span>}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Foreground Window Context */}
        {activeWindow && (
          <div
            className="hidden xl:flex items-center gap-2 px-2.5 py-1 rounded bg-[#0A0E15] border border-white/10 text-xs font-mono text-neutral-300 max-w-sm truncate"
            title={`Active Window: ${activeWindow.title} (${activeWindow.process_name})`}
          >
            <Monitor className="w-3.5 h-3.5 text-neutral-400 shrink-0" />
            <span className="truncate text-neutral-300">
              {activeWindow.title || activeWindow.process_name}
            </span>
          </div>
        )}
      </div>

      {/* Right Cluster: Search + Status + Inspector + Abort */}
      <div className="flex items-center gap-2.5 shrink-0">
        {/* Command Palette Search Button */}
        <button
          onClick={() => setSpotlightOpen(true)}
          className="px-2.5 py-1 rounded bg-[#0D1117] border border-white/10 hover:border-white/20 flex items-center gap-2 text-xs font-sans text-neutral-300 transition-all cursor-pointer"
          title="Search or trigger command (Ctrl+K)"
        >
          <Search className="w-3.5 h-3.5 text-neutral-400" />
          <span className="hidden md:inline text-neutral-400">Search</span>
          <kbd className="text-[10px] bg-black/50 px-1.5 py-0.5 rounded border border-white/10 text-neutral-400 font-mono">
            Ctrl+K
          </kbd>
        </button>

        {/* Daemon Connection Status */}
        <div
          className="px-2.5 py-1 rounded bg-[#0D1117] border border-white/10 flex items-center gap-2 text-xs font-mono"
          title={`Daemon connection: ${connectionStatus}`}
        >
          <span
            className={`w-2 h-2 rounded-full ${
              connectionStatus === "CONNECTED"
                ? "bg-emerald-400 shadow-[0_0_6px_#34D399]"
                : connectionStatus === "CONNECTING"
                ? "bg-amber-400 animate-ping"
                : "bg-red-400"
            }`}
          />
          <span className="hidden sm:inline text-neutral-400 text-[11px]">
            {connectionStatus === "CONNECTED"
              ? "Live"
              : connectionStatus === "CONNECTING"
              ? "Connecting"
              : "Offline"}
          </span>
        </div>

        {/* Inspector Toggle Button */}
        <button
          onClick={toggleInspector}
          className={`p-1.5 rounded border transition-colors ${
            inspectorOpen
              ? "bg-[#00E5FF]/15 border-[#00E5FF]/40 text-[#00E5FF]"
              : "bg-[#0D1117] border-white/10 hover:bg-white/5 text-neutral-400 hover:text-white"
          }`}
          title="Toggle inspector (Ctrl+I)"
        >
          {inspectorOpen ? <PanelRightClose className="w-4 h-4" /> : <PanelRightOpen className="w-4 h-4" />}
        </button>

        {/* Abort Button */}
        <button
          onClick={emergencyAbort}
          className={`flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-sans font-medium transition-colors cursor-pointer border ${
            isExecuting
              ? "bg-red-500/20 border-red-500/50 text-red-200 animate-pulse"
              : "bg-red-950/40 border-red-900/50 text-red-400 hover:bg-red-900/40"
          }`}
          title="Abort execution (Esc)"
        >
          <AlertOctagon className="w-3.5 h-3.5" />
          <span>Abort</span>
        </button>

        {/* Native Windows 11 Title Bar Controls (Frameless) */}
        <div className="flex items-center ml-1 border-l border-white/10 pl-1.5 gap-0.5">
          <button
            type="button"
            onClick={handleMinimize}
            className="w-7 h-7 flex items-center justify-center rounded hover:bg-white/10 text-neutral-400 hover:text-white transition-colors cursor-pointer"
            title="Minimize"
          >
            <Minus className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={handleToggleMaximize}
            className="w-7 h-7 flex items-center justify-center rounded hover:bg-white/10 text-neutral-400 hover:text-white transition-colors cursor-pointer"
            title="Maximize / Restore"
          >
            <Square className="w-3 h-3" />
          </button>
          <button
            type="button"
            onClick={handleClose}
            className="w-7 h-7 flex items-center justify-center rounded hover:bg-red-600 text-neutral-400 hover:text-white transition-colors cursor-pointer"
            title="Close to Tray"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </header>
  );
}
