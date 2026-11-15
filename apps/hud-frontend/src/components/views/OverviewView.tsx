"use client";

import React, { useState } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import {
  Send,
  Mic,
  Camera,
  Paperclip,
  Sparkles,
  Calendar,
  GraduationCap,
  AlertTriangle,
  CheckCircle2,
  Clock,
  ArrowRight,
  Flame,
  Sun,
  Moon,
  Layers,
  ChevronRight,
  ShieldAlert,
} from "lucide-react";

export function OverviewView() {
  const {
    sendCommand,
    setActiveRoute,
    taskHistory,
    pendingGates,
    setApprovalModalGate,
    triggerProtocol,
    updateLighting,
    lighting,
    academicCourses,
  } = useJarvisHudStore();

  const [promptInput, setPromptInput] = useState("");
  const [screenOcrStatus, setScreenOcrStatus] = useState<string | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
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
        setScreenOcrStatus("Screen captured ✓");
        sendCommand(`Inspect this screen error: ${data.ocr_text || "active window context"}`);
        setTimeout(() => setScreenOcrStatus(null), 3000);
      }
    } catch (e) {
      console.error("Screen capture error:", e);
    }
  };

  const suggestions = [
    "Dim desk to 30% and inspect Canvas rubric for CSE 3461",
    "Audit DPAPI keyring for unredacted credentials",
    "Review Git diff and prepare commit",
    "Start Deep Sprint protocol with GlazeWM 65/35 tile",
  ];

  // Nearest assignment from loaded courses
  const nearestAssignment = academicCourses[0]?.assignments[0];

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12 font-sans">
      {/* 1. Primary Action: Roomy Command Composer */}
      <section className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 shadow-md space-y-4">
        <div>
          <h2 className="text-xl font-sans font-bold text-neutral-100 tracking-tight">
            What would you like to do?
          </h2>
          <p className="text-sm text-neutral-400 mt-1">
            Delegate instructions to Hydrogen, specialized AI models, and local MCP connectors.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="relative rounded-xl bg-jarvis-surface border border-jarvis-border focus-within:border-jarvis-cyan/70 focus-within:ring-1 focus-within:ring-jarvis-cyan/30 transition-all">
            <textarea
              value={promptInput}
              onChange={(e) => setPromptInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSubmit(e);
                }
              }}
              rows={3}
              placeholder="E.g., Ingest the latest Canvas rubric for CSE 3461, scaffold TCP socket server in Claude, and set desk lights to 5000K..."
              className="w-full bg-transparent px-4 py-3 text-sm text-neutral-100 placeholder-neutral-500 focus:outline-none resize-none leading-relaxed"
            />

            <div className="flex items-center justify-between px-3 py-2 border-t border-jarvis-border/50 bg-jarvis-panel/40">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={handleCaptureScreen}
                  className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-jarvis-card hover:bg-jarvis-border/80 border border-jarvis-border text-xs font-mono text-neutral-300 transition-colors"
                  title="Capture Screen Context (OCR)"
                >
                  <Camera className="w-3.5 h-3.5 text-jarvis-gold" />
                  <span>{screenOcrStatus || "Screen OCR"}</span>
                </button>
              </div>

              <div className="flex items-center gap-2">
                <span className="text-[11px] font-mono text-neutral-500 hidden sm:inline">
                  Enter to send • Shift+Enter for new line
                </span>
                <button
                  type="submit"
                  disabled={!promptInput.trim()}
                  className="flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-jarvis-cyan hover:bg-jarvis-cyan/90 disabled:opacity-40 disabled:cursor-not-allowed text-neutral-950 font-sans font-semibold text-xs transition-colors shadow-sm"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>Execute</span>
                </button>
              </div>
            </div>
          </div>

          {/* Contextual Suggestion Chips */}
          <div className="flex items-center gap-2 flex-wrap pt-1">
            <span className="text-xs font-sans text-neutral-500 flex items-center gap-1">
              <Sparkles className="w-3.5 h-3.5 text-jarvis-cyan" /> Suggestions:
            </span>
            {suggestions.map((s, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => handleSuggestion(s)}
                className="text-xs font-sans px-3 py-1 rounded-full bg-jarvis-surface hover:bg-jarvis-card border border-jarvis-border text-neutral-300 hover:text-neutral-100 transition-colors text-left"
              >
                {s}
              </button>
            ))}
          </div>
        </form>
      </section>

      {/* 2. Compact Today Strip */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Next Calendar Event */}
        <div className="p-4 rounded-xl bg-jarvis-panel border border-jarvis-border/70 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-jarvis-cyan/10 border border-jarvis-cyan/30 text-jarvis-cyan">
              <Calendar className="w-4 h-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-sans font-semibold text-neutral-200">
                  Distributed Systems Architecture Review
                </span>
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-jarvis-card text-neutral-400 border border-jarvis-border">
                  Google Calendar
                </span>
              </div>
              <p className="text-xs text-neutral-400 font-mono mt-0.5">Today • 10:30 AM – 11:30 AM</p>
            </div>
          </div>
          <span className="text-xs font-mono text-emerald-400 font-medium">In 45m</span>
        </div>

        {/* Nearest Due Academic Assignment */}
        <div className="p-4 rounded-xl bg-jarvis-panel border border-jarvis-border/70 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-400">
              <GraduationCap className="w-4 h-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-sans font-semibold text-neutral-200">
                  {nearestAssignment?.title || "Lab 3: Socket Programming & TCP Handshake"}
                </span>
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-jarvis-card text-neutral-400 border border-jarvis-border">
                  Canvas LMS
                </span>
              </div>
              <p className="text-xs text-neutral-400 font-mono mt-0.5">
                Due {nearestAssignment?.due || "Tomorrow, 11:59 PM"} • 100 pts
              </p>
            </div>
          </div>
          <button
            onClick={() => setActiveRoute("study")}
            className="text-xs font-mono text-jarvis-cyan hover:underline flex items-center gap-1"
          >
            Study <ArrowRight className="w-3 h-3" />
          </button>
        </div>
      </section>

      {/* 3. Blocking Approval Alert (Only shown when pending gates exist!) */}
      {pendingGates.length > 0 && (
        <section className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/40 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <ShieldAlert className="w-5 h-5 text-amber-400 animate-pulse shrink-0" />
            <div>
              <h3 className="font-sans font-semibold text-sm text-neutral-100">
                Action requires your explicit authorization
              </h3>
              <p className="text-xs text-neutral-300 mt-0.5 font-sans">
                {pendingGates[0].explanation} ({pendingGates[0].mcp_server} • Tier {pendingGates[0].tier})
              </p>
            </div>
          </div>
          <button
            onClick={() => setApprovalModalGate(pendingGates[0])}
            className="px-4 py-1.5 rounded-lg bg-amber-400 hover:bg-amber-300 text-neutral-950 font-sans font-semibold text-xs shadow-sm transition-colors"
          >
            Review & resolve
          </button>
        </section>
      )}

      {/* 4. Active Work & Recent Completions */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Active Work / Recent Executions (2 Cols) */}
        <div className="lg:col-span-2 p-5 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
          <div className="flex items-center justify-between border-b border-jarvis-border/60 pb-3">
            <div>
              <h3 className="font-sans font-bold text-sm text-neutral-100">Recent Task Executions</h3>
              <p className="text-xs text-neutral-400 mt-0.5">Authoritative DAG runs recorded by Hydrogen</p>
            </div>
            <button
              onClick={() => setActiveRoute("runs")}
              className="text-xs font-mono text-jarvis-cyan hover:underline flex items-center gap-1"
            >
              View all runs <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="space-y-2.5">
            {taskHistory.slice(0, 3).map((task) => (
              <div
                key={task.id}
                onClick={() => setActiveRoute("runs")}
                className="p-3.5 rounded-xl bg-jarvis-surface hover:bg-jarvis-card border border-jarvis-border/60 cursor-pointer transition-colors flex items-center justify-between gap-4"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <span
                      className={`text-[9px] font-mono px-1.5 py-0.5 rounded font-bold ${
                        task.status === "COMPLETED"
                          ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                          : "bg-jarvis-cyan/15 text-jarvis-cyan border border-jarvis-cyan/30"
                      }`}
                    >
                      {task.status}
                    </span>
                    <span className="text-[11px] font-mono text-neutral-400">{task.id}</span>
                  </div>
                  <p className="text-xs font-sans text-neutral-200 truncate">{task.prompt}</p>
                </div>

                <div className="text-right shrink-0">
                  <span className="font-mono text-xs text-neutral-300">
                    {task.node_count} nodes • {task.execution_time_ms.toFixed(0)}ms
                  </span>
                  <p className="text-[10px] font-mono text-neutral-500">
                    {new Date(task.created_at).toLocaleTimeString()}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Quick Verified Environment Scenes (1 Col) */}
        <div className="p-5 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
          <div className="flex items-center justify-between border-b border-jarvis-border/60 pb-3">
            <div>
              <h3 className="font-sans font-bold text-sm text-neutral-100">Environment Scenes</h3>
              <p className="text-xs text-neutral-400 mt-0.5">Verified IoT context automation</p>
            </div>
            <button
              onClick={() => setActiveRoute("environment")}
              className="text-xs font-mono text-jarvis-cyan hover:underline flex items-center gap-1"
            >
              Controls <ChevronRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="space-y-2.5">
            {/* Deep Sprint */}
            <div className="p-3 rounded-xl bg-jarvis-surface border border-jarvis-border/60 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <Flame className="w-4 h-4 text-jarvis-cyan" />
                <div>
                  <h4 className="font-sans font-semibold text-xs text-neutral-200">Deep Sprint</h4>
                  <p className="text-[11px] font-mono text-neutral-400">5000K Neutral • 80% Brightness</p>
                </div>
              </div>
              <button
                onClick={() => triggerProtocol("PROTOCOL_02_DEEP_SPRINT")}
                className="px-2.5 py-1 rounded-md bg-jarvis-panel hover:bg-jarvis-border text-xs font-mono text-jarvis-cyan border border-jarvis-cyan/30 transition-colors"
              >
                Apply
              </button>
            </div>

            {/* Cinema 6500K */}
            <div className="p-3 rounded-xl bg-jarvis-surface border border-jarvis-border/60 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <Sun className="w-4 h-4 text-jarvis-gold" />
                <div>
                  <h4 className="font-sans font-semibold text-xs text-neutral-200">Cinema 6500K</h4>
                  <p className="text-[11px] font-mono text-neutral-400">Reference Bias • 10% Brightness</p>
                </div>
              </div>
              <button
                onClick={() => updateLighting({ kelvin: 6500, brightness_pct: 10 })}
                className="px-2.5 py-1 rounded-md bg-jarvis-panel hover:bg-jarvis-border text-xs font-mono text-jarvis-gold border border-jarvis-gold/30 transition-colors"
              >
                Apply
              </button>
            </div>

            {/* Night Protocol */}
            <div className="p-3 rounded-xl bg-jarvis-surface border border-jarvis-border/60 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <Moon className="w-4 h-4 text-amber-400" />
                <div>
                  <h4 className="font-sans font-semibold text-xs text-neutral-200">Night Protocol</h4>
                  <p className="text-[11px] font-mono text-neutral-400">2200K Warm Amber • 15%</p>
                </div>
              </div>
              <button
                onClick={() => updateLighting({ kelvin: 2200, brightness_pct: 15 })}
                className="px-2.5 py-1 rounded-md bg-jarvis-panel hover:bg-jarvis-border text-xs font-mono text-amber-400 border border-amber-500/30 transition-colors"
              >
                Apply
              </button>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
