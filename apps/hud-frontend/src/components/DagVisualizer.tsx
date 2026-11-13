"use client";

import React from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { GitBranch, Clock, ArrowRight, ShieldAlert, CheckCircle2, Loader2 } from "lucide-react";

export function DagVisualizer() {
  const { currentDag } = useJarvisHudStore();

  if (!currentDag || currentDag.nodes.length === 0) {
    return (
      <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
        <div className="flex items-center gap-2 pb-3 border-b border-jarvis-border/40 mb-3">
          <GitBranch className="w-4 h-4 text-jarvis-cyan" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Hydrogen DAG Task Visualizer
          </span>
        </div>
        <div className="py-6 text-center text-xs font-mono text-neutral-500">
          Awaiting multi-agent decomposition... Send a prompt to observe live task execution.
        </div>
      </div>
    );
  }

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "COMPLETED":
        return (
          <span className="flex items-center gap-1 text-[10px] font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
            <CheckCircle2 className="w-3 h-3" /> COMPLETED
          </span>
        );
      case "RUNNING":
        return (
          <span className="flex items-center gap-1 text-[10px] font-mono text-jarvis-cyan bg-jarvis-cyan/10 px-2 py-0.5 rounded border border-jarvis-cyan/30 animate-pulse">
            <Loader2 className="w-3 h-3 animate-spin" /> RUNNING
          </span>
        );
      case "PAUSED_AT_GATE":
        return (
          <span className="flex items-center gap-1 text-[10px] font-mono text-amber-400 bg-amber-500/10 px-2 py-0.5 rounded border border-amber-500/30">
            <ShieldAlert className="w-3 h-3" /> PERMISSION GATE
          </span>
        );
      default:
        return (
          <span className="flex items-center gap-1 text-[10px] font-mono text-neutral-400 bg-jarvis-card px-2 py-0.5 rounded border border-jarvis-border">
            <Clock className="w-3 h-3" /> QUEUED
          </span>
        );
    }
  };

  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <GitBranch className="w-4 h-4 text-jarvis-cyan" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Hydrogen DAG Execution Pipeline
          </span>
        </div>
        <span className="text-[10px] font-mono text-neutral-400">
          Total Latency: {currentDag.execution_time_ms || 12}ms
        </span>
      </div>

      <div className="space-y-2">
        {currentDag.nodes.map((node, idx) => (
          <div
            key={node.node_id}
            className={`p-3 rounded-lg border transition-all ${
              node.status === "RUNNING"
                ? "bg-jarvis-cyan/5 border-jarvis-cyan/50 shadow-[0_0_12px_rgba(56,189,248,0.15)]"
                : node.status === "PAUSED_AT_GATE"
                ? "bg-amber-500/10 border-amber-500/40"
                : "bg-jarvis-card/70 border-jarvis-border/50"
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs font-semibold text-neutral-200">
                  {node.title}
                </span>
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-jarvis-surface text-jarvis-cyan border border-jarvis-border">
                  [{node.model_target}]
                </span>
              </div>
              {getStatusBadge(node.status)}
            </div>

            {node.output_result && (
              <div className="mt-2 p-2 rounded bg-jarvis-canvas/80 text-[11px] font-mono text-neutral-300 border border-jarvis-border/40 max-h-20 overflow-y-auto">
                {node.output_result}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
