"use client";

import React, { useEffect, useState } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import {
  FolderGit2,
  GitBranch,
  GitCommit,
  FileCode2,
  Layers,
  LayoutGrid,
  RotateCcw,
  CheckCircle2,
  AlertCircle,
  Eye,
  FileText,
  Terminal,
} from "lucide-react";

export function ProjectsView() {
  const { workspaceTree, openFilePreview } = useJarvisHudStore();
  const [activeTab, setActiveTab] = useState<"tree" | "diff" | "commits">("tree");
  const [diffData, setDiffData] = useState<any>(null);
  const [commits, setCommits] = useState<any[]>([]);
  const [revertStatus, setRevertStatus] = useState<string | null>(null);

  useEffect(() => {
    // Fetch live git diff
    fetch("http://127.0.0.1:8420/api/v1/telemetry/git/diff")
      .then((r) => r.json())
      .then((data) => setDiffData(data))
      .catch((e) => console.error("Failed to fetch git diff:", e));
  }, []);

  const handleTileGlaze = async () => {
    try {
      await fetch("http://127.0.0.1:8420/api/v1/glazewm/tile", { method: "POST" });
    } catch (e) {
      console.error("GlazeWM IPC error:", e);
    }
  };

  const handleRevert = async () => {
    try {
      const res = await fetch("http://127.0.0.1:8420/api/v1/git/revert", { method: "POST" });
      if (res.ok) {
        setRevertStatus("Working tree restored ✓");
        setTimeout(() => setRevertStatus(null), 3000);
      }
    } catch (e) {
      console.error("Revert error:", e);
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12 font-sans select-none">
      {/* Top Project Summary Banner */}
      <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-xs font-mono text-jarvis-cyan font-semibold px-2 py-0.5 rounded bg-jarvis-cyan/10 border border-jarvis-cyan/30">
              Antigravity Workspace
            </span>
            <span className="text-xs font-mono text-emerald-400 flex items-center gap-1">
              <GitBranch className="w-3.5 h-3.5" /> master
            </span>
          </div>
          <h2 className="text-xl font-bold text-neutral-100 tracking-tight">
            CustomJarvisConnector
          </h2>
          <p className="text-xs font-mono text-neutral-400 mt-1">
            c:\Users\hares\OneDrive\Desktop\CS_Projects\CustomJarvisConnector
          </p>
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-2">
          <button
            onClick={handleTileGlaze}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-jarvis-surface hover:bg-jarvis-card border border-jarvis-border text-xs font-mono text-neutral-200 transition-colors"
            title="Snap 65% Antigravity / 35% J.A.R.V.I.S. HUD"
          >
            <LayoutGrid className="w-3.5 h-3.5 text-jarvis-cyan" />
            <span>Tile GlazeWM (65/35)</span>
          </button>
          <button
            onClick={handleRevert}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-jarvis-surface hover:bg-jarvis-card border border-jarvis-border text-xs font-mono text-amber-400 transition-colors"
            title="Discard uncommitted working tree changes"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>{revertStatus || "Revert Tree"}</span>
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-jarvis-border/60 gap-4 text-sm font-sans font-medium">
        <button
          onClick={() => setActiveTab("tree")}
          className={`pb-2 transition-colors border-b-2 ${
            activeTab === "tree"
              ? "border-jarvis-cyan text-neutral-100"
              : "border-transparent text-neutral-400 hover:text-neutral-200"
          }`}
        >
          Files Explorer
        </button>
        <button
          onClick={() => setActiveTab("diff")}
          className={`pb-2 transition-colors border-b-2 ${
            activeTab === "diff"
              ? "border-jarvis-cyan text-neutral-100"
              : "border-transparent text-neutral-400 hover:text-neutral-200"
          }`}
        >
          Git Diffs & Changes
        </button>
      </div>

      {/* TAB 1: FILE EXPLORER */}
      {activeTab === "tree" && (
        <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
          <h3 className="text-sm font-bold text-neutral-200">Monorepo Packages & Services</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 rounded-xl bg-jarvis-surface border border-jarvis-border/60 space-y-2">
              <span className="text-xs font-mono text-jarvis-cyan font-semibold">apps/hud-frontend</span>
              <p className="text-xs text-neutral-300">
                Next.js 15 App Router, React 19, Tailwind CSS, Zustand HUD Command Deck.
              </p>
              <button
                onClick={() => openFilePreview("apps/hud-frontend/src/app/page.tsx")}
                className="text-xs font-mono text-jarvis-cyan hover:underline flex items-center gap-1 pt-1"
              >
                Inspect page.tsx <Eye className="w-3 h-3" />
              </button>
            </div>

            <div className="p-4 rounded-xl bg-jarvis-surface border border-jarvis-border/60 space-y-2">
              <span className="text-xs font-mono text-emerald-400 font-semibold">services/orchestrator-daemon</span>
              <p className="text-xs text-neutral-300">
                FastAPI Python 3.12+ backend on Port 8420 with LangGraph agents and DPAPI security.
              </p>
              <button
                onClick={() => openFilePreview("services/orchestrator-daemon/main.py")}
                className="text-xs font-mono text-jarvis-cyan hover:underline flex items-center gap-1 pt-1"
              >
                Inspect main.py <Eye className="w-3 h-3" />
              </button>
            </div>

            <div className="p-4 rounded-xl bg-jarvis-surface border border-jarvis-border/60 space-y-2">
              <span className="text-xs font-mono text-amber-400 font-semibold">packages/voice-pipeline</span>
              <p className="text-xs text-neutral-300">
                Wispr Flow context-aware dictation engine, filler word stripper & Faster-Whisper.
              </p>
              <button
                onClick={() => openFilePreview("packages/voice-pipeline/voice_pipeline/wispr_flow.py")}
                className="text-xs font-mono text-jarvis-cyan hover:underline flex items-center gap-1 pt-1"
              >
                Inspect wispr_flow.py <Eye className="w-3 h-3" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: GIT DIFFS */}
      {activeTab === "diff" && (
        <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-neutral-200">Working Tree Diff Status</h3>
            <span className="text-xs font-mono text-neutral-400">
              {diffData?.has_diff ? "Modified files detected" : "Working tree clean ✓"}
            </span>
          </div>

          {diffData?.has_diff ? (
            <div className="p-4 rounded-xl bg-jarvis-canvas border border-jarvis-border font-mono text-xs text-neutral-200 overflow-x-auto whitespace-pre">
              {diffData.diff_text}
            </div>
          ) : (
            <div className="p-12 text-center text-neutral-500 text-xs rounded-xl bg-jarvis-surface border border-jarvis-border/60">
              All files match HEAD. Working tree clean.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
