"use client";

import React, { useState, useEffect } from "react";
import { Database, Search, Bookmark, Tag, Plus, Trash2, Check, X } from "lucide-react";

interface MemoryItem {
  id: string;
  namespace: string;
  fact_text: string;
  confidence_score: number;
  updated_at?: string;
}

export function MemoryVault() {
  const [filter, setFilter] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [isAdding, setIsAdding] = useState(false);
  const [newNamespace, setNewNamespace] = useState("CODING");
  const [newFactText, setNewFactText] = useState("");

  const fetchMemories = async () => {
    try {
      let url = "http://127.0.0.1:8420/api/v1/memories";
      const params = new URLSearchParams();
      if (filter !== "ALL") params.append("namespace", filter);
      if (searchQuery.trim()) params.append("query", searchQuery.trim());
      if (params.toString()) url += `?${params.toString()}`;

      const res = await fetch(url);
      if (res.ok) {
        setMemories(await res.json());
      }
    } catch (err) {
      // Fallback
    }
  };

  useEffect(() => {
    fetchMemories();
  }, [filter, searchQuery]);

  const handleAddMemory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newFactText.trim()) return;

    try {
      const res = await fetch("http://127.0.0.1:8420/api/v1/memories", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          namespace: newNamespace,
          fact_text: newFactText.trim(),
          confidence: 1.0,
        }),
      });
      if (res.ok) {
        setNewFactText("");
        setIsAdding(false);
        fetchMemories();
      }
    } catch (err) {
      console.error("Failed to add memory:", err);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      const res = await fetch(`http://127.0.0.1:8420/api/v1/memories/${id}`, {
        method: "DELETE",
      });
      if (res.ok) {
        fetchMemories();
      }
    } catch (err) {
      console.error("Failed to delete memory:", err);
    }
  };

  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <Database className="w-4 h-4 text-jarvis-cyan" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Episodic Memory Vault (pgvector)
          </span>
        </div>
        <button
          onClick={() => setIsAdding(!isAdding)}
          className="p-1 rounded bg-jarvis-card hover:bg-jarvis-border text-neutral-300 hover:text-jarvis-cyan transition-colors"
          title="Add Memory"
        >
          {isAdding ? <X className="w-3.5 h-3.5" /> : <Plus className="w-3.5 h-3.5" />}
        </button>
      </div>

      {/* Add Memory Form */}
      {isAdding && (
        <form onSubmit={handleAddMemory} className="p-2.5 rounded-lg bg-jarvis-surface border border-jarvis-cyan/40 mb-3 space-y-2">
          <div className="flex items-center gap-2">
            <select
              value={newNamespace}
              onChange={(e) => setNewNamespace(e.target.value)}
              className="bg-jarvis-card border border-jarvis-border rounded px-2 py-1 text-[11px] font-mono text-neutral-200"
            >
              <option value="CODING">CODING</option>
              <option value="SMART_HOME">SMART_HOME</option>
              <option value="SCHOOL">SCHOOL</option>
              <option value="PERSONAL">PERSONAL</option>
            </select>
            <input
              type="text"
              placeholder="Enter fact or user preference..."
              value={newFactText}
              onChange={(e) => setNewFactText(e.target.value)}
              className="flex-1 bg-jarvis-canvas border border-jarvis-border rounded px-2 py-1 text-xs font-mono text-neutral-100 focus:outline-none focus:border-jarvis-cyan"
            />
          </div>
          <div className="flex justify-end gap-1.5">
            <button
              type="button"
              onClick={() => setIsAdding(false)}
              className="px-2 py-1 rounded bg-jarvis-card text-[10px] font-mono text-neutral-400"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-2.5 py-1 rounded bg-jarvis-cyan/20 hover:bg-jarvis-cyan/30 text-jarvis-cyan border border-jarvis-cyan/40 text-[10px] font-mono flex items-center gap-1"
            >
              <Check className="w-3 h-3" />
              <span>Save Fact</span>
            </button>
          </div>
        </form>
      )}

      {/* Search Bar */}
      <div className="relative mb-2.5">
        <Search className="w-3 h-3 absolute left-2.5 top-2.5 text-neutral-500" />
        <input
          type="text"
          placeholder="Semantic filter across memories..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          className="w-full bg-jarvis-canvas/80 border border-jarvis-border rounded-lg pl-8 pr-3 py-1.5 text-xs font-mono text-neutral-200 placeholder-neutral-500 focus:outline-none focus:border-jarvis-cyan"
        />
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

      <div className="space-y-2 max-h-48 overflow-y-auto">
        {memories.map((m) => (
          <div
            key={m.id}
            className="p-2 rounded bg-jarvis-card/70 border border-jarvis-border/50 text-xs font-mono group relative hover:border-jarvis-border"
          >
            <div className="flex items-center justify-between text-[10px] text-neutral-400 mb-1">
              <span className="text-jarvis-cyan">[{m.namespace}]</span>
              <div className="flex items-center gap-2">
                <span>Score: {Math.round(m.confidence_score * 100)}%</span>
                <button
                  onClick={() => handleDelete(m.id)}
                  className="opacity-0 group-hover:opacity-100 text-neutral-500 hover:text-red-400 transition-opacity"
                  title="Delete Fact"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            </div>
            <p className="text-neutral-200 text-[11px] leading-relaxed">{m.fact_text}</p>
          </div>
        ))}
        {memories.length === 0 && (
          <div className="py-4 text-center text-xs font-mono text-neutral-500">
            No memories match current filter.
          </div>
        )}
      </div>
    </div>
  );
}
