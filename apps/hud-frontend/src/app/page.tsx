"use client";

import React, { useEffect, useState } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { CommandStream } from "@/components/CommandStream";
import { AcousticVoiceBar } from "@/components/AcousticVoiceBar";
import { TokenLedgerDock } from "@/components/TokenLedgerDock";
import { DagVisualizer } from "@/components/DagVisualizer";
import { LightingMatrix } from "@/components/LightingMatrix";
import { PermissionQueue } from "@/components/PermissionQueue";
import { SprintMonitor } from "@/components/SprintMonitor";
import { AcademicSplitDeck } from "@/components/AcademicSplitDeck";
import { UnifiedDayRibbon } from "@/components/UnifiedDayRibbon";
import { MediaTelemetryDeck } from "@/components/MediaTelemetryDeck";
import { MemoryVault } from "@/components/MemoryVault";
import { SystemHealthMonitor } from "@/components/SystemHealthMonitor";
import { SpotlightCommandBar } from "@/components/SpotlightCommandBar";
import { McpExplorerModal } from "@/components/McpExplorerModal";
import { AntigravityWorkspaceSidebar } from "@/components/AntigravityWorkspaceSidebar";
import { FilePreviewModal } from "@/components/FilePreviewModal";
import { Terminal, Shield, Zap, Search, Mic, LayoutGrid, Camera, AlertOctagon, Network, Monitor, FolderTree } from "lucide-react";

export default function JarvisHudDashboard() {
  const {
    wsConnected,
    initWebSocket,
    triggerProtocol,
    setSpotlightOpen,
    sendCommand,
    mcpServers,
    setMcpExplorerOpen,
    activeWindow,
    fetchActiveWindow,
    sidebarOpen,
    toggleSidebar,
  } = useJarvisHudStore();
  const [screenOcrStatus, setScreenOcrStatus] = useState<string | null>(null);

  useEffect(() => {
    initWebSocket();
    fetchActiveWindow();
    const interval = setInterval(fetchActiveWindow, 5000);
    return () => clearInterval(interval);
  }, [initWebSocket, fetchActiveWindow]);

  const handleTileGlazeWm = async () => {
    try {
      await fetch("http://127.0.0.1:8420/api/v1/glazewm/tile", { method: "POST" });
    } catch (e) {
      console.error("GlazeWM IPC error:", e);
    }
  };

  const handleCaptureScreen = async () => {
    try {
      const res = await fetch("http://127.0.0.1:8420/api/v1/context/screen", { method: "POST" });
      if (res.ok) {
        const data = await res.json();
        setScreenOcrStatus("Screen Captured ✓");
        sendCommand(`Inspect this screen error: ${data.ocr_text || "active window context"}`);
        setTimeout(() => setScreenOcrStatus(null), 3000);
      }
    } catch (e) {
      console.error("Screen capture error:", e);
    }
  };

  const handleEmergencyAbort = async () => {
    sendCommand("Jarvis, abort all active processes immediately.");
  };

  return (
    <main className="min-h-screen flex flex-col bg-jarvis-canvas text-neutral-100 p-4 gap-4 select-none">
      {/* Floating Spotlight Command Bar */}
      <SpotlightCommandBar />

      {/* Floating MCP Client Pool Explorer Modal */}
      <McpExplorerModal />

      {/* Floating In-HUD File & Artifact Code Viewer */}
      <FilePreviewModal />

      {/* Top Navigation Bar */}
      <header className="flex items-center justify-between px-5 py-3 rounded-xl bg-jarvis-surface/80 border border-jarvis-border/60 backdrop-blur-md">
        <div className="flex items-center gap-3">
          <button
            onClick={toggleSidebar}
            className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-mono transition-colors ${
              sidebarOpen
                ? "bg-jarvis-cyan/15 text-jarvis-cyan border-jarvis-cyan/40 shadow-[0_0_10px_rgba(56,189,248,0.2)]"
                : "bg-jarvis-card hover:bg-jarvis-border border-jarvis-border text-neutral-300"
            }`}
            title="Toggle Workspace Sidebar (Ctrl+B)"
          >
            <FolderTree className="w-3.5 h-3.5 text-jarvis-cyan" />
            <span className="hidden sm:inline">Workspace</span>
            <kbd className="text-[9px] bg-jarvis-surface px-1 py-0.2 rounded border border-jarvis-border text-neutral-400">
              Ctrl+B
            </kbd>
          </button>

          <div className="w-8 h-8 rounded-lg bg-jarvis-cyan/15 border border-jarvis-cyan/40 flex items-center justify-center shadow-[0_0_12px_rgba(56,189,248,0.25)]">
            <span className="font-mono text-sm font-bold text-jarvis-cyan">J</span>
          </div>
          <div>
            <h1 className="font-display text-base font-bold tracking-wide text-neutral-100 flex items-center gap-2">
              <span>PROJECT J.A.R.V.I.S.</span>
              <span className="text-[10px] font-mono font-normal px-2 py-0.5 rounded bg-jarvis-cyan/10 text-jarvis-cyan border border-jarvis-cyan/30">
                v1.0.0 / 2.0 UNIFIED
              </span>
            </h1>
            <p className="text-[11px] font-mono text-neutral-400">
              Personal Desktop AI Orchestrator & Multi-Agent Delegation Engine
            </p>
          </div>
        </div>

        {/* Situational Awareness Active Window Ticker */}
        {activeWindow && (
          <div
            className="hidden 2xl:flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-jarvis-card border border-jarvis-border/60 text-[11px] font-mono text-neutral-300 max-w-sm truncate"
            title={`Active: ${activeWindow.title} (${activeWindow.process_name})`}
          >
            <Monitor className="w-3.5 h-3.5 text-neutral-400 shrink-0" />
            <span className="truncate text-neutral-400">
              <span className="text-jarvis-cyan font-semibold">[{activeWindow.category}]</span>{" "}
              {activeWindow.title || activeWindow.process_name}
            </span>
          </div>
        )}

        {/* Quick Protocol & Desktop Layout Triggers */}
        <div className="hidden lg:flex items-center gap-2">
          <button
            onClick={() => setMcpExplorerOpen(true)}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-jarvis-card hover:bg-jarvis-border border border-jarvis-cyan/30 text-xs font-mono text-jarvis-cyan transition-colors"
            title="Inspect & Test Connected MCP Bridges"
          >
            <Network className="w-3.5 h-3.5 text-jarvis-cyan" />
            <span>MCPs ({mcpServers.length || 11})</span>
          </button>
          <button
            onClick={() => triggerProtocol("PROTOCOL_02_DEEP_SPRINT")}
            className="px-2.5 py-1.5 rounded-lg bg-jarvis-card hover:bg-jarvis-border border border-jarvis-border text-xs font-mono text-jarvis-cyan transition-colors"
          >
            ⚡ Deep Sprint
          </button>
          <button
            onClick={handleTileGlazeWm}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-jarvis-card hover:bg-jarvis-border border border-jarvis-border text-xs font-mono text-neutral-200 transition-colors"
            title="Snap 65% Antigravity / 35% J.A.R.V.I.S. HUD via GlazeWM"
          >
            <LayoutGrid className="w-3.5 h-3.5 text-jarvis-cyan" />
            <span>65/35 Tile</span>
          </button>
          <button
            onClick={handleCaptureScreen}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-jarvis-card hover:bg-jarvis-border border border-jarvis-border text-xs font-mono text-neutral-200 transition-colors"
            title="Capture Active Window & Screen OCR"
          >
            <Camera className="w-3.5 h-3.5 text-jarvis-gold" />
            <span>{screenOcrStatus || "Screen OCR"}</span>
          </button>
          <button
            onClick={handleEmergencyAbort}
            className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/30 text-xs font-mono transition-colors"
            title="Emergency Abort All Sub-Agents"
          >
            <AlertOctagon className="w-3.5 h-3.5" />
            <span>Abort</span>
          </button>
        </div>

        {/* Status Pills & Search Trigger */}
        <div className="flex items-center gap-3">
          <button
            onClick={() => setSpotlightOpen(true)}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-jarvis-card hover:bg-jarvis-border border border-jarvis-border text-xs font-mono text-neutral-300 transition-colors"
          >
            <Search className="w-3.5 h-3.5 text-jarvis-cyan" />
            <span>Spotlight</span>
            <kbd className="text-[10px] bg-jarvis-surface px-1.5 py-0.5 rounded border border-jarvis-border text-neutral-400">
              Win+J
            </kbd>
          </button>

          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-jarvis-surface border border-jarvis-border/60 text-xs font-mono">
            <span
              className={`w-2 h-2 rounded-full ${
                wsConnected
                  ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]"
                  : "bg-red-400"
              }`}
            />
            <span className="text-neutral-300">
              {wsConnected ? "DAEMON CONNECTED" : "RECONNECTING"}
            </span>
          </div>
        </div>
      </header>

      {/* Module 9: Unified Day Ribbon */}
      <UnifiedDayRibbon />

      {/* Interactive Antigravity Workspace Sidebar + Main Bento Grid */}
      <div className="flex gap-4 flex-1 items-start min-h-0">
        <AntigravityWorkspaceSidebar />

        {/* Main 3-Column Tactical Bento Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 flex-1 min-w-0">
          {/* Left Rail (3 cols) */}
          <div className="lg:col-span-3 space-y-4 flex flex-col">
            <TokenLedgerDock />
            <SprintMonitor />
            <SystemHealthMonitor />
          </div>

          {/* Center Stage (6 cols) */}
          <div className="lg:col-span-6 space-y-4 flex flex-col">
            <div className="h-[480px]">
              <CommandStream />
            </div>
            <DagVisualizer />
            <AcademicSplitDeck />
          </div>

          {/* Right Rail (3 cols) */}
          <div className="lg:col-span-3 space-y-4 flex flex-col">
            <PermissionQueue />
            <LightingMatrix />
            <MediaTelemetryDeck />
            <MemoryVault />
          </div>
        </div>
      </div>

      {/* Module 8: Acoustic Voice Bar & Spectrogram HUD */}
      <footer className="sticky bottom-0 z-40">
        <AcousticVoiceBar />
      </footer>
    </main>
  );
}
