"use client";

import React, { useState } from "react";
import { FileCode, Plus, Minus, Check, X, Copy } from "lucide-react";

interface CodeDiffViewerProps {
  diffText: string;
  fileName?: string;
  onClose?: () => void;
  onApprove?: () => void;
  onReject?: () => void;
}

export function CodeDiffViewer({
  diffText,
  fileName = "telemetry_hook.ts",
  onClose,
  onApprove,
  onReject,
}: CodeDiffViewerProps) {
  const [copied, setCopied] = useState(false);

  const lines = diffText.split("\n");
  const additions = lines.filter((l) => l.startsWith("+") && !l.startsWith("+++")).length;
  const deletions = lines.filter((l) => l.startsWith("-") && !l.startsWith("---")).length;

  const handleCopy = () => {
    navigator.clipboard.writeText(diffText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="bg-jarvis-panel border border-jarvis-border/80 rounded-xl overflow-hidden shadow-2xl backdrop-blur-md flex flex-col font-mono text-xs">
      {/* Header bar */}
      <div className="flex items-center justify-between px-4 py-2.5 bg-jarvis-surface/90 border-b border-jarvis-border/60">
        <div className="flex items-center gap-2">
          <FileCode className="w-4 h-4 text-jarvis-cyan" />
          <span className="font-semibold text-neutral-100">{fileName}</span>
          <span className="text-[10px] text-emerald-400 bg-emerald-500/10 px-1.5 py-0.2 rounded border border-emerald-500/20">
            +{additions}
          </span>
          <span className="text-[10px] text-red-400 bg-red-500/10 px-1.5 py-0.2 rounded border border-red-500/20">
            -{deletions}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleCopy}
            className="p-1 rounded bg-jarvis-card hover:bg-jarvis-border text-neutral-400 hover:text-neutral-200 transition-colors flex items-center gap-1 text-[10px]"
            title="Copy Diff"
          >
            <Copy className="w-3 h-3" />
            <span>{copied ? "Copied" : "Copy"}</span>
          </button>
          {onClose && (
            <button
              onClick={onClose}
              className="p-1 rounded hover:bg-jarvis-border text-neutral-400 hover:text-neutral-200"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Diff Code View */}
      <div className="p-3 max-h-80 overflow-y-auto bg-jarvis-canvas/90 space-y-0.5 leading-relaxed text-[11px]">
        {lines.map((line, idx) => {
          const isAdd = line.startsWith("+") && !line.startsWith("+++");
          const isDel = line.startsWith("-") && !line.startsWith("---");
          const isHeader = line.startsWith("@@") || line.startsWith("diff");

          return (
            <div
              key={idx}
              className={`flex items-start px-2 py-0.5 rounded-sm ${
                isAdd
                  ? "bg-emerald-950/40 text-emerald-300 border-l-2 border-emerald-400"
                  : isDel
                  ? "bg-red-950/40 text-red-300 border-l-2 border-red-400"
                  : isHeader
                  ? "bg-jarvis-surface text-jarvis-cyan font-semibold text-[10px]"
                  : "text-neutral-300 hover:bg-jarvis-surface/40"
              }`}
            >
              <span className="w-8 select-none text-[9px] text-neutral-600 font-mono text-right mr-3">
                {idx + 1}
              </span>
              <span className="w-4 select-none text-center mr-1 font-bold">
                {isAdd ? "+" : isDel ? "-" : " "}
              </span>
              <pre className="flex-1 font-mono overflow-x-auto whitespace-pre-wrap">
                {line.startsWith("+") || line.startsWith("-") ? line.substring(1) : line}
              </pre>
            </div>
          );
        })}
      </div>

      {/* Action Footer */}
      {(onApprove || onReject) && (
        <div className="flex items-center justify-end gap-2 p-2.5 bg-jarvis-surface/80 border-t border-jarvis-border/60">
          {onReject && (
            <button
              onClick={onReject}
              className="px-3 py-1 rounded bg-jarvis-card hover:bg-jarvis-border text-neutral-300 border border-jarvis-border text-[11px] flex items-center gap-1 transition-colors"
            >
              <X className="w-3 h-3 text-red-400" />
              <span>Reject Patch</span>
            </button>
          )}
          {onApprove && (
            <button
              onClick={onApprove}
              className="px-3 py-1 rounded bg-jarvis-cyan/20 hover:bg-jarvis-cyan/30 text-jarvis-cyan border border-jarvis-cyan/40 text-[11px] font-semibold flex items-center gap-1 transition-colors"
            >
              <Check className="w-3 h-3" />
              <span>Apply to Working Tree</span>
            </button>
          )}
        </div>
      )}
    </div>
  );
}
