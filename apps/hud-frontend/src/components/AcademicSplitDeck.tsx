"use client";

import React from "react";
import { BookOpen, GraduationCap, CheckCircle2, SplitSquareVertical } from "lucide-react";

export function AcademicSplitDeck() {
  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <GraduationCap className="w-4 h-4 text-jarvis-gold" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Academic Split-Brain Engine (Gemini + ChatGPT)
          </span>
        </div>
        <span className="text-[10px] font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 flex items-center gap-1">
          <CheckCircle2 className="w-3 h-3" /> Canvas Connected
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {/* Pane 1: Canvas Rubric & Ground Truth */}
        <div className="p-3 rounded-lg bg-jarvis-card/80 border border-jarvis-border">
          <div className="flex items-center gap-1.5 pb-2 mb-2 border-b border-jarvis-border/40 text-xs font-mono text-neutral-300 font-semibold">
            <BookOpen className="w-3.5 h-3.5 text-jarvis-cyan" />
            <span>Canvas Rubric Ground Truth</span>
          </div>
          <div className="space-y-1.5 text-[11px] font-mono text-neutral-400">
            <div>• Thesis Statement (15 pts)</div>
            <div>• Primary Source Citations (25 pts)</div>
            <div>• Counter-Argument Analysis (20 pts)</div>
            <div>• Historical Accuracy Check (20 pts)</div>
          </div>
        </div>

        {/* Pane 2: Dual Branch Execution */}
        <div className="p-3 rounded-lg bg-jarvis-card/80 border border-jarvis-border">
          <div className="flex items-center gap-1.5 pb-2 mb-2 border-b border-jarvis-border/40 text-xs font-mono text-neutral-300 font-semibold">
            <SplitSquareVertical className="w-3.5 h-3.5 text-jarvis-gold" />
            <span>Dual-Branch Synthesis</span>
          </div>
          <div className="space-y-2 text-[11px] font-mono">
            <div className="p-1.5 rounded bg-jarvis-surface border border-jarvis-cyan/30 text-jarvis-cyan">
              <strong>Gemini Pro:</strong> 4 Historical readings synthesized with exact pagination citations.
            </div>
            <div className="p-1.5 rounded bg-jarvis-surface border border-jarvis-gold/30 text-jarvis-gold">
              <strong>ChatGPT:</strong> 3-tier thesis argument drafted with stylistic naturalization pass.
            </div>
          </div>
        </div>

        {/* Pane 3: Hydrogen Verified Synthesis */}
        <div className="p-3 rounded-lg bg-jarvis-card/80 border border-emerald-500/30">
          <div className="flex items-center gap-1.5 pb-2 mb-2 border-b border-jarvis-border/40 text-xs font-mono text-emerald-400 font-semibold">
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>Hydrogen Verification</span>
          </div>
          <p className="text-[11px] font-mono text-neutral-300 leading-relaxed mb-2">
            Discrepancy scan: 0 contradictions. Synthesized draft staged in Google Drive workspace for review.
          </p>
          <button className="w-full py-1 rounded bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 text-[10px] font-mono transition-colors">
            Inspect Google Doc Draft
          </button>
        </div>
      </div>
    </div>
  );
}
