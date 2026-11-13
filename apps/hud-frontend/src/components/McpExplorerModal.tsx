"use client";

import React, { useState, useEffect } from "react";
import { useJarvisHudStore, McpServerData } from "@/store/hudStore";
import { Server, Terminal, Play, CheckCircle2, AlertCircle, X, RefreshCw, Cpu, Activity } from "lucide-react";

export function McpExplorerModal() {
  const { mcpExplorerOpen, setMcpExplorerOpen, mcpServers, fetchMcpServers, callMcpTool } = useJarvisHudStore();
  const [selectedServer, setSelectedServer] = useState<string>("mcp-antigravity");
  const [selectedTool, setSelectedTool] = useState<string>("gemini_argon_plan");
  const [argumentJson, setArgumentJson] = useState<string>('{\n  "prompt": "Design high-concurrency event bus architecture"\n}');
  const [executing, setExecuting] = useState(false);
  const [lastResult, setLastResult] = useState<any>(null);
  const [executionTimeMs, setExecutionTimeMs] = useState<number | null>(null);

  useEffect(() => {
    if (mcpExplorerOpen) {
      fetchMcpServers();
    }
  }, [mcpExplorerOpen, fetchMcpServers]);

  const activeServerData = mcpServers.find((s) => s.name === selectedServer) || mcpServers[0];

  const handleSelectServer = (server: McpServerData) => {
    setSelectedServer(server.name);
    if (server.tools && server.tools.length > 0) {
      const tool = server.tools[0];
      setSelectedTool(tool);
      setDefaultArgs(server.name, tool);
    }
  };

  const handleSelectTool = (tool: string) => {
    setSelectedTool(tool);
    setDefaultArgs(selectedServer, tool);
  };

  const setDefaultArgs = (server: string, tool: string) => {
    if (tool === "gemini_argon_plan") {
      setArgumentJson('{\n  "prompt": "Design high-concurrency event bus architecture"\n}');
    } else if (tool === "claude_engineer") {
      setArgumentJson('{\n  "prompt": "Implement atomic memory transaction queue with rollback"\n}');
    } else if (tool === "set_lighting") {
      setArgumentJson('{\n  "entity_id": "light.desk_lightbar",\n  "brightness_pct": 75,\n  "kelvin": 4500,\n  "rgb_hex": "#38bdf8"\n}');
    } else if (tool === "switch_audio_device") {
      setArgumentJson('{\n  "target": "AIRPODS"\n}');
    } else if (tool === "list_audio_devices") {
      setArgumentJson('{}');
    } else if (tool === "get_active_window") {
      setArgumentJson('{}');
    } else if (tool === "list_ports") {
      setArgumentJson('{}');
    } else if (tool === "fetch_canvas_rubric") {
      setArgumentJson('{\n  "course_id": "CSE_3461",\n  "assignment_id": "LAB_3"\n}');
    } else {
      setArgumentJson('{\n  "prompt": "Execute task via J.A.R.V.I.S. MCP bridge"\n}');
    }
  };

  const handleExecute = async () => {
    setExecuting(true);
    setLastResult(null);
    const start = performance.now();
    try {
      let parsed = {};
      try {
        parsed = JSON.parse(argumentJson);
      } catch (e) {
        setLastResult({ success: false, error: "Invalid JSON in arguments field." });
        setExecuting(false);
        return;
      }

      const res = await callMcpTool(selectedServer, selectedTool, parsed);
      setExecutionTimeMs(Math.round(performance.now() - start));
      setLastResult(res);
    } catch (err: any) {
      setLastResult({ success: false, error: String(err) });
    } finally {
      setExecuting(false);
    }
  };

  if (!mcpExplorerOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md animate-in fade-in duration-150">
      <div className="w-full max-w-5xl h-[85vh] bg-[#0c1017] border border-jarvis-cyan/60 rounded-2xl shadow-2xl overflow-hidden flex flex-col font-mono text-xs">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3.5 bg-[#090d13] border-b border-jarvis-border/60">
          <div className="flex items-center gap-3">
            <div className="w-2.5 h-2.5 rounded-full bg-jarvis-cyan shadow-[0_0_8px_#38bdf8]" />
            <span className="text-sm font-semibold tracking-wider text-jarvis-cyan">
              MODEL CONTEXT PROTOCOL (MCP) CLIENT POOL EXPLORER
            </span>
            <span className="px-2 py-0.5 rounded bg-jarvis-cyan/10 border border-jarvis-cyan/30 text-jarvis-cyan text-[10px]">
              {mcpServers.length} ACTIVE BRIDGES
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => fetchMcpServers()}
              className="p-1.5 rounded hover:bg-white/5 text-neutral-400 hover:text-jarvis-cyan transition-colors"
              title="Refresh MCP Servers"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
            <button
              onClick={() => setMcpExplorerOpen(false)}
              className="p-1.5 rounded hover:bg-white/5 text-neutral-400 hover:text-white transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Content Body: Split Left Sidebar & Main Runner */}
        <div className="flex-1 flex overflow-hidden">
          {/* Left Server Roster */}
          <div className="w-72 border-r border-jarvis-border/60 bg-[#080b0f] p-3 overflow-y-auto space-y-1.5">
            <div className="text-[10px] uppercase text-neutral-500 font-semibold tracking-wider px-2 py-1">
              Registered Bridges
            </div>
            {mcpServers.map((server) => {
              const isSelected = server.name === selectedServer;
              return (
                <button
                  key={server.name}
                  onClick={() => handleSelectServer(server)}
                  className={`w-full text-left px-3 py-2.5 rounded-lg border transition-all flex flex-col gap-1 ${
                    isSelected
                      ? "bg-jarvis-cyan/15 border-jarvis-cyan/60 text-white shadow-[0_0_12px_rgba(56,189,248,0.15)]"
                      : "bg-[#0f141c]/60 border-neutral-800/80 text-neutral-400 hover:border-neutral-700 hover:text-neutral-200"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-neutral-200 truncate">{server.name}</span>
                    <span className="text-[9px] px-1.5 py-0.2 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      {server.status}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[10px] text-neutral-500">
                    <span>{server.tools.length} Tools</span>
                    <span>{server.latency_ms}ms</span>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Center & Right: Server Details & Interactive Runner */}
          <div className="flex-1 flex flex-col bg-[#0b0f16] overflow-y-auto p-5 space-y-5">
            {activeServerData ? (
              <>
                {/* Active Server Info Header */}
                <div className="flex items-center justify-between p-3.5 rounded-xl bg-[#0e131d] border border-jarvis-border/60">
                  <div>
                    <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                      <Server className="w-4 h-4 text-jarvis-cyan" />
                      {activeServerData.name}
                    </h2>
                    <p className="text-neutral-400 text-[11px] mt-0.5">
                      Standard JSON-RPC 2.0 Transport. Bypasses manual API keys using local session credentials.
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="text-right">
                      <div className="text-neutral-400 text-[10px]">Roundtrip Latency</div>
                      <div className="text-emerald-400 font-bold">{activeServerData.latency_ms} ms</div>
                    </div>
                  </div>
                </div>

                {/* Tool Selector Tabs */}
                <div>
                  <div className="text-[10px] uppercase text-neutral-500 font-semibold tracking-wider mb-2">
                    Exposed MCP Tools
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {activeServerData.tools.map((t) => {
                      const isToolSelected = t === selectedTool;
                      return (
                        <button
                          key={t}
                          onClick={() => handleSelectTool(t)}
                          className={`px-3 py-1.5 rounded-md border text-[11px] transition-all flex items-center gap-1.5 ${
                            isToolSelected
                              ? "bg-jarvis-cyan/20 border-jarvis-cyan text-jarvis-cyan font-semibold"
                              : "bg-[#111722] border-neutral-800 text-neutral-400 hover:text-neutral-200"
                          }`}
                        >
                          <Terminal className="w-3 h-3" />
                          {t}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Tool Runner Grid */}
                <div className="grid grid-cols-2 gap-4 flex-1">
                  {/* Arguments Editor */}
                  <div className="flex flex-col rounded-xl bg-[#090d13] border border-jarvis-border/60 overflow-hidden">
                    <div className="flex items-center justify-between px-3.5 py-2 bg-[#0d121b] border-b border-jarvis-border/50 text-neutral-400">
                      <span>Tool Parameters (JSON)</span>
                      <span className="text-[10px] text-neutral-500">JSON-RPC 2.0 params</span>
                    </div>
                    <textarea
                      value={argumentJson}
                      onChange={(e) => setArgumentJson(e.target.value)}
                      className="flex-1 p-3.5 bg-transparent font-mono text-[11px] text-neutral-200 resize-none focus:outline-none focus:ring-1 focus:ring-jarvis-cyan/50 leading-relaxed min-h-[180px]"
                      spellCheck={false}
                    />
                    <div className="p-3 bg-[#0d121b] border-t border-jarvis-border/50 flex justify-end">
                      <button
                        onClick={handleExecute}
                        disabled={executing}
                        className="px-4 py-1.5 rounded-lg bg-jarvis-cyan text-black font-semibold hover:bg-jarvis-cyan/90 disabled:opacity-50 transition-all flex items-center gap-2 shadow-[0_0_10px_rgba(56,189,248,0.3)]"
                      >
                        {executing ? (
                          <>
                            <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                            Dispatching...
                          </>
                        ) : (
                          <>
                            <Play className="w-3.5 h-3.5" />
                            Execute Tool
                          </>
                        )}
                      </button>
                    </div>
                  </div>

                  {/* Execution Output */}
                  <div className="flex flex-col rounded-xl bg-[#090d13] border border-jarvis-border/60 overflow-hidden">
                    <div className="flex items-center justify-between px-3.5 py-2 bg-[#0d121b] border-b border-jarvis-border/50 text-neutral-400">
                      <span>Execution Result</span>
                      {executionTimeMs !== null && (
                        <span className="text-[10px] text-emerald-400">{executionTimeMs} ms</span>
                      )}
                    </div>
                    <div className="flex-1 p-3.5 overflow-y-auto font-mono text-[11px] text-neutral-300 min-h-[180px]">
                      {lastResult ? (
                        <pre className="whitespace-pre-wrap leading-relaxed text-emerald-300">
                          {JSON.stringify(lastResult, null, 2)}
                        </pre>
                      ) : (
                        <div className="h-full flex items-center justify-center text-neutral-600 text-center">
                          Ready to execute {selectedTool} over {selectedServer} bridge.
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </>
            ) : (
              <div className="flex-1 flex items-center justify-center text-neutral-500">
                Select an MCP bridge from the roster to inspect and execute tools.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
