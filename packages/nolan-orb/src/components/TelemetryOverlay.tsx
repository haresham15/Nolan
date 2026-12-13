"use client";

import React from "react";
import { AlertTriangle, Check, Cpu, Eye, Mic, ShieldAlert, X } from "lucide-react";
import { NolanVisualState, OrbitingWorkerNode, PendingOrbApproval } from "../types";

export interface TelemetryOverlayProps {
  state: NolanVisualState;
  planGoal?: string | null;
  workers: OrbitingWorkerNode[];
  pendingApproval?: PendingOrbApproval | null;
  onResolveApproval?: (gateId: string, resolution: "APPROVED" | "DENIED") => void;
}

const STATE_BADGE: Record<NolanVisualState, { label: string; cls: string }> = {
  IDLE: { label: "IDLE · STANDBY", cls: "text-amber-300 border-amber-500/40 bg-amber-500/10" },
  LISTENING: { label: "LISTENING · MIC LIVE", cls: "text-amber-100 border-amber-300/60 bg-amber-400/20" },
  THINKING: { label: "NEON ORCHESTRATING", cls: "text-amber-200 border-amber-400/60 bg-amber-500/20" },
  DISPATCHED_LOCAL: { label: "DISPATCHED · BACKGROUND", cls: "text-cyan-200 border-cyan-400/60 bg-cyan-500/20" },
  SPEAKING: { label: "SPEAKING · 24KHZ LIVE", cls: "text-yellow-100 border-amber-300/70 bg-amber-400/25" },
  INSPECTING_PAGE: { label: "INSPECTING DIA TAB", cls: "text-sky-200 border-sky-400/60 bg-sky-500/20" },
  APPROVAL_REQUIRED: { label: "CONFIRMATION REQUIRED", cls: "text-red-200 border-red-500/70 bg-red-500/25" },
};

export function TelemetryOverlay({
  state,
  planGoal,
  workers,
  pendingApproval,
  onResolveApproval,
}: TelemetryOverlayProps) {
  const badge = STATE_BADGE[state] || STATE_BADGE.IDLE;
  const activeWorkers = workers.filter((w) => w.status !== "COMPLETED" && w.status !== "FAILED");

  return (
    <div className="pointer-events-none flex flex-col justify-between h-full p-4 select-none">
      {/* Top State + Active Neon Plan Pill */}
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className={`inline-flex items-center gap-2 px-3 py-1 rounded-full border text-[11px] font-mono tracking-wider backdrop-blur-md ${badge.cls}`}>
          {state === "INSPECTING_PAGE" ? (
            <Eye className="w-3.5 h-3.5" aria-hidden="true" />
          ) : state === "APPROVAL_REQUIRED" ? (
            <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
          ) : state === "LISTENING" ? (
            <Mic className="w-3.5 h-3.5" aria-hidden="true" />
          ) : (
            <Cpu className="w-3.5 h-3.5" aria-hidden="true" />
          )}
          <span>{badge.label}</span>
        </div>

        {planGoal && (
          <div className="max-w-sm px-3 py-1 rounded-lg bg-black/55 border border-amber-500/30 backdrop-blur-md text-[11px] font-mono text-amber-100/90 truncate">
            NEON PLAN: {planGoal}
          </div>
        )}
      </div>

      {/* Bottom Active Orbiting Hydrogen Workers + HITL Approval Bar */}
      <div className="space-y-2.5">
        {pendingApproval && (
          <div
            role="alert"
            className="pointer-events-auto p-3 rounded-xl bg-red-950/80 border border-red-500/70 backdrop-blur-xl flex flex-col sm:flex-row sm:items-center justify-between gap-3"
          >
            <div className="flex items-start gap-2.5 min-w-0">
              <AlertTriangle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" aria-hidden="true" />
              <div className="min-w-0">
                <div className="text-xs font-mono font-semibold text-red-200">
                  Tier {pendingApproval.tier} Action · {pendingApproval.toolName}
                </div>
                <p className="text-xs text-red-100/80 truncate">{pendingApproval.explanation}</p>
              </div>
            </div>
            {onResolveApproval && (
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => onResolveApproval(pendingApproval.gateId, "APPROVED")}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-amber-400 text-neutral-950 font-mono text-xs font-semibold hover:bg-amber-300"
                >
                  <Check className="w-3.5 h-3.5" aria-hidden="true" />
                  Confirm
                </button>
                <button
                  type="button"
                  onClick={() => onResolveApproval(pendingApproval.gateId, "DENIED")}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-red-500/20 border border-red-400/50 text-red-200 font-mono text-xs hover:bg-red-500/30"
                >
                  <X className="w-3.5 h-3.5" aria-hidden="true" />
                  Deny
                </button>
              </div>
            )}
          </div>
        )}

        {activeWorkers.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {activeWorkers.map((w) => (
              <div
                key={w.workerId}
                className="px-2.5 py-1 rounded-lg bg-black/60 border border-amber-500/35 backdrop-blur-md text-[11px] font-mono text-amber-100 flex items-center gap-2"
              >
                <span className="w-2 h-2 rounded-full bg-amber-400 animate-pulse" />
                <span className="font-semibold">{w.profile}</span>
                <span className="text-amber-300/80 truncate max-w-[160px]">
                  {w.lastTool ? `-> ${w.lastTool}` : w.label}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
