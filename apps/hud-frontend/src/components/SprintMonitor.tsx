"use client";

import React from "react";
import { GitCommit, FolderGit2, Radio, CheckCircle, Terminal } from "lucide-react";

export function SprintMonitor() {
  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <FolderGit2 className="w-4 h-4 text-jarvis-cyan" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Antigravity & Git Sprint
          </span>
        </div>
        <span className="text-[10px] font-mono text-jarvis-cyan bg-jarvis-cyan/10 px-2 py-0.5 rounded border border-jarvis-cyan/30">
          agy CLI v1.2.11
        </span>
      </div>

      <div className="space-y-3">
        <div className="flex items-center justify-between p-2 rounded bg-jarvis-card/70 border border-jarvis-border text-xs font-mono">
          <span className="text-neutral-400">Active Workspace:</span>
          <span className="text-neutral-200 font-semibold truncate max-w-[180px]">
            CustomJarvisConnector
          </span>
        </div>

        <div className="flex items-center justify-between p-2 rounded bg-jarvis-card/70 border border-jarvis-border text-xs font-mono">
          <span className="text-neutral-400">Branch Status:</span>
          <span className="flex items-center gap-1.5 text-emerald-400">
            <GitCommit className="w-3.5 h-3.5" /> main (Clean)
          </span>
        </div>

        {/* Live Ports */}
        <div className="space-y-1.5">
          <span className="text-[11px] font-mono text-neutral-400">Local Daemon & Services:</span>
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
