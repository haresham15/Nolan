"use client";

import React, { useState } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import {
  X,
  FileCode2,
  FileText,
  FileJson,
  File,
  Copy,
  Check,
  Sparkles,
  Send,
  Terminal,
  ExternalLink,
} from "lucide-react";

export function FilePreviewModal() {
  const { activeFilePreview, closeFilePreview, sendCommand } = useJarvisHudStore();
  const [copied, setCopied] = useState(false);
  const [askStatus, setAskStatus] = useState<string | null>(null);

  if (!activeFilePreview) return null;

  const handleCopy = () => {
    navigator.clipboard.writeText(activeFilePreview.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleAskArgon = () => {
    sendCommand(
      `Argon, inspect and explain the architectural implementation of file: ${activeFilePreview.path}`
    );
    setAskStatus("Dispatched to Argon ✓");
    setTimeout(() => setAskStatus(null), 3000);
  };

  const handlePatchFlash = () => {
    sendCommand(
      `Gemini Flash on Antigravity, review and optimize the code style for file: ${activeFilePreview.path}`
    );
    setAskStatus("Dispatched to agy Flash ✓");
    setTimeout(() => setAskStatus(null), 3000);
  };

  const getLanguageIcon = (lang: string) => {
    switch (lang) {
      case "typescript":
      case "javascript":
      case "python":
      case "rust":
        return <FileCode2 className="w-4 h-4 text-jarvis-cyan" />;
      case "json":
      case "yaml":
        return <FileJson className="w-4 h-4 text-jarvis-gold" />;
      case "markdown":
        return <FileText className="w-4 h-4 text-emerald-400" />;
      default:
        return <File className="w-4 h-4 text-neutral-400" />;
    }
  };

  const lines = activeFilePreview.content.split("\n");

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="file-preview-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md animate-in fade-in duration-200"
    >
      <div className="relative w-full max-w-5xl h-[85vh] flex flex-col bg-jarvis-panel border border-jarvis-border/80 rounded-2xl shadow-2xl overflow-hidden">
        {/* Header Bar */}
        <div className="flex items-center justify-between px-5 py-3.5 bg-jarvis-surface/90 border-b border-jarvis-border/60">
          <div className="flex items-center gap-3 min-w-0">
            <div className="p-2 rounded-lg bg-jarvis-card border border-jarvis-border/50">
              {getLanguageIcon(activeFilePreview.language)}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h3 id="file-preview-title" className="font-mono text-sm font-bold text-neutral-100 truncate">
                  {activeFilePreview.name}
                </h3>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-jarvis-cyan/10 text-jarvis-cyan border border-jarvis-cyan/30 uppercase">
                  {activeFilePreview.language}
                </span>
                <span className="text-[11px] font-mono text-neutral-400">
                  {activeFilePreview.lines} lines • {(activeFilePreview.size_bytes / 1024).toFixed(1)} KB
                </span>
              </div>
              <p className="text-xs font-mono text-neutral-400 truncate">
                {activeFilePreview.path}
              </p>
            </div>
          </div>

          {/* Action Toolbar */}
          <div className="flex items-center gap-2">
            <button
              onClick={handleAskArgon}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-jarvis-cyan/10 hover:bg-jarvis-cyan/20 text-jarvis-cyan border border-jarvis-cyan/30 text-xs font-mono transition-colors"
              title="Send to Gemini 4 Argon for Architecture Analysis"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>{askStatus || "Ask Argon"}</span>
            </button>
            <button
              onClick={handlePatchFlash}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 text-xs font-mono transition-colors"
              title="Dispatch to Gemini Flash on Antigravity for Micro-Editing"
            >
              <Terminal className="w-3.5 h-3.5" />
              <span>agy Flash Edit</span>
            </button>
            <button
              onClick={handleCopy}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-jarvis-card hover:bg-jarvis-border text-neutral-200 border border-jarvis-border text-xs font-mono transition-colors"
              title="Copy File Content to Clipboard"
            >
              {copied ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                  <span className="text-emerald-400">Copied</span>
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5 text-neutral-400" />
                  <span>Copy</span>
                </>
              )}
            </button>
            <button
              onClick={closeFilePreview}
              className="p-1.5 rounded-lg bg-jarvis-card hover:bg-red-500/20 hover:text-red-400 text-neutral-400 border border-jarvis-border transition-colors"
              title="Close Preview (Esc)"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Code Content Stream with Line Numbers */}
        <div className="flex-1 overflow-auto bg-jarvis-canvas p-4 font-mono text-xs select-text">
          <table className="w-full border-collapse">
            <tbody>
              {lines.map((line, idx) => (
                <tr key={idx} className="hover:bg-jarvis-surface/40 leading-relaxed">
                  <td className="w-12 text-right pr-4 text-neutral-600 select-none font-mono text-[11px] align-top py-0.5">
                    {idx + 1}
                  </td>
                  <td className="text-neutral-200 whitespace-pre font-mono text-xs py-0.5">
                    {line}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Footer Bar */}
        <div className="flex items-center justify-between px-5 py-2.5 bg-jarvis-surface/80 border-t border-jarvis-border/60 text-[11px] font-mono text-neutral-400">
          <div className="flex items-center gap-3">
            <span>Encoding: UTF-8</span>
            <span>LF</span>
            <span>Read-Only Sandbox Preview</span>
          </div>
          <div>
            <span>Press <kbd className="px-1.5 py-0.5 rounded bg-jarvis-card border border-jarvis-border text-neutral-300">Esc</kbd> to close</span>
          </div>
        </div>
      </div>
    </div>
  );
}
