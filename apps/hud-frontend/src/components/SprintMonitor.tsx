"use client";

import React, { useEffect, useState } from "react";
import { GitCommit, FolderGit2, Radio, CheckCircle, Terminal, RefreshCw } from "lucide-react";

export function SprintMonitor() {
  const [gitDiff, setGitDiff] = useState<any>({ has_diff: false, stats: { additions: 0, deletions: 0, total_files: 0 }, files_changed: [] });
  const [commits, setCommits] = useState<any[]>([]);

  const fetchGitData = async () => {
    try {
      const [diffRes, commitsRes] = await Promise.all([
        fetch("http://127.0.0.1:8420/api/v1/git/diff"),
        fetch("http://127.0.0.1:8420/api/v1/git/commits?limit=3"),
      ]);
      if (diffRes.ok) setGitDiff(await diffRes.json());
      if (commitsRes.ok) setCommits(await commitsRes.json());
    } catch (e) {
      // Daemon offline / simulated
    }
  };

  useEffect(() => {
    fetchGitData();
    const interval = setInterval(fetchGitData, 5000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <FolderGit2 className="w-4 h-4 text-jarvis-cyan" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Antigravity & Git Sprint
          </span>
        </div>
        <button
          onClick={fetchGitData}
          className="text-neutral-400 hover:text-jarvis-cyan transition-colors"
          title="Refresh Git Status"
        >
          <RefreshCw className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="space-y-3">
        <div className="flex items-center justify-between p-2 rounded bg-jarvis-card/70 border border-jarvis-border text-xs font-mono">
          <span className="text-neutral-400">Active Workspace:</span>
          <span className="text-neutral-200 font-semibold truncate max-w-[180px]">
            CustomJarvisConnector
          </span>
        </div>

        <div className="flex items-center justify-between p-2 rounded bg-jarvis-card/70 border border-jarvis-border text-xs font-mono">
          <span className="text-neutral-400">Working Tree:</span>
          <span className="flex items-center gap-1.5 text-emerald-400">
            <GitCommit className="w-3.5 h-3.5" />
            {gitDiff.has_diff
              ? `Modified (${gitDiff.files_changed.length} files)`
              : "Clean HEAD"}
          </span>
        </div>

        {/* Recent Commits */}
        {commits.length > 0 && (
          <div className="space-y-1">
            <span className="text-[10px] font-mono text-neutral-400 uppercase tracking-wider">
              Recent Commits:
            </span>
            <div className="space-y-1">
              {commits.map((c, i) => (
                <div
                  key={i}
                  className="p-1.5 rounded bg-jarvis-surface border border-jarvis-border/40 text-[10px] font-mono flex items-center justify-between"
                >
                  <span className="text-jarvis-cyan font-bold">{c.hash}</span>
                  <span className="text-neutral-300 truncate max-w-[160px]">{c.message}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Live Ports */}
        <div className="space-y-1.5">
          <span className="text-[10px] font-mono text-neutral-400 uppercase tracking-wider">
            Local Daemon & Services:
          </span>
          <div className="grid grid-cols-2 gap-2">
            <div className="flex items-center justify-between p-2 rounded bg-jarvis-surface border border-jarvis-border/50 text-[11px] font-mono">
              <span className="text-neutral-300">FastAPI Daemon</span>
              <span className="text-emerald-400 font-semibold">:8420</span>
            </div>
            <div className="flex items-center justify-between p-2 rounded bg-jarvis-surface border border-jarvis-border/50 text-[11px] font-mono">
              <span className="text-neutral-300">HUD Frontend</span>
              <span className="text-emerald-400 font-semibold">:3000</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
