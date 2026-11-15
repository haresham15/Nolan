"use client";

import React, { useState } from "react";
import { useJarvisHudStore, McpServerData } from "@/store/hudStore";
import {
  Network,
  CheckCircle2,
  AlertCircle,
  Play,
  RotateCw,
  ExternalLink,
  Shield,
  Layers,
  Wrench,
  Search,
} from "lucide-react";

export function IntegrationsView() {
  const { mcpServers, callMcpTool, fetchMcpServers } = useJarvisHudStore();
  const [selectedServer, setSelectedServer] = useState<McpServerData | null>(mcpServers[0] || null);
  const [testResult, setTestResult] = useState<string | null>(null);
  const [isTesting, setIsTesting] = useState(false);

  const handleTestTool = async (serverName: string, toolName: string) => {
    setIsTesting(true);
    setTestResult(null);
    try {
      const res = await callMcpTool(serverName, toolName, {});
      setTestResult(JSON.stringify(res, null, 2));
    } catch (e) {
      setTestResult("Error calling tool: " + String(e));
    } finally {
      setIsTesting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12 font-sans select-none">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-jarvis-border/70">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-xs font-mono text-jarvis-cyan px-2 py-0.5 rounded bg-jarvis-cyan/10 border border-jarvis-cyan/30 font-semibold">
              Model Context Protocol (JSON-RPC 2.0)
            </span>
            <span className="text-xs font-mono text-neutral-400">STDIO & Local HTTP/SSE</span>
          </div>
          <h2 className="text-xl font-bold text-neutral-100 tracking-tight">
            MCP Bridge & Tool Registry
          </h2>
          <p className="text-sm text-neutral-400 mt-0.5">
            Standardized Model Context Protocol connectors bridging hardware, IDEs, and frontier models
          </p>
        </div>

        <button
          onClick={() => fetchMcpServers()}
          className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-jarvis-panel hover:bg-jarvis-card border border-jarvis-border text-xs font-mono text-neutral-200 transition-colors"
        >
          <RotateCw className="w-3.5 h-3.5 text-jarvis-cyan" />
          <span>Ping All MCPs</span>
        </button>
      </div>

      {/* 2-Column Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left MCP Servers List (5 cols) */}
        <div className="lg:col-span-5 space-y-2.5">
          {mcpServers.map((server) => {
            const isSelected = selectedServer?.name === server.name;
            return (
              <div
                key={server.name}
                onClick={() => {
                  setSelectedServer(server);
                  setTestResult(null);
                }}
                className={`p-4 rounded-xl border cursor-pointer transition-all ${
                  isSelected
                    ? "bg-jarvis-panel border-jarvis-cyan/70 shadow-[0_0_15px_rgba(56,189,248,0.15)]"
                    : "bg-jarvis-surface hover:bg-jarvis-panel/70 border-jarvis-border/60"
                }`}
              >
                <div className="flex items-center justify-between mb-1.5">
                  <div className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]" />
                    <h4 className="font-sans font-bold text-sm text-neutral-100">{server.name}</h4>
                  </div>
                  <span className="text-xs font-mono text-jarvis-cyan font-semibold">
                    {server.latency_ms}ms
                  </span>
                </div>

                <div className="flex items-center justify-between text-[11px] font-mono text-neutral-400 mt-2">
                  <span>{server.tool_count || (server.tools ? server.tools.length : 0)} Tools</span>
                  <span className="text-emerald-400 font-semibold">{server.status}</span>
                </div>
              </div>
            );
          })}
        </div>

        {/* Right Tools Inspector & Test Deck (7 cols) */}
        <div className="lg:col-span-7 p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-5">
          {selectedServer ? (
            <>
              <div className="border-b border-jarvis-border/60 pb-4">
                <div className="flex items-center gap-2 text-xs font-mono text-neutral-400 mb-1">
                  <Network className="w-3.5 h-3.5 text-jarvis-cyan" />
                  <span>Server Details</span>
                </div>
                <h3 className="font-sans font-bold text-base text-neutral-100">
                  {selectedServer.name}
                </h3>
                <p className="text-xs font-mono text-neutral-400 mt-1">
                  Latency: {selectedServer.latency_ms}ms • Status: {selectedServer.status}
                </p>
              </div>

              <div>
                <h4 className="text-xs font-mono uppercase tracking-wider text-neutral-400 font-semibold mb-3">
                  Registered JSON-RPC Tools
                </h4>

                <div className="space-y-2">
                  {selectedServer.tools?.map((tool: string) => (
                    <div
                      key={tool}
                      className="p-3.5 rounded-xl bg-jarvis-surface border border-jarvis-border/60 flex items-center justify-between gap-4"
                    >
                      <div className="flex items-center gap-2.5">
                        <Wrench className="w-4 h-4 text-jarvis-cyan shrink-0" />
                        <span className="font-mono text-xs font-semibold text-neutral-200">{tool}</span>
                      </div>

                      <button
                        onClick={() => handleTestTool(selectedServer.name, tool)}
                        disabled={isTesting}
                        className="flex items-center gap-1.5 px-3 py-1 rounded-md bg-jarvis-panel hover:bg-jarvis-card border border-jarvis-border text-xs font-mono text-jarvis-cyan transition-colors"
                      >
                        <Play className="w-3 h-3" />
                        <span>Test Call</span>
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              {testResult && (
                <div className="p-4 rounded-xl bg-jarvis-canvas border border-jarvis-border/70 space-y-2">
                  <span className="text-xs font-mono text-emerald-400 font-semibold">Tool Execution Result:</span>
                  <pre className="font-mono text-xs text-neutral-300 overflow-x-auto max-h-48 leading-relaxed">
                    {testResult}
                  </pre>
                </div>
              )}
            </>
          ) : (
            <div className="py-20 text-center text-neutral-500 text-xs">
              Select an MCP server from the left to inspect and test its tools.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
