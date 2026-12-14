"use client";

import React, { useState } from "react";
import { useNolanHudStore } from "@/store/hudStore";
import { NolanMiniOrb } from "@/components/NolanMiniOrb";
import { SpatialTiltCard } from "@/components/SpatialTiltCard";
import {
  Send,
  Camera,
  Calendar,
  GraduationCap,
  ArrowRight,
  Flame,
  Sun,
  Moon,
  ChevronRight,
  ShieldAlert,
  CheckCircle2,
  Clock,
  Sliders,
  Cpu,
  Layers,
  Sparkles,
  Bot,
  Zap,
  Terminal,
} from "lucide-react";

export function OverviewView() {
  const {
    sendCommand,
    setActiveRoute,
    taskHistory,
    pendingGates,
    setApprovalModalGate,
    resolveGate,
    triggerProtocol,
    updateLighting,
    lighting,
    academicCourses,
    commandState,
    homelabStatus,
    homelabCircuitToast,
    dismissHomelabToast,
  } = useNolanHudStore();

  const [promptInput, setPromptInput] = useState("");
  const [screenOcrStatus, setScreenOcrStatus] = useState<string | null>(null);
  const [isFocused, setIsFocused] = useState(false);
  const [activeSceneId, setActiveSceneId] = useState<string>("DEEP_SPRINT");
  const [masterBrightness, setMasterBrightness] = useState<number>(lighting?.brightness_pct ?? 80);

  const handleSubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!promptInput.trim()) return;
    sendCommand(promptInput, "TEXT");
    setPromptInput("");
  };

  const handleSuggestion = (text: string) => {
    sendCommand(text, "TEXT");
  };

  const handleCaptureScreen = async () => {
    try {
      const res = await fetch("http://127.0.0.1:8420/api/v1/context/screen", { method: "POST" });
      if (res.ok) {
        const data = await res.json();
        setScreenOcrStatus("OCR CAPTURED");
        sendCommand(`Inspect active screen context: ${data.ocr_text || "Foreground window capture"}`);
        setTimeout(() => setScreenOcrStatus(null), 3000);
      }
    } catch (e) {
      console.error("Screen capture error:", e);
    }
  };

  const nearestAssignment = academicCourses[0]?.assignments[0];

  const quickProtocols = [
    {
      tag: "Study Sync",
      prompt: "Dim desk to 30% and inspect Canvas rubric for CSE 3461",
      icon: GraduationCap,
    },
    {
      tag: "Security Audit",
      prompt: "Audit DPAPI keyring for unredacted credentials",
      icon: ShieldAlert,
    },
    {
      tag: "Code Review",
      prompt: "Review Git diff and prepare commit",
      icon: Terminal,
    },
    {
      tag: "Deep Sprint",
      prompt: "Start Deep Sprint protocol with GlazeWM 65/35 tile",
      icon: Flame,
    },
  ];

  const isExecuting = commandState === "executing" || commandState === "planning" || commandState === "classifying";

  return (
    <div className="relative min-h-full pb-16 font-sans select-none nolan-dot-matrix">
      {/* Layer 0: Volumetric Top-Center Ambient Glow */}
      <div
        className="pointer-events-none absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[360px] opacity-40 blur-3xl z-0"
        style={{
          background: "radial-gradient(ellipse at top, rgba(0, 229, 255, 0.15) 0%, rgba(37, 99, 235, 0.08) 45%, transparent 75%)",
        }}
      />

      <div className="relative z-10 max-w-[1480px] mx-auto space-y-6 px-1">
        {/* ========================================================= */}
        {/* HERO MODULE: THE COMMAND CORE (12 Columns)                */}
        {/* ========================================================= */}
        <section
          className={`nolan-beam-container ${
            isFocused || isExecuting ? "nolan-beam-active" : ""
          }`}
        >
          <div className="nolan-beam-inner p-5 sm:p-6 nolan-brutal-card space-y-4">
            {/* Header Strip with Live Nolan Mini-Orb */}
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-2 border-b border-white/10">
              <div className="flex items-center gap-3.5">
                <NolanMiniOrb />
                <div>
                  <h1 className="font-sans font-bold text-lg text-neutral-100">
                    What would you like to do?
                  </h1>
                </div>
              </div>

              {/* Status pill */}
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setActiveRoute("agents")}
                  className="text-xs font-mono text-neutral-300 bg-black/40 px-2.5 py-1 rounded border border-white/10 hover:border-[#00E5FF]/40 flex items-center gap-1.5"
                >
                  <span
                    className={`w-2 h-2 rounded-full ${
                      homelabStatus?.online && !homelabStatus?.circuit_open ? "bg-cyan-400" : "bg-amber-400"
                    }`}
                  />
                  <span>
                    {homelabStatus?.online && !homelabStatus?.circuit_open
                      ? `Home Lab · ${homelabStatus.routing_policy}`
                      : "Home Lab · Cloud Fallback"}
                  </span>
                </button>
                <span className="text-xs font-sans text-neutral-400 bg-black/40 px-2.5 py-1 rounded border border-white/10 flex items-center gap-1.5">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      isExecuting ? "bg-amber-400 animate-ping" : "bg-emerald-400"
                    }`}
                  />
                  <span>{isExecuting ? "Executing" : "Ready"}</span>
                </span>
              </div>
            </div>

            {homelabCircuitToast && (
              <div className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-amber-500/15 border border-amber-400/40 text-xs text-amber-200">
                <span>{homelabCircuitToast}</span>
                <button
                  type="button"
                  onClick={dismissHomelabToast}
                  className="text-[11px] font-mono underline hover:text-amber-100"
                >
                  Dismiss
                </button>
              </div>
            )}

            {/* Prompt Input Well */}
            <form onSubmit={handleSubmit} className="space-y-3">
              <div
                className={`relative nolan-neu-well p-3 border transition-all ${
                  isFocused
                    ? "border-[#00E5FF]/60 shadow-[inset_4px_4px_10px_rgba(0,0,0,0.85),0_0_12px_rgba(0,229,255,0.15)]"
                    : "border-white/5"
                }`}
              >
                <textarea
                  value={promptInput}
                  onChange={(e) => setPromptInput(e.target.value)}
                  onFocus={() => setIsFocused(true)}
                  onBlur={() => setIsFocused(false)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      handleSubmit(e);
                    }
                  }}
                  rows={3}
                  placeholder="Ask a question, delegate code refactoring, or dispatch a device command..."
                  className="w-full bg-transparent px-2 py-1 text-sm font-sans text-neutral-100 placeholder-neutral-500 focus:outline-none resize-none leading-relaxed"
                />

                {/* Footer Strip inside Input Well */}
                <div className="flex items-center justify-between gap-3 pt-2 mt-1 border-t border-white/5">
                  <button
                    type="button"
                    onClick={handleCaptureScreen}
                    className="px-2.5 py-1 rounded hover:bg-white/5 flex items-center gap-1.5 text-xs font-sans text-neutral-400 hover:text-neutral-200 transition-colors"
                    title="Capture active screen context"
                  >
                    <Camera className="w-3.5 h-3.5 text-neutral-400" />
                    <span>{screenOcrStatus || "Capture Screen"}</span>
                  </button>

                  <button
                    type="submit"
                    disabled={!promptInput.trim() && !isExecuting}
                    className="px-4 py-1.5 rounded bg-[#00E5FF] hover:bg-[#00E5FF]/90 text-neutral-950 font-sans font-semibold text-xs flex items-center gap-1.5 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
                  >
                    <Send className="w-3.5 h-3.5" />
                    <span>Send</span>
                  </button>
                </div>
              </div>

              {/* Quick Actions Deck */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 pt-1">
                {quickProtocols.map((macro, idx) => {
                  const Icon = macro.icon;
                  return (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => handleSuggestion(macro.prompt)}
                      className="group p-2.5 rounded bg-[#0E131C] hover:bg-[#151C28] border border-white/10 hover:border-[#00E5FF]/40 text-left transition-colors"
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-xs font-medium text-neutral-300 group-hover:text-[#00E5FF]">
                          {macro.tag}
                        </span>
                        <Icon className="w-3.5 h-3.5 text-neutral-500 group-hover:text-[#00E5FF] transition-colors" />
                      </div>
                      <p className="text-xs text-neutral-400 line-clamp-1">
                        {macro.prompt}
                      </p>
                    </button>
                  );
                })}
              </div>
            </form>
          </div>
        </section>

        {/* ========================================================= */}
        {/* CONTEXT STRIP (2 Equal Columns)                           */}
        {/* ========================================================= */}
        <section className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* Calendar Event Card */}
          <SpatialTiltCard maxTilt={2.5} className="nolan-brutal-card p-4 flex flex-col justify-between">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="p-2.5 rounded bg-[#00E5FF]/10 border border-[#00E5FF]/30 text-[#00E5FF]">
                  <Calendar className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-neutral-100">
                    Distributed Systems Architecture Review
                  </h3>
                  <p className="text-xs text-neutral-400 mt-0.5">
                    Today • 10:30 AM – 11:30 AM
                  </p>
                </div>
              </div>
              <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-white/10 text-neutral-300 shrink-0">
                In 45m
              </span>
            </div>
          </SpatialTiltCard>

          {/* Academic Assignment Card */}
          <SpatialTiltCard maxTilt={2.5} className="nolan-brutal-card p-4 flex flex-col justify-between">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="p-2.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-400">
                  <GraduationCap className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-neutral-100">
                    {nearestAssignment?.title || "Lab 3: Socket Programming & TCP Handshake"}
                  </h3>
                  <p className="text-xs text-neutral-400 mt-0.5">
                    Due {nearestAssignment?.due || "Tomorrow, 11:59 PM"} • 100 pts
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setActiveRoute("study")}
                className="text-xs font-sans px-2.5 py-1 rounded bg-white/10 hover:bg-white/20 text-neutral-200 flex items-center gap-1 transition-colors shrink-0"
              >
                <span>Study</span>
                <ArrowRight className="w-3 h-3" />
              </button>
            </div>
          </SpatialTiltCard>
        </section>

        {/* ========================================================= */}
        {/* APPROVAL ALERT (When pending gates exist)                 */}
        {/* ========================================================= */}
        {pendingGates.length > 0 && (
          <section className="p-4 rounded-lg border border-amber-500/40 bg-amber-500/10 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="p-2 bg-amber-500/20 border border-amber-500/40 rounded text-amber-400">
                <ShieldAlert className="w-5 h-5 animate-pulse shrink-0" />
              </div>
              <div>
                <h3 className="font-sans font-semibold text-sm text-neutral-100">
                  Approval Required: Tier {pendingGates[0].tier}
                </h3>
                <p className="text-xs text-neutral-300 mt-0.5 font-mono">
                  {pendingGates[0].explanation} ({pendingGates[0].mcp_server} • {pendingGates[0].tool_name})
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 self-end sm:self-center shrink-0">
              <button
                type="button"
                onClick={() => {
                  void resolveGate(pendingGates[0].gate_id, "APPROVED").catch((err) =>
                    console.error("Failed to approve gate:", err)
                  );
                }}
                className="px-3.5 py-1.5 rounded bg-amber-400 hover:bg-amber-300 text-neutral-950 font-sans font-semibold text-xs transition-colors"
              >
                Approve
              </button>
              <button
                type="button"
                onClick={() => setApprovalModalGate(pendingGates[0])}
                className="px-3 py-1.5 bg-neutral-800 hover:bg-neutral-700 text-neutral-200 border border-neutral-700 text-xs rounded font-medium transition-colors"
              >
                Review
              </button>
            </div>
          </section>
        )}

        {/* ========================================================= */}
        {/* LOWER SPLIT: TASK FEED (7) & ENVIRONMENT (5)              */}
        {/* ========================================================= */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* Left: Task Execution Feed (7 Columns) */}
          <div className="lg:col-span-7 nolan-brutal-card p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <h3 className="font-sans font-bold text-sm text-neutral-100">
                Recent Tasks
              </h3>
              <button
                type="button"
                onClick={() => setActiveRoute("runs")}
                className="text-xs text-[#00E5FF] hover:underline flex items-center gap-1 font-medium"
              >
                <span>View all</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="space-y-2.5">
              {taskHistory.slice(0, 4).map((task) => {
                const isGatedTask = task.status === "PAUSED_AT_GATE";
                const isCompleted = task.status === "COMPLETED";

                return (
                  <div
                    key={task.id}
                    className={`p-3 rounded bg-[#0A0E15] border transition-colors ${
                      isGatedTask
                        ? "border-amber-500/50 bg-amber-500/5"
                        : "border-white/10 hover:border-white/20"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2 mb-1 flex-wrap">
                          <span
                            className={`text-[10px] font-mono px-2 py-0.5 rounded font-medium border ${
                              isCompleted
                                ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30"
                                : isGatedTask
                                ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
                                : "bg-[#00E5FF]/15 text-[#00E5FF] border-[#00E5FF]/30"
                            }`}
                          >
                            {task.status}
                          </span>
                          <span className="text-[10px] font-mono text-neutral-500">
                            #{task.id.slice(0, 7)}
                          </span>
                        </div>

                        <p className="text-xs font-sans text-neutral-200 line-clamp-2">
                          {task.prompt}
                        </p>
                      </div>

                      <div className="text-right shrink-0 flex flex-col items-end gap-1">
                        <span className="font-mono text-xs text-neutral-400">
                          {task.execution_time_ms.toFixed(0)}ms
                        </span>
                        <span className="text-[10px] font-mono text-neutral-500">
                          {new Date(task.created_at).toLocaleTimeString()}
                        </span>
                      </div>
                    </div>

                    {isGatedTask && (
                      <div className="mt-2.5 pt-2 border-t border-white/10 flex items-center justify-between">
                        <span className="text-[11px] text-amber-300">
                          Awaiting authorization
                        </span>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              const matchingGate = pendingGates.find((g) => g.dag_id === task.id) || pendingGates[0];
                              if (matchingGate) {
                                void resolveGate(matchingGate.gate_id, "APPROVED").catch((err) =>
                                  console.error("Failed to approve gate:", err)
                                );
                              }
                            }}
                            className="px-2.5 py-1 rounded bg-amber-400 hover:bg-amber-300 text-neutral-950 text-xs font-semibold"
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              const matchingGate = pendingGates.find((g) => g.dag_id === task.id) || pendingGates[0];
                              if (matchingGate) setApprovalModalGate(matchingGate);
                            }}
                            className="px-2 py-1 rounded bg-white/10 hover:bg-white/15 text-neutral-300 text-xs"
                          >
                            Review
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Right: Environment Deck (5 Columns) */}
          <div className="lg:col-span-5 nolan-brutal-card p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <h3 className="font-sans font-bold text-sm text-neutral-100">
                Environment
              </h3>
              <button
                type="button"
                onClick={() => setActiveRoute("environment")}
                className="text-xs text-[#00E5FF] hover:underline flex items-center gap-1 font-medium"
              >
                <span>Controls</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>

            {/* Presets */}
            <div className="space-y-2">
              {/* Scene Pad 1: Deep Sprint */}
              <div
                onClick={() => {
                  setActiveSceneId("DEEP_SPRINT");
                  triggerProtocol("PROTOCOL_02_DEEP_SPRINT");
                  updateLighting({ kelvin: 5000, brightness_pct: 80 });
                }}
                className={`p-3 rounded-lg border transition-colors cursor-pointer flex items-center justify-between ${
                  activeSceneId === "DEEP_SPRINT"
                    ? "bg-[#00E5FF]/10 border-[#00E5FF]/40 text-neutral-100"
                    : "bg-[#0E131C] border-white/10 hover:border-white/20 text-neutral-300"
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <Flame className="w-4 h-4 text-[#00E5FF]" />
                  <div>
                    <h4 className="font-medium text-xs text-neutral-100">
                      Deep Sprint
                    </h4>
                    <p className="text-[11px] text-neutral-400">
                      5000K Neutral • 80%
                    </p>
                  </div>
                </div>

                <span
                  className={`text-[10px] font-mono px-2 py-0.5 rounded ${
                    activeSceneId === "DEEP_SPRINT"
                      ? "bg-[#00E5FF]/20 text-[#00E5FF] font-semibold"
                      : "text-neutral-500"
                  }`}
                >
                  {activeSceneId === "DEEP_SPRINT" ? "Active" : "Ready"}
                </span>
              </div>

              {/* Scene Pad 2: Cinema 6500K */}
              <div
                onClick={() => {
                  setActiveSceneId("CINEMA_6500K");
                  updateLighting({ kelvin: 6500, brightness_pct: 18 });
                }}
                className={`p-3 rounded-lg border transition-colors cursor-pointer flex items-center justify-between ${
                  activeSceneId === "CINEMA_6500K"
                    ? "bg-[#8AE2FF]/10 border-[#8AE2FF]/40 text-neutral-100"
                    : "bg-[#0E131C] border-white/10 hover:border-white/20 text-neutral-300"
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <Sun className="w-4 h-4 text-[#8AE2FF]" />
                  <div>
                    <h4 className="font-medium text-xs text-neutral-100">
                      Cinema 6500K
                    </h4>
                    <p className="text-[11px] text-neutral-400">
                      Bias Reference • 18%
                    </p>
                  </div>
                </div>

                <span
                  className={`text-[10px] font-mono px-2 py-0.5 rounded ${
                    activeSceneId === "CINEMA_6500K"
                      ? "bg-[#8AE2FF]/20 text-[#8AE2FF] font-semibold"
                      : "text-neutral-500"
                  }`}
                >
                  {activeSceneId === "CINEMA_6500K" ? "Active" : "Ready"}
                </span>
              </div>

              {/* Scene Pad 3: Night Protocol */}
              <div
                onClick={() => {
                  setActiveSceneId("NIGHT_PROTOCOL");
                  updateLighting({ kelvin: 2200, brightness_pct: 15 });
                }}
                className={`p-3 rounded-lg border transition-colors cursor-pointer flex items-center justify-between ${
                  activeSceneId === "NIGHT_PROTOCOL"
                    ? "bg-[#FF9E3D]/10 border-[#FF9E3D]/40 text-neutral-100"
                    : "bg-[#0E131C] border-white/10 hover:border-white/20 text-neutral-300"
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <Moon className="w-4 h-4 text-[#FF9E3D]" />
                  <div>
                    <h4 className="font-medium text-xs text-neutral-100">
                      Night Protocol
                    </h4>
                    <p className="text-[11px] text-neutral-400">
                      2200K Warm Amber • 15%
                    </p>
                  </div>
                </div>

                <span
                  className={`text-[10px] font-mono px-2 py-0.5 rounded ${
                    activeSceneId === "NIGHT_PROTOCOL"
                      ? "bg-[#FF9E3D]/20 text-[#FF9E3D] font-semibold"
                      : "text-neutral-500"
                  }`}
                >
                  {activeSceneId === "NIGHT_PROTOCOL" ? "Active" : "Ready"}
                </span>
              </div>

              {/* Brightness Slider */}
              <div className="pt-2 border-t border-white/10 space-y-1.5">
                <div className="flex items-center justify-between text-xs text-neutral-400">
                  <span className="flex items-center gap-1">
                    <Sliders className="w-3.5 h-3.5 text-neutral-400" /> Brightness
                  </span>
                  <span className="text-[#00E5FF] font-mono font-medium">{masterBrightness}%</span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={masterBrightness}
                  onChange={(e) => {
                    const val = parseInt(e.target.value, 10);
                    setMasterBrightness(val);
                    updateLighting({ brightness_pct: val });
                  }}
                  className="w-full accent-[#00E5FF] cursor-pointer h-1.5 bg-black/60 rounded-lg appearance-none"
                />
              </div>

              {/* Home Lab Queue & Thermal Widget */}
              <div
                aria-label="Home Lab Queue and Thermals"
                className="pt-3 border-t border-white/10 space-y-2"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-mono text-neutral-300 flex items-center gap-1.5">
                    <Cpu className="w-3.5 h-3.5 text-[#00E5FF]" aria-hidden="true" />
                    Home Lab Queue &amp; Thermals
                  </span>
                  <button
                    type="button"
                    onClick={() => setActiveRoute("agents")}
                    className="text-[11px] font-mono text-[#00E5FF] hover:underline"
                  >
                    Configure
                  </button>
                </div>
                <div className="grid grid-cols-3 gap-2 text-[11px] font-mono">
                  <div className="p-2 rounded bg-[#0E131C] border border-white/10">
                    <span className="text-[9px] text-neutral-500 block">Queue</span>
                    <span className="text-neutral-200">{homelabStatus?.queue_depth ?? 0} / 4</span>
                  </div>
                  <div className="p-2 rounded bg-[#0E131C] border border-white/10">
                    <span className="text-[9px] text-neutral-500 block">CPU / GPU °C</span>
                    <span className="text-neutral-200">
                      {homelabStatus?.cpu_temp_c ?? "—"} / {homelabStatus?.gpu_temp_c ?? "—"}
                    </span>
                  </div>
                  <div className="p-2 rounded bg-[#0E131C] border border-white/10">
                    <span className="text-[9px] text-neutral-500 block">RAM / VRAM</span>
                    <span className="text-neutral-200">
                      {homelabStatus ? `${homelabStatus.ram_used_pct}%/${homelabStatus.vram_used_pct}%` : "0%/0%"}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
