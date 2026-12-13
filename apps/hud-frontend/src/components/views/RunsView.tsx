"use client";

import React, { useEffect, useState } from "react";
import { useNolanHudStore, DagHistoryItem } from "@/store/hudStore";
import { LiveJobTray } from "@/components/LiveJobTray";
import {
  History,
  Search,
  Filter,
  CheckCircle2,
  Clock,
  AlertCircle,
  ShieldAlert,
  GitBranch,
  ArrowRight,
  RotateCcw,
  Cpu,
  Layers,
  ChevronRight,
} from "lucide-react";

export function RunsView() {
  const { taskHistory, selectDagFromHistory, currentDag, sendCommand, fetchLiveJobs } = useNolanHudStore();

  useEffect(() => {
    void fetchLiveJobs();
  }, [fetchLiveJobs]);
  const [filterStatus, setFilterStatus] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedRun, setSelectedRun] = useState<DagHistoryItem | null>(taskHistory[0] || null);

  const filteredRuns = taskHistory.filter((run) => {
    const matchesFilter = filterStatus === "ALL" || run.status === filterStatus;
    const matchesSearch =
      !searchQuery ||
      run.prompt.toLowerCase().includes(searchQuery.toLowerCase()) ||
      run.id.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesFilter && matchesSearch;
  });

  const handleSelect = (run: DagHistoryItem) => {
    setSelectedRun(run);
    selectDagFromHistory(run.id);
  };

  const handleReplay = (run: DagHistoryItem) => {
    sendCommand(run.prompt, "TEXT");
  };

  const formatTimestamp = (ts: string) => {
    const d = new Date(ts);
    return isNaN(d.getTime()) ? ts : d.toLocaleTimeString();
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12 font-sans select-none">
      {/* Header & Filter Toolbar */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-jarvis-border/70">
        <div>
          <h2 className="text-xl font-bold text-neutral-100 tracking-tight">Runs</h2>
        </div>

        {/* Search & Status Pill Filters */}
        <div className="flex items-center gap-2 flex-wrap">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-neutral-500 absolute left-2.5 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search runs..."
              className="bg-jarvis-panel border border-jarvis-border rounded-lg pl-8 pr-3 py-1.5 text-xs text-neutral-200 placeholder-neutral-500 focus:outline-none focus:border-jarvis-cyan font-mono"
            />
          </div>

          <div className="flex items-center bg-jarvis-panel rounded-lg p-0.5 border border-jarvis-border text-xs font-mono">
            {[
              { id: "ALL", label: "All" },
              { id: "COMPLETED", label: "Completed" },
              { id: "PAUSED_AT_GATE", label: "Gated" },
            ].map((st) => (
              <button
                key={st.id}
                onClick={() => setFilterStatus(st.id)}
                className={`px-2.5 py-1 rounded-md transition-colors ${
                  filterStatus === st.id
                    ? "bg-jarvis-card text-neutral-100 font-semibold shadow-sm"
                    : "text-neutral-400 hover:text-neutral-200"
                }`}
              >
                {st.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* 2-Column Workspace: Run List + Detailed Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left List (5 cols) */}
        <div className="lg:col-span-5 space-y-2.5">
          {filteredRuns.length === 0 ? (
            <div className="p-8 text-center text-neutral-500 text-xs rounded-xl bg-jarvis-panel border border-jarvis-border/60">
              No task runs match your filter criteria.
            </div>
          ) : (
            filteredRuns.map((run) => {
              const isSelected = selectedRun?.id === run.id;
              return (
                <div
                  key={run.id}
                  onClick={() => handleSelect(run)}
                  className={`p-4 rounded-xl border cursor-pointer transition-all ${
                    isSelected
                      ? "bg-jarvis-panel border-jarvis-cyan/70 shadow-[0_0_15px_rgba(56,189,248,0.15)]"
                      : "bg-jarvis-surface hover:bg-jarvis-panel/70 border-jarvis-border/60"
                  }`}
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <span
                      className={`text-[9px] font-mono px-2 py-0.5 rounded font-bold ${
                        run.status === "COMPLETED"
                          ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                          : run.status === "PAUSED_AT_GATE"
                          ? "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                          : "bg-jarvis-cyan/15 text-jarvis-cyan border border-jarvis-cyan/30"
                      }`}
                    >
                      {run.status}
                    </span>
                    <span className="text-[11px] font-mono text-neutral-400">
                      {run.node_count} nodes • {run.execution_time_ms.toFixed(0)}ms
                    </span>
                  </div>

                  <h4 className="font-sans text-sm font-medium text-neutral-200 line-clamp-2 leading-relaxed">
                    {run.prompt}
                  </h4>

                  <div className="mt-3 flex items-center justify-between text-[11px] font-mono text-neutral-500">
                    <span>{run.id}</span>
                    <span>{formatTimestamp(run.created_at)}</span>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Right Detail Pane (7 cols) */}
        <div className="lg:col-span-7 p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-5">
          {selectedRun ? (
            <>
              {/* Header */}
              <div className="flex items-start justify-between gap-4 border-b border-jarvis-border/60 pb-4">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-mono text-jarvis-cyan font-bold">
                      {selectedRun.id}
                    </span>
                    <span className="text-xs font-mono text-neutral-500">•</span>
                    <span className="text-xs font-mono text-neutral-400">
                      {formatTimestamp(selectedRun.created_at)}
                    </span>
                  </div>
                  <h3 className="font-sans font-bold text-base text-neutral-100">
                    {selectedRun.prompt}
                  </h3>
                </div>

                <button
                  onClick={() => handleReplay(selectedRun)}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-jarvis-surface hover:bg-jarvis-card border border-jarvis-border text-xs font-mono text-neutral-200 transition-colors shrink-0"
                  title="Re-run this command with current context"
                >
                  <RotateCcw className="w-3.5 h-3.5 text-jarvis-cyan" />
                  <span>Replay</span>
                </button>
              </div>

              {/* Timing & Metrics */}
              <div className="grid grid-cols-3 gap-3">
                <div className="p-3 rounded-lg bg-jarvis-surface border border-jarvis-border/60">
                  <span className="text-[11px] font-mono text-neutral-400">Status</span>
                  <div className="font-mono text-sm font-semibold text-emerald-400 mt-0.5">
                    {selectedRun.status}
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-jarvis-surface border border-jarvis-border/60">
                  <span className="text-[11px] font-mono text-neutral-400">Total Latency</span>
                  <div className="font-mono text-sm font-semibold text-neutral-200 mt-0.5">
                    {selectedRun.execution_time_ms.toFixed(1)}ms
                  </div>
                </div>
                <div className="p-3 rounded-lg bg-jarvis-surface border border-jarvis-border/60">
                  <span className="text-[11px] font-mono text-neutral-400">Task Nodes</span>
                  <div className="font-mono text-sm font-semibold text-jarvis-cyan mt-0.5">
                    {selectedRun.node_count} nodes
                  </div>
                </div>
              </div>

              {/* Decomposed DAG Nodes */}
              <div>
                <h4 className="text-xs font-mono uppercase tracking-wider text-neutral-400 font-semibold mb-3">
                  DAG Execution Sequence
                </h4>
                <div className="space-y-2.5">
                  {selectedRun.dag?.nodes?.map((node: any, idx: number) => (
                    <div
                      key={node.node_id || idx}
                      className="p-3.5 rounded-xl bg-jarvis-surface border border-jarvis-border/60 space-y-1.5"
                    >
                      <div className="flex items-center justify-between text-xs font-mono">
                        <span className="font-bold text-jarvis-cyan">
                          Node {idx + 1}: {node.model_target}
                        </span>
                        <span className="text-neutral-400">{node.latency_ms || 12}ms</span>
                      </div>
                      <p className="text-sm font-sans text-neutral-200 font-medium">
                        {node.title}
                      </p>
                      {node.output_result && (
                        <div className="p-2.5 rounded-lg bg-jarvis-canvas border border-jarvis-border/40 font-mono text-xs text-neutral-300 leading-relaxed max-h-36 overflow-y-auto">
                          {node.output_result}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <div className="py-20 text-center text-neutral-500 text-xs">
              Select an execution run from the list to inspect its durable trace.
            </div>
          )}
        </div>
      </div>

      {/* Voice Job Feed (Async Gemini Live + Home Lab Background Tasks) */}
      <section aria-label="Voice Job Feed" className="space-y-2">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-mono uppercase tracking-wider text-neutral-400">
            Voice Job Feed
          </h3>
          <span className="text-[11px] font-mono text-neutral-500">
            Gemini Live &amp; Home Lab Async Dispatches
          </span>
        </div>
        <LiveJobTray />
      </section>
    </div>
  );
}
