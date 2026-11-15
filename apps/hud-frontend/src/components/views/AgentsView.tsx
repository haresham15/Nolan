"use client";

import React from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { Cpu, ShieldCheck, Zap, Activity, Coins, ArrowRight, CheckCircle2 } from "lucide-react";

export function AgentsView() {
  const { modelMetrics } = useJarvisHudStore();

  const totalTokens = Object.values(modelMetrics).reduce((acc, m) => acc + m.tokens_used, 0);
  const estimatedCost = (totalTokens * 0.000003).toFixed(4); // blended estimate

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12 font-sans select-none">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-jarvis-border/70">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-xs font-mono text-jarvis-cyan px-2 py-0.5 rounded bg-jarvis-cyan/10 border border-jarvis-cyan/30 font-semibold">
              Hydrogen Multi-Model Matrix
            </span>
            <span className="text-xs font-mono text-neutral-400">Zero Cloud API Keys Required</span>
          </div>
          <h2 className="text-xl font-bold text-neutral-100 tracking-tight">
            AI Agents, Models & Usage Ledger
          </h2>
          <p className="text-sm text-neutral-400 mt-0.5">
            Model Context Protocol delegation across local authenticated CLI sessions (`agy` & `claude`)
          </p>
        </div>

        {/* Total Cost & Token Stats */}
        <div className="flex items-center gap-3">
          <div className="px-3.5 py-1.5 rounded-xl bg-jarvis-panel border border-jarvis-border">
            <span className="text-[10px] font-mono text-neutral-400 block">Total Tokens</span>
            <span className="text-sm font-mono font-bold text-jarvis-cyan">
              {totalTokens.toLocaleString()} tok
            </span>
          </div>
          <div className="px-3.5 py-1.5 rounded-xl bg-jarvis-panel border border-jarvis-border">
            <span className="text-[10px] font-mono text-neutral-400 block">Estimated Cost</span>
            <span className="text-sm font-mono font-bold text-emerald-400">
              ${estimatedCost}
            </span>
          </div>
        </div>
      </div>

      {/* Models Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {Object.entries(modelMetrics).map(([key, model]) => (
          <div
            key={key}
            className="p-5 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-3"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span
                  className={`w-2.5 h-2.5 rounded-full ${
                    model.status === "ONLINE"
                      ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]"
                      : "bg-neutral-500"
                  }`}
                />
                <h3 className="font-sans font-bold text-sm text-neutral-100">{model.name}</h3>
              </div>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-jarvis-surface text-neutral-300 border border-jarvis-border">
                {model.status}
              </span>
            </div>

            <p className="text-xs text-neutral-300 font-sans">{model.role}</p>

            <div className="pt-2 border-t border-jarvis-border/50 grid grid-cols-2 gap-2 text-xs font-mono">
              <div>
                <span className="text-[10px] text-neutral-500 block">Avg Latency</span>
                <span className="text-jarvis-cyan font-bold">{model.latency_ms}ms</span>
              </div>
              <div>
                <span className="text-[10px] text-neutral-500 block">Tokens In/Out</span>
                <span className="text-neutral-200 font-bold">{model.tokens_used.toLocaleString()}</span>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Model-as-MCP Architecture Invariant Card */}
      <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-2">
        <div className="flex items-center gap-2 text-jarvis-cyan font-bold text-sm">
          <ShieldCheck className="w-4 h-4" />
          <span>Model-as-MCP Architecture Active</span>
        </div>
        <p className="text-xs text-neutral-300 leading-relaxed font-sans">
          J.A.R.V.I.S. delegates directly to your authenticated local <span className="font-mono text-jarvis-cyan">agy</span> (Google Antigravity) and <span className="font-mono text-jarvis-cyan">claude</span> CLI binaries via Model Context Protocol JSON-RPC bridges. No unencrypted cloud API keys are required in local project files.
        </p>
      </div>
    </div>
  );
}
