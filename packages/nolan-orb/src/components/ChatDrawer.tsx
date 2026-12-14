"use client";

import React, { useState } from "react";
import { Eye, Send, Sparkles } from "lucide-react";
import { OrbChatMessage } from "../types";

export interface ChatDrawerProps {
  messages: OrbChatMessage[];
  onSendMessage: (text: string) => void;
  onInspectCommand?: (query: string) => void;
  placeholder?: string;
  compact?: boolean;
}

export function ChatDrawer({
  messages,
  onSendMessage,
  onInspectCommand,
  placeholder = "Ask Nolan, or type /inspect <focus>...",
  compact = false,
}: ChatDrawerProps) {
  const [input, setInput] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed) return;
    if (trimmed.toLowerCase().startsWith("/inspect") && onInspectCommand) {
      const q = trimmed.slice("/inspect".length).trim() || "Inspect and summarize the key elements on this page.";
      onInspectCommand(q);
    } else {
      onSendMessage(trimmed);
    }
    setInput("");
  };

  return (
    <div className={`flex flex-col bg-neutral-950/75 border border-amber-500/25 rounded-2xl backdrop-blur-xl overflow-hidden ${compact ? "h-64" : "h-full"}`}>
      <div className="px-3.5 py-2.5 border-b border-amber-500/20 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-mono text-amber-200">
          <Sparkles className="w-3.5 h-3.5 text-amber-400" aria-hidden="true" />
          <span>NOLAN STREAM</span>
        </div>
        {onInspectCommand && (
          <button
            type="button"
            onClick={() => onInspectCommand("Inspect the active page and highlight key data.")}
            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-500/15 border border-amber-400/40 text-[11px] font-mono text-amber-200 hover:bg-amber-500/25"
          >
            <Eye className="w-3 h-3" aria-hidden="true" />
            /inspect
          </button>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-2.5 text-xs">
        {messages.length === 0 ? (
          <p className="text-neutral-400 font-mono text-[11px]">
            Speak to Nolan or type a goal. Use /inspect to analyze any active Dia tab.
          </p>
        ) : (
          messages.map((m) => (
            <div
              key={m.id}
              className={`p-2.5 rounded-xl border ${
                m.role === "USER"
                  ? "bg-amber-500/10 border-amber-400/30 text-amber-50 ml-4"
                  : m.role === "SYSTEM"
                    ? "bg-sky-500/10 border-sky-400/30 text-sky-100 font-mono text-[11px]"
                    : "bg-neutral-900/80 border-neutral-700/60 text-neutral-100 mr-4"
              }`}
            >
              <div className="flex items-center justify-between text-[10px] font-mono text-neutral-400 mb-1">
                <span>{m.role}</span>
                <span>{m.timestamp}</span>
              </div>
              <div className="whitespace-pre-wrap leading-relaxed">{m.text}</div>
              {typeof m.highlightsCount === "number" && m.highlightsCount > 0 && (
                <div className="mt-1.5 text-[10px] font-mono text-amber-300">
                  Highlighted {m.highlightsCount} target element(s) on active tab
                </div>
              )}
            </div>
          ))
        )}
      </div>

      <form onSubmit={handleSubmit} className="p-2.5 border-t border-amber-500/20 flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={placeholder}
          aria-label="Message Nolan"
          className="flex-1 min-w-0 px-3 py-1.5 rounded-lg bg-neutral-900/90 border border-neutral-700/80 text-xs text-neutral-100 placeholder:text-neutral-500 focus:outline-none focus:border-amber-400"
        />
        <button
          type="submit"
          aria-label="Send message"
          className="shrink-0 px-3 py-1.5 rounded-lg bg-amber-400 text-neutral-950 font-semibold text-xs hover:bg-amber-300 inline-flex items-center gap-1"
        >
          <Send className="w-3.5 h-3.5" aria-hidden="true" />
        </button>
      </form>
    </div>
  );
}
