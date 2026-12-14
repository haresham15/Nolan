"use client";

import React, { useEffect, useState } from "react";
import { Brain, Search, Plus, Trash2, Pin, ShieldCheck, Tag } from "lucide-react";

interface EpisodicMemory {
  id: string;
  namespace: string;
  fact_text: string;
  confidence_score: number;
  updated_at: string;
}

const DEFAULT_EPISODIC_MEMORIES: EpisodicMemory[] = [
  {
    id: "mem-1",
    namespace: "PERSONAL",
    fact_text: "Prefers British wit persona with concise, direct responses and zero sycophantic filler.",
    confidence_score: 0.98,
    updated_at: "Today, 10:00 AM",
  },
  {
    id: "mem-2",
    namespace: "ENVIRONMENT",
    fact_text: "Desk lighting calibrated to 5000K daylight at 80% brightness during Deep Sprint coding sessions.",
    confidence_score: 0.95,
    updated_at: "Yesterday, 3:30 PM",
  },
  {
    id: "mem-3",
    namespace: "WORKSPACE",
    fact_text: "Active development project is CustomJarvisConnector at c:\\Users\\hares\\OneDrive\\Desktop\\CS_Projects\\CustomJarvisConnector.",
    confidence_score: 1.0,
    updated_at: "Today, 9:15 AM",
  },
  {
    id: "mem-4",
    namespace: "ACADEMIC",
    fact_text: "Enrolled in Autumn 2026 courses: CSE 3461 (Networking), CSE 3901 (Web Apps), HIST 3270 (Global WWI).",
    confidence_score: 0.99,
    updated_at: "Nov 12, 2026",
  },
];

const formatDate = (d: string) => {
  const parsed = new Date(d);
  return isNaN(parsed.getTime()) ? d : parsed.toLocaleDateString();
};

export function MemoryView() {
  const [memories, setMemories] = useState<EpisodicMemory[]>(DEFAULT_EPISODIC_MEMORIES);
  const [namespaceFilter, setNamespaceFilter] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchLatencyMs, setSearchLatencyMs] = useState<number | null>(null);
  const [newNamespace, setNewNamespace] = useState("PERSONAL");
  const [newFactText, setNewFactText] = useState("");
  const [isAdding, setIsAdding] = useState(false);

  const fetchMemories = (query = "", ns = "ALL") => {
    const trimmed = query.trim();
    const url = trimmed
      ? `http://127.0.0.1:8420/api/v1/memories/search?q=${encodeURIComponent(trimmed)}&namespace=${encodeURIComponent(ns)}&top_k=15`
      : `http://127.0.0.1:8420/api/v1/memories${ns !== "ALL" ? `?namespace=${encodeURIComponent(ns)}` : ""}`;
    fetch(url)
      .then((r) => r.json())
      .then((data) => {
        if (Array.isArray(data)) {
          setMemories(data);
          setSearchLatencyMs(null);
        } else if (Array.isArray(data.results)) {
          setMemories(data.results);
          setSearchLatencyMs(typeof data.latency_ms === "number" ? data.latency_ms : null);
        } else if (Array.isArray(data.memories)) {
          setMemories(data.memories);
          setSearchLatencyMs(null);
        }
      })
      .catch(() => console.warn("Daemon offline; displaying cached episodic memories"));
  };

  useEffect(() => {
    fetchMemories(searchQuery, namespaceFilter);
  }, [searchQuery, namespaceFilter]);

  const handleAddMemory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newFactText.trim()) return;
    try {
      const res = await fetch("http://127.0.0.1:8420/api/v1/memories", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          namespace: newNamespace,
          fact_text: newFactText,
          confidence_score: 1.0,
        }),
      });
      if (res.ok) {
        setNewFactText("");
        setIsAdding(false);
        fetchMemories(searchQuery, namespaceFilter);
      }
    } catch (e) {
      console.error("Failed to add memory:", e);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      const res = await fetch(`http://127.0.0.1:8420/api/v1/memories/${id}`, {
        method: "DELETE",
      });
      if (res.ok) {
        setMemories((prev) => prev.filter((m) => m.id !== id));
      }
    } catch (e) {
      console.error("Failed to delete memory:", e);
    }
  };

  const filteredMemories = memories.filter((m) => {
    const matchesNs = namespaceFilter === "ALL" || m.namespace === namespaceFilter;
    const matchesQ =
      !searchQuery ||
      m.fact_text.toLowerCase().includes(searchQuery.toLowerCase()) ||
      m.namespace.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesNs && matchesQ;
  });

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12 font-sans select-none">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-jarvis-border/70">
        <div>
          <h2 className="text-xl font-bold text-neutral-100 tracking-tight">
            Memory
          </h2>
          {searchLatencyMs !== null && (
            <span className="text-[11px] font-mono text-jarvis-cyan">
              Semantic vector recall: {searchLatencyMs}ms
            </span>
          )}
        </div>

        <button
          onClick={() => setIsAdding(!isAdding)}
          className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-jarvis-cyan hover:bg-jarvis-cyan/90 text-neutral-950 font-sans font-semibold text-xs transition-colors"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Add Memory</span>
        </button>
      </div>

      {/* Add Memory Drawer */}
      {isAdding && (
        <form onSubmit={handleAddMemory} className="p-4 rounded-xl bg-jarvis-panel border border-jarvis-border space-y-3">
          <h3 className="text-xs font-semibold text-neutral-200">
            New Memory
          </h3>
          <div className="flex gap-3">
            <select
              value={newNamespace}
              onChange={(e) => setNewNamespace(e.target.value)}
              className="bg-jarvis-surface border border-jarvis-border rounded-lg px-3 py-2 text-xs font-mono text-neutral-200 focus:outline-none"
            >
              <option value="PERSONAL">PERSONAL</option>
              <option value="CODING">CODING</option>
              <option value="SMART_HOME">SMART_HOME</option>
              <option value="SCHOOL">SCHOOL</option>
            </select>
            <input
              type="text"
              value={newFactText}
              onChange={(e) => setNewFactText(e.target.value)}
              placeholder="E.g. Prefers Next.js 15 App Router with Zustand over Redux..."
              className="flex-1 bg-jarvis-surface border border-jarvis-border rounded-lg px-4 py-2 text-xs text-neutral-100 focus:outline-none focus:border-jarvis-cyan"
            />
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-jarvis-cyan text-neutral-950 font-bold text-xs"
            >
              Save Fact
            </button>
          </div>
        </form>
      )}

      {/* Filter Bar */}
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <div className="flex flex-wrap items-center gap-1.5 bg-jarvis-panel rounded-lg p-1 border border-jarvis-border text-xs font-mono max-w-full">
          {["ALL", "CODING", "SMART_HOME", "SCHOOL", "PERSONAL"].map((ns) => (
            <button
              key={ns}
              onClick={() => setNamespaceFilter(ns)}
              className={`px-3 py-1 rounded-md transition-colors ${
                namespaceFilter === ns
                  ? "bg-jarvis-card text-neutral-100 font-semibold shadow-sm"
                  : "text-neutral-400 hover:text-neutral-200"
              }`}
            >
              {ns}
            </button>
          ))}
        </div>

        <div className="relative w-full sm:w-auto">
          <Search className="w-3.5 h-3.5 text-neutral-500 absolute left-2.5 top-2.5" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search memories..."
            className="w-full sm:w-52 bg-jarvis-panel border border-jarvis-border rounded-lg pl-8 pr-3 py-1.5 text-xs text-neutral-200 placeholder-neutral-500 focus:outline-none font-mono"
          />
        </div>
      </div>

      {/* Memory Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filteredMemories.map((mem) => (
          <div
            key={mem.id}
            className="p-5 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 flex flex-col justify-between space-y-3"
          >
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-jarvis-surface text-neutral-300 border border-jarvis-border font-bold">
                  {mem.namespace}
                </span>
                <span className="text-[10px] font-mono text-emerald-400 font-bold">
                  {(mem.confidence_score * 100).toFixed(0)}% Confidence
                </span>
              </div>
              <p className="text-sm font-sans text-neutral-100 leading-relaxed">
                {mem.fact_text}
              </p>
            </div>

            <div className="pt-2 border-t border-jarvis-border/50 flex items-center justify-between text-[11px] font-mono text-neutral-400">
              <span>{formatDate(mem.updated_at)}</span>
              <button
                onClick={() => handleDelete(mem.id)}
                className="text-neutral-500 hover:text-red-400 transition-colors p-1"
                title="Delete memory record"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
