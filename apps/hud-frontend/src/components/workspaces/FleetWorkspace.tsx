"use client";

import React, { useEffect } from "react";
import {
  Activity,
  Bot,
  Clock,
  Cpu,
  GitBranch,
  RefreshCw,
  Server,
  ShieldAlert,
} from "lucide-react";
import {
  AgentCapability,
  FleetSubTab,
  HomeLabStatusData,
  useNolanHudStore,
} from "@/store/hudStore";
import { A2ASwimlaneTimeline } from "@/components/A2ASwimlaneTimeline";
import { DagVisualizer } from "@/components/DagVisualizer";
import { RunsView } from "@/components/views/RunsView";
import { AgentsView } from "@/components/views/AgentsView";
import { AutonomyView } from "@/components/views/AutonomyView";

const FLEET_TABS: { id: FleetSubTab; label: string; icon: React.ElementType }[] = [
  { id: "a2a", label: "A2A Mesh", icon: GitBranch },
  { id: "runs", label: "Runs & DAG", icon: Activity },
  { id: "agents", label: "Agents & HomeLab", icon: Bot },
  { id: "autonomy", label: "Autonomy & CRON", icon: Clock },
];

function HomelabThermalsDeck({
  homelabStatus,
  tokensPerSec,
  onProbe,
}: {
  homelabStatus: HomeLabStatusData | null;
  tokensPerSec: number;
  onProbe: () => void;
}) {
  const isHealthy = Boolean(homelabStatus?.online && !homelabStatus?.circuit_open);

  return (
    <section
      aria-label="Home Lab Qwen 35B thermals and queue"
      className="nolan-glass-panel rounded-xl p-4 space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-2.5">
        <div className="flex items-center gap-2">
          <Server
            className={`w-4 h-4 ${isHealthy ? "text-[#00E5FF]" : "text-[#FF4D1C]"}`}
            aria-hidden="true"
          />
          <div>
            <h2 className="font-mono text-xs uppercase tracking-wider text-[#F4F7FB] font-semibold">
              Home Lab Qwen 35B Node
            </h2>
            <p className="text-[11px] font-mono text-[#8492A6]">
              {homelabStatus?.active_model || "qwen-35b-local"} ·{" "}
              {homelabStatus?.routing_policy || "LOCAL_FIRST"}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`px-2 py-0.5 rounded border text-[10px] font-mono font-semibold ${
              isHealthy
                ? "border-[#00E5FF]/40 bg-[#00E5FF]/10 text-[#00E5FF]"
                : "border-[#FF4D1C]/50 bg-[#FF4D1C]/15 text-[#FF4D1C]"
            }`}
          >
            {isHealthy
              ? "ONLINE"
              : homelabStatus?.circuit_reason || "DEGRADED / OFFLINE"}
          </span>
          <button
            type="button"
            onClick={onProbe}
            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#121721] border border-white/10 hover:border-[#00E5FF]/50 text-[11px] font-mono text-[#F4F7FB] cursor-pointer transition-colors duration-150 motion-reduce:transition-none"
          >
            <RefreshCw className="w-3 h-3 text-[#00E5FF]" aria-hidden="true" />
            <span>Probe</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs font-mono">
        <div className="p-2.5 rounded bg-[#0D1117] border border-white/10">
          <span className="text-[10px] text-[#8492A6] block">Throughput</span>
          <span className="text-[#00E5FF] font-semibold">
            {Math.max(0, Math.round(tokensPerSec))} tok/s
          </span>
        </div>
        <div className="p-2.5 rounded bg-[#0D1117] border border-white/10">
          <span className="text-[10px] text-[#8492A6] block">CPU / GPU Thermals</span>
          <span className="text-[#F4F7FB] font-semibold">
            {homelabStatus?.cpu_temp_c != null ? `${homelabStatus.cpu_temp_c}°C` : "—"} /{" "}
            {homelabStatus?.gpu_temp_c != null ? `${homelabStatus.gpu_temp_c}°C` : "—"}
          </span>
        </div>
        <div className="p-2.5 rounded bg-[#0D1117] border border-white/10">
          <span className="text-[10px] text-[#8492A6] block">RAM / VRAM</span>
          <span className="text-[#F4F7FB] font-semibold">
            {homelabStatus
              ? `${homelabStatus.ram_used_pct}% / ${homelabStatus.vram_used_pct}%`
              : "0% / 0%"}
          </span>
        </div>
        <div className="p-2.5 rounded bg-[#0D1117] border border-white/10">
          <span className="text-[10px] text-[#8492A6] block">Queue Depth</span>
          <span className="text-[#F4F7FB] font-semibold">
            {homelabStatus?.queue_depth ?? 0} / 4
          </span>
        </div>
        <div className="p-2.5 rounded bg-[#0D1117] border border-white/10">
          <span className="text-[10px] text-[#8492A6] block">Ping Latency</span>
          <span className="text-[#00E5FF] font-semibold">
            {homelabStatus?.latency_ms != null ? `${homelabStatus.latency_ms}ms` : "—"}
          </span>
        </div>
        <div className="p-2.5 rounded bg-[#0D1117] border border-white/10">
          <span className="text-[10px] text-[#8492A6] block">AetherGate Cache</span>
          <span className="text-emerald-300 font-semibold">
            {homelabStatus?.aethergate_online
              ? `${homelabStatus.aethergate_cache_hit_rate}%`
              : "Offline"}
          </span>
        </div>
      </div>
    </section>
  );
}

function CapabilityRegistryTable({
  capabilities,
  onRefresh,
}: {
  capabilities: AgentCapability[];
  onRefresh: () => void;
}) {
  return (
    <section
      aria-label="Agent capability registry"
      className="nolan-glass-panel rounded-xl p-4 space-y-3"
    >
      <div className="flex items-center justify-between gap-2 border-b border-white/10 pb-2.5">
        <div className="flex items-center gap-2">
          <Cpu className="w-4 h-4 text-[#00E5FF]" aria-hidden="true" />
          <h2 className="font-mono text-xs uppercase tracking-wider text-[#F4F7FB] font-semibold">
            Agent Capability Registry ({capabilities.length})
          </h2>
        </div>

        <button
          type="button"
          onClick={onRefresh}
          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#121721] border border-white/10 hover:border-[#00E5FF]/50 text-[11px] font-mono text-[#F4F7FB] cursor-pointer transition-colors duration-150 motion-reduce:transition-none"
        >
          <RefreshCw className="w-3 h-3 text-[#00E5FF]" aria-hidden="true" />
          <span>Refresh</span>
        </button>
      </div>

      {capabilities.length === 0 ? (
        <p className="text-xs font-mono text-[#8492A6] py-4 text-center">
          No peer capabilities registered yet. Agents populate here after daemon heartbeat sync.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs font-mono">
            <thead>
              <tr className="border-b border-white/10 text-[10px] uppercase tracking-wider text-[#8492A6]">
                <th className="py-2 pr-3">Agent</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Cost Tier</th>
                <th className="py-2 pr-3">Latency</th>
                <th className="py-2">Skills</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {capabilities.map((cap) => (
                <tr key={cap.agent_id} className="text-[#F4F7FB]">
                  <td className="py-2 pr-3 whitespace-nowrap font-semibold">
                    {cap.display_name || cap.agent_id}
                  </td>
                  <td className="py-2 pr-3 whitespace-nowrap">
                    <span
                      className={`inline-flex items-center gap-1.5 text-[11px] ${
                        cap.online ? "text-[#00E5FF]" : "text-[#8492A6]"
                      }`}
                    >
                      <span
                        aria-hidden="true"
                        className={`w-1.5 h-1.5 rounded-full ${
                          cap.online ? "bg-[#00E5FF]" : "bg-[#8492A6]"
                        }`}
                      />
                      {cap.online ? "Online" : "Standby"}
                    </span>
                  </td>
                  <td className="py-2 pr-3 whitespace-nowrap text-[#8492A6]">
                    {cap.cost_tier}
                  </td>
                  <td className="py-2 pr-3 whitespace-nowrap text-[#00E5FF]">
                    {Math.round(cap.avg_latency_ms)}ms
                  </td>
                  <td className="py-2">
                    <div className="flex flex-wrap gap-1">
                      {cap.skills.map((skill) => (
                        <span
                          key={skill}
                          className="px-1.5 py-0.5 rounded bg-[#0D1117] border border-white/10 text-[10px] text-[#F4F7FB]"
                        >
                          {skill}
                        </span>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function FleetWorkspace() {
  const subTab = useNolanHudStore((s) => s.workspaceSubTabs.fleet);
  const setActiveWorkspace = useNolanHudStore((s) => s.setActiveWorkspace);
  const capabilities = useNolanHudStore((s) => s.capabilities);
  const fetchCapabilities = useNolanHudStore((s) => s.fetchCapabilities);
  const homelabStatus = useNolanHudStore((s) => s.homelabStatus);
  const homelabTokensPerSec = useNolanHudStore((s) => s.homelabTokensPerSec);
  const fetchHomelabStatus = useNolanHudStore((s) => s.fetchHomelabStatus);
  const a2aMessages = useNolanHudStore((s) => s.a2aMessages);
  const a2aEscalations = useNolanHudStore((s) => s.a2aEscalations);

  useEffect(() => {
    void fetchCapabilities();
    void fetchHomelabStatus();
  }, [fetchCapabilities, fetchHomelabStatus]);

  return (
    <div className="space-y-4 min-h-full">
      {/* Slim Fleet Sub-Tab Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-2.5">
        <div role="tablist" aria-label="Fleet views" className="flex items-center gap-1.5 flex-wrap">
          {FLEET_TABS.map((tab) => {
            const Icon = tab.icon;
            const isActive = subTab === tab.id;
            const hasAlert = tab.id === "a2a" && a2aEscalations.length > 0;

            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setActiveWorkspace("fleet", tab.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-mono transition-colors duration-150 motion-reduce:transition-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
                  isActive
                    ? "bg-[#2563EB]/25 border border-[#00E5FF]/50 text-[#F4F7FB] font-semibold"
                    : "border border-white/10 bg-[#0D1117] text-[#8492A6] hover:text-[#F4F7FB] hover:border-white/20"
                }`}
              >
                <Icon
                  className={`w-3.5 h-3.5 ${isActive ? "text-[#00E5FF]" : "text-[#8492A6]"}`}
                  aria-hidden="true"
                />
                <span>{tab.label}</span>
                {hasAlert && (
                  <span
                    aria-label="A2A escalations present"
                    className="w-2 h-2 rounded-full bg-[#FF4D1C]"
                  />
                )}
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-3 text-[11px] font-mono text-[#8492A6]">
          <span>{a2aMessages.length} A2A msgs</span>
          <span>{capabilities.filter((c) => c.online).length} peers online</span>
          {a2aEscalations.length > 0 && (
            <span className="inline-flex items-center gap-1 text-[#FF4D1C]">
              <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
              {a2aEscalations.length} Escalation(s)
            </span>
          )}
        </div>
      </div>

      {/* Sub-Tab Views */}
      {subTab === "runs" ? (
        <div className="space-y-4">
          <DagVisualizer />
          <RunsView />
        </div>
      ) : subTab === "agents" ? (
        <div className="space-y-4">
          <AgentsView />
          <CapabilityRegistryTable
            capabilities={capabilities}
            onRefresh={() => void fetchCapabilities()}
          />
        </div>
      ) : subTab === "autonomy" ? (
        <AutonomyView />
      ) : (
        <div className="space-y-4">
          <A2ASwimlaneTimeline />
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
            <div className="xl:col-span-6">
              <DagVisualizer />
            </div>
            <div className="xl:col-span-6">
              <HomelabThermalsDeck
                homelabStatus={homelabStatus}
                tokensPerSec={homelabTokensPerSec}
                onProbe={() => void fetchHomelabStatus(true)}
              />
            </div>
          </div>
          <CapabilityRegistryTable
            capabilities={capabilities}
            onRefresh={() => void fetchCapabilities()}
          />
        </div>
      )}
    </div>
  );
}
