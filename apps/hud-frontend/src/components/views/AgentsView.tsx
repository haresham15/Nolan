"use client";

import React, { useEffect } from "react";
import { HomelabRoutingPolicy, useNolanHudStore } from "@/store/hudStore";
import { RefreshCw, Server } from "lucide-react";

const ROUTING_POLICIES: { id: HomelabRoutingPolicy; label: string }[] = [
  { id: "LOCAL_FIRST", label: "Local First" },
  { id: "HYBRID_BALANCED", label: "Hybrid Balanced" },
  { id: "CLOUD_ONLY", label: "Cloud Only" },
];

export function AgentsView() {
  const {
    modelMetrics,
    tokenBudget,
    homelabStatus,
    fetchHomelabStatus,
    setHomelabRoutingPolicy,
  } = useNolanHudStore();

  useEffect(() => {
    void fetchHomelabStatus();
  }, [fetchHomelabStatus]);

  const totalTokens = Object.values(modelMetrics).reduce((acc, m) => acc + m.tokens_used, 0);
  const estimatedCost = (totalTokens * 0.000003).toFixed(4); // blended estimate
  const offloadPct = tokenBudget.local_offload_ratio_pct ?? 0;
  const usdSaved = tokenBudget.cost_usd_saved_today ?? 0;

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12 font-sans select-none">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-jarvis-border/70">
        <div>
          <h2 className="text-xl font-bold text-neutral-100 tracking-tight">
            Agents &amp; Models
          </h2>
        </div>

        {/* Total Cost & Token Stats */}
        <div className="flex items-center gap-3">
          <div className="px-3 py-1.5 rounded-lg bg-jarvis-panel border border-jarvis-border">
            <span className="text-[10px] text-neutral-400 block">Total Tokens</span>
            <span className="text-sm font-mono font-semibold text-jarvis-cyan">
              {totalTokens.toLocaleString()}
            </span>
          </div>
          <div className="px-3 py-1.5 rounded-lg bg-jarvis-panel border border-jarvis-border">
            <span className="text-[10px] text-neutral-400 block">Estimated Cost</span>
            <span className="text-sm font-mono font-semibold text-emerald-400">
              ${estimatedCost}
            </span>
          </div>
          <div className="px-3 py-1.5 rounded-lg bg-jarvis-panel border border-jarvis-border">
            <span className="text-[10px] text-neutral-400 block">Local Offload</span>
            <span className="text-sm font-mono font-semibold text-amber-300">
              {offloadPct}% (${usdSaved.toFixed(4)} saved)
            </span>
          </div>
        </div>
      </div>

      {/* Home Lab Qwen 35B Node & AetherGate Panel */}
      <section
        aria-label="Home Lab Qwen Node"
        className="p-5 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Server className="w-4 h-4 text-jarvis-cyan" aria-hidden="true" />
            <div>
              <h3 className="font-sans font-bold text-sm text-neutral-100">
                Home Lab Qwen Node &amp; AetherGate
              </h3>
              <p className="text-[11px] font-mono text-neutral-400">
                {homelabStatus?.endpoint || "http://127.0.0.1:8080"} · {homelabStatus?.active_model || "qwen-35b-local"}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`px-2 py-0.5 rounded border text-[10px] font-mono ${
                homelabStatus?.online && !homelabStatus?.circuit_open
                  ? "text-emerald-300 border-emerald-500/40 bg-emerald-500/10"
                  : "text-amber-200 border-amber-500/40 bg-amber-500/15"
              }`}
            >
              {homelabStatus?.online && !homelabStatus?.circuit_open
                ? "ONLINE · MESH READY"
                : `DEGRADED · ${homelabStatus?.circuit_reason || "OFFLINE"}`}
            </span>

            <button
              type="button"
              onClick={() => void fetchHomelabStatus(true)}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-jarvis-surface border border-jarvis-border text-[11px] font-mono text-neutral-200 hover:text-jarvis-cyan"
            >
              <RefreshCw className="w-3 h-3" aria-hidden="true" />
              Probe
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs font-mono">
          <div className="p-2.5 rounded-lg bg-jarvis-surface/70 border border-jarvis-border/60">
            <span className="text-[10px] text-neutral-500 block">Ping Latency</span>
            <span className="text-jarvis-cyan font-semibold">
              {homelabStatus?.latency_ms != null ? `${homelabStatus.latency_ms}ms` : "—"}
            </span>
          </div>
          <div className="p-2.5 rounded-lg bg-jarvis-surface/70 border border-jarvis-border/60">
            <span className="text-[10px] text-neutral-500 block">RAM / VRAM</span>
            <span className="text-neutral-200 font-semibold">
              {homelabStatus ? `${homelabStatus.ram_used_pct}% / ${homelabStatus.vram_used_pct}%` : "0% / 0%"}
            </span>
          </div>
          <div className="p-2.5 rounded-lg bg-jarvis-surface/70 border border-jarvis-border/60">
            <span className="text-[10px] text-neutral-500 block">Queue Depth</span>
            <span className="text-neutral-200 font-semibold">{homelabStatus?.queue_depth ?? 0} / 4</span>
          </div>
          <div className="p-2.5 rounded-lg bg-jarvis-surface/70 border border-jarvis-border/60">
            <span className="text-[10px] text-neutral-500 block">Thermals (CPU/GPU)</span>
            <span className="text-neutral-200 font-semibold">
              {homelabStatus?.cpu_temp_c != null ? `${homelabStatus.cpu_temp_c}°C` : "—"} /{" "}
              {homelabStatus?.gpu_temp_c != null ? `${homelabStatus.gpu_temp_c}°C` : "—"}
            </span>
          </div>
          <div className="p-2.5 rounded-lg bg-jarvis-surface/70 border border-jarvis-border/60">
            <span className="text-[10px] text-neutral-500 block">AetherGate Cache</span>
            <span className="text-emerald-300 font-semibold">
              {homelabStatus?.aethergate_online ? `${homelabStatus.aethergate_cache_hit_rate}%` : "Offline"}
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-jarvis-border/50">
          <span className="text-[11px] font-mono text-neutral-400">Dispatch Routing Policy</span>
          <div className="flex flex-wrap gap-1.5">
            {ROUTING_POLICIES.map((pol) => {
              const active = (homelabStatus?.routing_policy || "LOCAL_FIRST") === pol.id;
              return (
                <button
                  key={pol.id}
                  type="button"
                  onClick={() => void setHomelabRoutingPolicy(pol.id)}
                  className={`px-2.5 py-1 rounded-md text-[11px] font-mono border ${
                    active
                      ? "bg-jarvis-cyan/20 border-jarvis-cyan/60 text-jarvis-cyan font-semibold"
                      : "bg-jarvis-surface border-jarvis-border text-neutral-400 hover:text-neutral-200"
                  }`}
                >
                  {pol.label}
                </button>
              );
            })}
          </div>
        </div>
      </section>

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
    </div>
  );
}
