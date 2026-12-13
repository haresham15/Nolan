"use client";

import React from "react";
import { Brain, Home, Network, Settings } from "lucide-react";
import { SystemSubTab, useNolanHudStore } from "@/store/hudStore";
import { MemoryView } from "@/components/views/MemoryView";
import { IntegrationsView } from "@/components/views/IntegrationsView";
import { EnvironmentView } from "@/components/views/EnvironmentView";
import { SettingsView } from "@/components/views/SettingsView";

const SYSTEM_TABS: { id: SystemSubTab; label: string; icon: React.ElementType }[] = [
  { id: "memory", label: "Memory", icon: Brain },
  { id: "integrations", label: "Integrations", icon: Network },
  { id: "environment", label: "Environment", icon: Home },
  { id: "settings", label: "Settings", icon: Settings },
];

export function SystemWorkspace() {
  const subTab = useNolanHudStore((s) => s.workspaceSubTabs.system);
  const setActiveWorkspace = useNolanHudStore((s) => s.setActiveWorkspace);
  const homelabStatus = useNolanHudStore((s) => s.homelabStatus);
  const mcpCount = useNolanHudStore((s) => s.mcpServers.length);

  const circuitOpen = Boolean(homelabStatus?.circuit_open);

  return (
    <div className="space-y-4 min-h-full">
      {/* Slim System Sub-Tab Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-2.5">
        <div role="tablist" aria-label="System views" className="flex items-center gap-1.5 flex-wrap">
          {SYSTEM_TABS.map((tab) => {
            const Icon = tab.icon;
            const isActive = subTab === tab.id;

            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setActiveWorkspace("system", tab.id)}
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
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-3 text-[11px] font-mono text-[#8492A6]">
          <span className="text-[#00E5FF]">{mcpCount} MCP servers</span>
          {homelabStatus && (
            <span className={circuitOpen ? "text-[#FF4D1C]" : "text-[#8492A6]"}>
              HomeLab: {circuitOpen ? "Circuit Open" : homelabStatus.online ? "Online" : "Standby"}
            </span>
          )}
        </div>
      </div>

      {/* Wrapped System Views */}
      {subTab === "integrations" ? (
        <IntegrationsView />
      ) : subTab === "environment" ? (
        <EnvironmentView />
      ) : subTab === "settings" ? (
        <SettingsView />
      ) : (
        <MemoryView />
      )}
    </div>
  );
}
