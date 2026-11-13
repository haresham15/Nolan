"use client";

import React, { useState } from "react";
import { Database, Search, Bookmark, Tag } from "lucide-react";

export function MemoryVault() {
  const [filter, setFilter] = useState("ALL");

  const memories = [
    { namespace: "CODING", fact: "User prefers Next.js 15 App Router with Zustand over Redux.", confidence: 0.98 },
    { namespace: "SMART_HOME", fact: "Desk bias lighting strictly set to 6500K during DaVinci grading sessions.", confidence: 0.95 },
    { namespace: "SCHOOL", fact: "CSE 3461 professor requires IEEE citation style on all networking labs.", confidence: 0.99 },
    { namespace: "PERSONAL", fact: "Prefers concise, dry transatlantic British tone with minimal pleasantries.", confidence: 1.0 },
  ];

  const filtered = filter === "ALL" ? memories : memories.filter((m) => m.namespace === filter);

  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <Database className="w-4 h-4 text-jarvis-cyan" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Episodic Memory Vault (pgvector)
          </span>
        </div>
        <span className="text-[10px] font-mono text-neutral-400">Dim: 1536</span>
      </div>

      {/* Filter Chips */}
      <div className="flex items-center gap-1.5 mb-3 overflow-x-auto pb-1">
        {["ALL", "CODING", "SMART_HOME", "SCHOOL", "PERSONAL"].map((ns) => (
          <button
            key={ns}
            onClick={() => setFilter(ns)}
            className={`px-2 py-0.5 rounded text-[10px] font-mono border transition-colors ${
              filter === ns
                ? "bg-jarvis-cyan/20 text-jarvis-cyan border-jarvis-cyan/40"
                : "bg-jarvis-card text-neutral-400 border-jarvis-border hover:border-jarvis-border"
            }`}
          >
            {ns}
          </button>
        ))}
      </div>

      <div className="space-y-2 max-h-40 overflow-y-auto">
        {filtered.map((m, idx) => (
          <div
            key={idx}
            className="p-2 rounded bg-jarvis-card/70 border border-jarvis-border/50 text-xs font-mono"
          >
            <div className="flex items-center justify-between text-[10px] text-neutral-400 mb-1">
              <span className="text-jarvis-cyan">[{m.namespace}]</span>
              <span>Score: {(m.confidence * 100).toFixed(0)}%</span>
            </div>
            <p className="text-neutral-200 text-[11px] leading-relaxed">{m.fact}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
