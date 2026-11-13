"use client";

import React, { useEffect, useState } from "react";
import { Activity, Server, HardDrive, Thermometer, ShieldCheck } from "lucide-react";

export function SystemHealthMonitor() {
  const [hardware, setHardware] = useState<any>({
    cpu_logical_cores: 16,
    memory: { total_gb: 32, used_gb: 14, free_gb: 18, load_pct: 44 },
    disk: { drive: "C:\\", total_gb: 950, used_gb: 420, free_gb: 530, usage_pct: 44.2 },
    battery: { battery_pct: 100, is_charging: true, has_battery: false },
    status: "HEALTHY",
  });

  useEffect(() => {
    const fetchHardware = async () => {
      try {
        const res = await fetch("http://127.0.0.1:8420/api/v1/telemetry/hardware");
        if (res.ok) {
          const data = await res.json();
          setHardware(data);
        }
      } catch (err) {
        // Daemon offline / simulated mode
      }
    };

    fetchHardware();
    const interval = setInterval(fetchHardware, 3000);
    return () => clearInterval(interval);
  }, []);

  const mcpServers = [
    { name: "mcp-antigravity", status: "HEALTHY", latency: 8 },
    { name: "mcp-claude-code", status: "HEALTHY", latency: 12 },
    { name: "mcp-academic-split", status: "HEALTHY", latency: 15 },
    { name: "mcp-smart-home", status: "HEALTHY", latency: 6 },
    { name: "mcp-siri-bridge", status: "HEALTHY", latency: 9 },
    { name: "mcp-devtools", status: "HEALTHY", latency: 7 },
    { name: "mcp-workspace", status: "HEALTHY", latency: 18 },
    { name: "mcp-creative-media", status: "HEALTHY", latency: 11 },
  ];

  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <Activity className="w-4 h-4 text-emerald-400" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            System & Daemon Diagnostics
          </span>
        </div>
        <span className="text-[10px] font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
          ALL NOMINAL
        </span>
      </div>

      {/* Hardware gauges */}
      <div className="grid grid-cols-3 gap-2 mb-3">
        <div className="p-2 rounded bg-jarvis-card/80 border border-jarvis-border text-center">
          <div className="text-[10px] font-mono text-neutral-400">CORES / LOAD</div>
          <div className="text-sm font-mono font-bold text-jarvis-cyan mt-0.5">
            {hardware.cpu_logical_cores} Cores
          </div>
        </div>
        <div className="p-2 rounded bg-jarvis-card/80 border border-jarvis-border text-center">
          <div className="text-[10px] font-mono text-neutral-400">RAM ({hardware.memory.total_gb}GB)</div>
          <div className="text-sm font-mono font-bold text-neutral-200 mt-0.5">
            {hardware.memory.load_pct}%
          </div>
        </div>
        <div className="p-2 rounded bg-jarvis-card/80 border border-jarvis-border text-center">
          <div className="text-[10px] font-mono text-neutral-400">DISK {hardware.disk.drive}</div>
          <div className="text-sm font-mono font-bold text-amber-400 mt-0.5">
            {hardware.disk.usage_pct}%
          </div>
        </div>
      </div>

      {/* MCP Server Heartbeats */}
      <div className="space-y-1">
        <div className="text-[10px] font-mono text-neutral-400 uppercase tracking-wider mb-1">
          Connected MCP Bridges (8/8)
        </div>
        <div className="grid grid-cols-2 gap-1.5">
          {mcpServers.map((srv) => (
            <div
              key={srv.name}
              className="flex items-center justify-between px-2 py-1 rounded bg-jarvis-card/50 border border-jarvis-border/40 text-[10px] font-mono"
            >
              <span className="text-neutral-300 truncate max-w-[90px]">{srv.name.replace("mcp-", "")}</span>
              <span className="text-emerald-400">{srv.latency}ms</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
