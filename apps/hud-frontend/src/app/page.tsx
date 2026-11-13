"use client";

import React, { useEffect } from "react";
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
import { Terminal, Shield, Zap, Search, Mic } from "lucide-react";

export default function JarvisHudDashboard() {
  const { wsConnected, initWebSocket, triggerProtocol, setSpotlightOpen } = useJarvisHudStore();

  useEffect(() => {
    initWebSocket();
  }, [initWebSocket]);

  return (
    <main className="min-h-screen flex flex-col bg-jarvis-canvas text-neutral-100 p-4 gap-4 select-none">
      {/* Floating Spotlight Command Bar */}
      <SpotlightCommandBar />

      {/* Top Navigation Bar */}
      <header className="flex items-center justify-between px-5 py-3 rounded-xl bg-jarvis-surface/80 border border-jarvis-border/60 backdrop-blur-md">
        <div className="flex items-center gap-3">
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

        {/* Quick Protocol Triggers */}
        <div className="hidden lg:flex items-center gap-2">
          <button
            onClick={() => triggerProtocol("PROTOCOL_02_DEEP_SPRINT")}
            className="px-3 py-1.5 rounded-lg bg-jarvis-card hover:bg-jarvis-border border border-jarvis-border text-xs font-mono text-jarvis-cyan transition-colors"
          >
            ⚡ Deep Sprint
          </button>
          <button
            onClick={() => triggerProtocol("PROTOCOL_01_MORNING_BOOT")}
            className="px-3 py-1.5 rounded-lg bg-jarvis-card hover:bg-jarvis-border border border-jarvis-border text-xs font-mono text-jarvis-gold transition-colors"
          >
            ☀️ Boot Briefing
          </button>
          <button
            onClick={() => triggerProtocol("PROTOCOL_08_NIGHT_SHUTDOWN")}
            className="px-3 py-1.5 rounded-lg bg-jarvis-card hover:bg-jarvis-border border border-jarvis-border text-xs font-mono text-amber-300 transition-colors"
          >
            🌙 Night Protocol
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

      {/* Main 3-Column Tactical Bento Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 flex-1">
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

      {/* Module 8: Acoustic Voice Bar & Spectrogram HUD */}
      <footer className="sticky bottom-0 z-40">
        <AcousticVoiceBar />
      </footer>
    </main>
  );
}
