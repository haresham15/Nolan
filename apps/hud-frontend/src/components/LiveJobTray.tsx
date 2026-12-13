"use client";

import React from "react";
import { CheckCircle2, Clock, Loader2, ShieldAlert, Volume2, XCircle } from "lucide-react";
import { LiveJobItem, useNolanHudStore } from "@/store/hudStore";

interface LiveJobTrayProps {
  compact?: boolean;
  onResolveGate?: (gateId: string, resolution: "APPROVED" | "DENIED") => void;
}

const STATUS_STYLE: Record<LiveJobItem["status"], { label: string; badge: string }> = {
  QUEUED: { label: "QUEUED", badge: "text-cyan-300 border-cyan-500/40 bg-cyan-500/10" },
  RUNNING: { label: "RUNNING", badge: "text-amber-200 border-amber-400/50 bg-amber-500/15" },
  WAITING_APPROVAL: { label: "GATE", badge: "text-red-200 border-red-500/60 bg-red-500/20" },
  COMPLETED: { label: "DONE", badge: "text-emerald-300 border-emerald-500/40 bg-emerald-500/10" },
  FAILED: { label: "FAILED", badge: "text-red-300 border-red-500/50 bg-red-500/15" },
};

function JobStatusIcon({ status }: { status: LiveJobItem["status"] }) {
  if (status === "RUNNING" || status === "QUEUED") {
    return <Loader2 className="w-3.5 h-3.5 text-amber-400 animate-spin shrink-0" aria-hidden="true" />;
  }
  if (status === "WAITING_APPROVAL") {
    return <ShieldAlert className="w-3.5 h-3.5 text-red-400 shrink-0" aria-hidden="true" />;
  }
  if (status === "FAILED") {
    return <XCircle className="w-3.5 h-3.5 text-red-400 shrink-0" aria-hidden="true" />;
  }
  return <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" aria-hidden="true" />;
}

export function LiveJobTray({ compact = false, onResolveGate }: LiveJobTrayProps) {
  const { liveJobs, narrateLiveJob, resolveGate } = useNolanHudStore();
  const visibleJobs = liveJobs.slice(0, compact ? 4 : 8);

  const handleGate = async (gateId: string, resolution: "APPROVED" | "DENIED") => {
    if (onResolveGate) {
      onResolveGate(gateId, resolution);
      return;
    }
    await resolveGate(gateId, resolution);
  };

  return (
    <section
      aria-label="Live background jobs"
      className="rounded-xl bg-jarvis-panel/90 border border-jarvis-border/80 p-3 flex flex-col gap-2"
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          <Clock className="w-3.5 h-3.5 text-cyan-400" aria-hidden="true" />
          <h2 className="text-[11px] font-mono uppercase tracking-wider text-neutral-300">
            Live Job Tray ({liveJobs.length})
          </h2>
        </div>
        <span className="text-[10px] font-mono text-neutral-500">Async Neon Queue</span>
      </div>

      {visibleJobs.length === 0 ? (
        <p className="text-[11px] text-neutral-500 py-1">
          No background voice jobs dispatched yet.
        </p>
      ) : (
        <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
          {visibleJobs.map((job) => {
            const style = STATUS_STYLE[job.status] || STATUS_STYLE.QUEUED;
            return (
              <div
                key={job.job_id}
                className="p-2.5 rounded-lg bg-jarvis-surface/80 border border-jarvis-border/60 space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 min-w-0">
                    <JobStatusIcon status={job.status} />
                    <span className="text-[10px] font-mono text-neutral-400 truncate">
                      {job.job_id} · {job.domain}
                    </span>
                  </div>
                  <span className={`px-1.5 py-0.5 rounded border text-[9px] font-mono ${style.badge}`}>
                    {style.label}
                  </span>
                </div>

                <p className="text-xs text-neutral-200 line-clamp-2 leading-snug">{job.goal}</p>

                {job.summary && (
                  <p className="text-[11px] text-neutral-400 line-clamp-2 leading-snug">{job.summary}</p>
                )}

                <div className="flex items-center justify-between gap-2 pt-0.5">
                  <span className="text-[10px] font-mono text-neutral-500">
                    {job.latency_ms ? `${Math.round(job.latency_ms)}ms` : "active"}
                  </span>

                  <div className="flex items-center gap-1.5">
                    {job.status === "WAITING_APPROVAL" && job.pending_gate_id && (
                      <>
                        <button
                          type="button"
                          onClick={() => void handleGate(job.pending_gate_id!, "APPROVED")}
                          className="px-2 py-0.5 rounded bg-emerald-500/20 border border-emerald-500/50 text-[10px] font-mono text-emerald-200 hover:bg-emerald-500/30"
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleGate(job.pending_gate_id!, "DENIED")}
                          className="px-2 py-0.5 rounded bg-red-500/20 border border-red-500/50 text-[10px] font-mono text-red-200 hover:bg-red-500/30"
                        >
                          Deny
                        </button>
                      </>
                    )}
                    {(job.status === "COMPLETED" || job.status === "FAILED") && (
                      <button
                        type="button"
                        onClick={() => void narrateLiveJob(job.job_id)}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-jarvis-panel border border-jarvis-border text-[10px] font-mono text-neutral-300 hover:text-amber-200"
                      >
                        <Volume2 className="w-3 h-3" aria-hidden="true" />
                        Narrate
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
