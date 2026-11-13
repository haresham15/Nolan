"use client";

import React from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { Cpu, Zap, Lock, ShieldCheck } from "lucide-react";

export function TokenLedgerDock() {
  const { modelMetrics } = useJarvisHudStore();

  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <Cpu className="w-4 h-4 text-jarvis-cyan" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Model Roster & Token Ledger
          </span>
        </div>
        <span className="text-[10px] font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
          ROUTER: HYDROGEN &lt;80ms
        </span>
      </div>

      <div className="space-y-2.5">
        {Object.entries(modelMetrics).map(([key, metric]) => (
          <div
            key={key}
            className="flex items-center justify-between p-2.5 rounded-lg bg-jarvis-card/60 border border-jarvis-border/50 hover:border-jarvis-cyan/30 transition-colors"
          >
            <div className="flex flex-col">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs font-semibold text-neutral-200">
                  {metric.name}
                </span>
                <span className="text-[9px] font-mono px-1.5 py-0.2 rounded bg-jarvis-border/60 text-neutral-400">
                  {metric.role}
                </span>
              </div>
              <div className="flex items-center gap-3 mt-1 text-[11px] font-mono text-neutral-400">
                <span>Latency: <strong className="text-jarvis-cyan">{metric.latency_ms}ms</strong></span>
                <span>Tokens: <strong className="text-neutral-300">{metric.tokens_used.toLocaleString()}</strong></span>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span
                className={`w-2 h-2 rounded-full ${
                  metric.status === "ONLINE"
                    ? "bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.6)]"
                    : "bg-amber-400/80"
                }`}
                title={metric.status}
              />
              <button
                className="p-1 rounded bg-jarvis-surface hover:bg-jarvis-border text-neutral-400 hover:text-jarvis-cyan transition-colors"
                title="Override / Force Route to this model"
              >
                <Lock className="w-3 h-3" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
