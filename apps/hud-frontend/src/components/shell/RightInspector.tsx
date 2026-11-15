"use client";

import React, { useEffect } from "react";
import { useJarvisHudStore, InspectorTab } from "@/store/hudStore";
import {
  X,
  GitBranch,
  Layers,
  Cpu,
  Wrench,
  Info,
  Clock,
  CheckCircle2,
  Loader2,
  ShieldAlert,
  FileText,
  Eye,
  ExternalLink,
} from "lucide-react";

export function RightInspector() {
  const {
    inspectorOpen,
    setInspectorOpen,
    inspectorTab,
    setInspectorTab,
    currentDag,
    artifactsList,
    openFilePreview,
    modelMetrics,
    activeWindow,
  } = useJarvisHudStore();

  // Listen to Escape or Ctrl+I to toggle
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "i") {
        e.preventDefault();
        setInspectorOpen(!inspectorOpen);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [inspectorOpen, setInspectorOpen]);

  if (!inspectorOpen) return null;

  const tabs: { id: InspectorTab; label: string; icon: React.ElementType }[] = [
    { id: "plan", label: "Plan & DAG", icon: GitBranch },
    { id: "artifacts", label: "Artifacts", icon: Layers },
    { id: "agents", label: "Agents", icon: Cpu },
    { id: "tools", label: "Tool actions", icon: Wrench },
    { id: "context", label: "Context", icon: Info },
  ];

  return (
    <aside className="w-80 2xl:w-96 bg-jarvis-surface border-l border-jarvis-border/80 flex flex-col h-full select-none shrink-0 z-20">
      {/* Inspector Header */}
      <div className="h-14 px-4 border-b border-jarvis-border/70 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-sans font-semibold text-sm text-neutral-200">
            Inspector
          </span>
          {currentDag && (
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-jarvis-panel border border-jarvis-border text-neutral-400">
              {currentDag.nodes.length} nodes
            </span>
          )}
        </div>

        <button
          onClick={() => setInspectorOpen(false)}
          className="p-1.5 rounded-md hover:bg-jarvis-panel text-neutral-400 hover:text-neutral-200 border border-transparent hover:border-jarvis-border transition-colors"
          title="Close Inspector (Ctrl+I)"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Sub-Tabs */}
      <div className="flex border-b border-jarvis-border/60 bg-jarvis-panel/40 px-2 pt-1 gap-1 overflow-x-auto">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = inspectorTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setInspectorTab(tab.id)}
              className={`flex items-center gap-1.5 px-2.5 py-2 text-xs font-mono transition-colors border-b-2 ${
                isActive
                  ? "border-jarvis-cyan text-jarvis-cyan font-medium"
                  : "border-transparent text-neutral-400 hover:text-neutral-200"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* Tab Content Panes */}
      <div className="flex-1 overflow-y-auto p-4 font-mono text-xs space-y-3">
        {/* TAB 1: PLAN & DAG */}
        {inspectorTab === "plan" && (
          <div>
            {!currentDag || currentDag.nodes.length === 0 ? (
              <div className="py-12 text-center text-neutral-500 text-xs">
                No active DAG execution graph.
                <p className="mt-1 text-[11px] text-neutral-600">Submit a prompt to view live task nodes.</p>
              </div>
            ) : (
              <div className="space-y-3">
                <div className="p-3 rounded-lg bg-jarvis-panel border border-jarvis-border/60 space-y-1">
                  <div className="text-[11px] font-semibold text-neutral-400">PROMPT</div>
                  <p className="text-xs text-neutral-200 leading-snug">{currentDag.prompt}</p>
                  <div className="pt-2 flex items-center justify-between text-[10px] text-neutral-400">
                    <span>Latency: {currentDag.execution_time_ms || 15}ms</span>
                    <span className="text-emerald-400 font-semibold">{currentDag.status}</span>
                  </div>
                </div>

                <div className="text-[11px] font-semibold text-neutral-400 pt-1 uppercase tracking-wider">
                  Task Execution Nodes
                </div>

                <div className="space-y-2">
                  {currentDag.nodes.map((node, idx) => (
                    <div
                      key={node.node_id}
                      className="p-3 rounded-lg bg-jarvis-panel/70 border border-jarvis-border/60 space-y-1.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-[10px] font-bold text-jarvis-cyan">
                          #{idx + 1} {node.model_target}
                        </span>
                        <span
                          className={`text-[9px] px-1.5 py-0.5 rounded font-bold ${
                            node.status === "COMPLETED"
                              ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                              : node.status === "RUNNING"
                              ? "bg-jarvis-cyan/15 text-jarvis-cyan border border-jarvis-cyan/30 animate-pulse"
                              : node.status === "PAUSED_AT_GATE"
                              ? "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                              : "bg-neutral-800 text-neutral-400 border border-neutral-700"
                          }`}
                        >
                          {node.status}
                        </span>
                      </div>
                      <p className="text-xs text-neutral-200">{node.title}</p>
                      {node.output_result && (
                        <div className="p-2 rounded bg-jarvis-canvas/80 border border-jarvis-border/40 text-[11px] text-neutral-300 leading-relaxed max-h-32 overflow-y-auto">
                          {node.output_result}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 2: ARTIFACTS */}
        {inspectorTab === "artifacts" && (
          <div className="space-y-2">
            <div className="text-[11px] font-semibold text-neutral-400 uppercase tracking-wider">
              Project Deliverables
            </div>
            {artifactsList.map((art) => (
              <div
                key={art.id}
                onClick={() => art.exists && openFilePreview(art.path)}
                className="p-3 rounded-lg bg-jarvis-panel/70 hover:bg-jarvis-panel border border-jarvis-border/60 cursor-pointer transition-colors group"
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="text-[10px] font-mono text-neutral-400">
                    {art.category}
                  </span>
                  <span className="text-[10px] text-neutral-500">{art.size_formatted}</span>
                </div>
                <h4 className="font-sans font-semibold text-xs text-neutral-200 group-hover:text-jarvis-cyan truncate transition-colors">
                  {art.title}
                </h4>
                <p className="text-[11px] text-neutral-400 mt-1 line-clamp-2 leading-snug">
                  {art.description}
                </p>
                <div className="mt-2 flex items-center justify-between text-[10px] text-jarvis-cyan">
                  <span className="text-neutral-500 truncate max-w-[160px]">{art.path}</span>
                  <span className="flex items-center gap-1 group-hover:underline">
                    <Eye className="w-3 h-3" /> View
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* TAB 3: AGENTS & USAGE */}
        {inspectorTab === "agents" && (
          <div className="space-y-2">
            <div className="text-[11px] font-semibold text-neutral-400 uppercase tracking-wider">
              Model Allocation & Latency
            </div>
            {Object.entries(modelMetrics).map(([key, model]) => (
              <div
                key={key}
                className="p-3 rounded-lg bg-jarvis-panel/70 border border-jarvis-border/60 flex items-center justify-between"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`w-2 h-2 rounded-full ${
                        model.status === "ONLINE" ? "bg-emerald-400" : "bg-neutral-500"
                      }`}
                    />
                    <span className="font-semibold text-neutral-200">{model.name}</span>
                  </div>
                  <span className="text-[11px] text-neutral-400">{model.role}</span>
                </div>
                <div className="text-right">
                  <span className="font-mono text-xs text-jarvis-cyan">{model.latency_ms}ms</span>
                  <p className="text-[10px] text-neutral-500">{model.tokens_used} tok</p>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* TAB 4: TOOL ACTIONS */}
        {inspectorTab === "tools" && (
          <div className="space-y-2">
            <div className="text-[11px] font-semibold text-neutral-400 uppercase tracking-wider">
              Model Context Protocol Tool Logs
            </div>
            <div className="p-3 rounded-lg bg-jarvis-panel/60 border border-jarvis-border/60 text-neutral-400 text-xs leading-relaxed">
              <span className="text-emerald-400 font-semibold">[mcp-git]</span> diff_working_tree
              <p className="text-[11px] text-neutral-500 mt-0.5">Execution: 4ms • 0 uncommitted changes</p>
            </div>
            <div className="p-3 rounded-lg bg-jarvis-panel/60 border border-jarvis-border/60 text-neutral-400 text-xs leading-relaxed">
              <span className="text-jarvis-cyan font-semibold">[mcp-smart-home]</span> get_lighting_state
              <p className="text-[11px] text-neutral-500 mt-0.5">Execution: 12ms • Desk Lightbar (85%)</p>
            </div>
            <div className="p-3 rounded-lg bg-jarvis-panel/60 border border-jarvis-border/60 text-neutral-400 text-xs leading-relaxed">
              <span className="text-amber-400 font-semibold">[mcp-academic-split]</span> read_rubric
              <p className="text-[11px] text-neutral-500 mt-0.5">Execution: 28ms • CSE 3461 Lab 3</p>
            </div>
          </div>
        )}

        {/* TAB 5: CONTEXT */}
        {inspectorTab === "context" && (
          <div className="space-y-3">
            <div className="text-[11px] font-semibold text-neutral-400 uppercase tracking-wider">
              Foreground Environment
            </div>
            {activeWindow ? (
              <div className="p-3 rounded-lg bg-jarvis-panel/70 border border-jarvis-border/60 space-y-1">
                <span className="text-[10px] text-jarvis-cyan font-bold uppercase">
                  {activeWindow.category}
                </span>
                <p className="font-semibold text-neutral-200">{activeWindow.title}</p>
                <div className="text-[11px] text-neutral-400">Process: {activeWindow.process_name} (PID: {activeWindow.pid})</div>
                <div className="text-[10px] text-neutral-500 pt-1">
                  Biased in Wispr Flow dictation vocabulary.
                </div>
              </div>
            ) : (
              <div className="text-neutral-500 text-xs">Awaiting active window telemetry...</div>
            )}
          </div>
        )}
      </div>
    </aside>
  );
}
