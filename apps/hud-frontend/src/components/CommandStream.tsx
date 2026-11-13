"use client";

import React, { useState, useRef, useEffect } from "react";
import { useJarvisHudStore, ChatMessage } from "@/store/hudStore";
import { Terminal, Send, Sparkles, Cpu, Mic, ShieldAlert, CheckCircle2 } from "lucide-react";

export function CommandStream() {
  const { messages, sendCommand, currentDag, voiceState } = useJarvisHudStore();
  const [input, setInput] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    sendCommand(input.trim());
    setInput("");
  };

  return (
    <div className="flex flex-col h-full bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl overflow-hidden backdrop-blur-md">
      {/* Header bar */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-jarvis-border/40 bg-jarvis-surface/40">
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-jarvis-cyan" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            J.A.R.V.I.S. Command & Neural Stream
          </span>
        </div>
        <div className="flex items-center gap-2">
          {currentDag && (
            <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-jarvis-cyan/10 text-jarvis-cyan border border-jarvis-cyan/30">
              DAG Active: {currentDag.nodes.filter((n) => n.status === "COMPLETED").length}/{currentDag.nodes.length}
            </span>
          )}
          <span className="inline-block w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
        </div>
      </div>

      {/* Message Timeline */}
      <div ref={scrollRef} className="flex-1 p-4 overflow-y-auto space-y-4">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex flex-col ${
              msg.sender === "USER"
                ? "items-end"
                : "items-start"
            }`}
          >
            <div className="flex items-center gap-2 mb-1">
              {msg.sender === "USER" ? (
                <span className="text-[11px] font-mono text-neutral-400">User Prompt</span>
              ) : msg.sender === "JARVIS" ? (
                <div className="flex items-center gap-1 text-[11px] font-mono text-jarvis-gold">
                  <Sparkles className="w-3 h-3" />
                  <span>J.A.R.V.I.S.</span>
                </div>
              ) : (
                <div className="flex items-center gap-1 text-[11px] font-mono text-jarvis-cyan">
                  <Cpu className="w-3 h-3" />
                  <span>Subagent [{msg.modelBadge || "AGENT"}]</span>
                </div>
              )}
              <span className="text-[10px] font-mono text-neutral-500">{msg.timestamp}</span>
            </div>

            <div
              className={`max-w-[85%] rounded-lg px-4 py-3 text-sm leading-relaxed ${
                msg.sender === "USER"
                  ? "bg-jarvis-cyan/15 text-neutral-100 border border-jarvis-cyan/40"
                  : msg.sender === "JARVIS"
                  ? "bg-jarvis-surface/90 text-neutral-200 border border-jarvis-gold/30 shadow-sm"
                  : "bg-jarvis-card/80 text-neutral-300 font-mono text-xs border border-jarvis-border whitespace-pre-wrap"
              }`}
            >
              {msg.text}
            </div>
          </div>
        ))}
      </div>

      {/* Command Input Bar */}
      <form
        onSubmit={handleSubmit}
        className="p-3 bg-jarvis-surface/80 border-t border-jarvis-border/50 flex items-center gap-2"
      >
        <div className="relative flex-1">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Instruct J.A.R.V.I.S. (e.g. 'Set desk lights to coding mode', 'Refactor telemetry component')..."
            className="w-full bg-jarvis-canvas/90 border border-jarvis-border rounded-lg px-4 py-2 text-sm text-neutral-100 placeholder-neutral-500 focus:outline-none focus:border-jarvis-cyan font-mono"
          />
        </div>

        <button
          type="button"
          onClick={() => sendCommand("Jarvis, report system readiness", "VOICE")}
          className="p-2 rounded-lg bg-jarvis-card hover:bg-jarvis-border text-neutral-300 hover:text-jarvis-cyan border border-jarvis-border transition-colors"
          title="Push to talk (Alt + Space)"
        >
          <Mic className="w-4 h-4" />
        </button>

        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-jarvis-cyan/20 hover:bg-jarvis-cyan/30 text-jarvis-cyan font-mono text-xs border border-jarvis-cyan/50 flex items-center gap-1.5 transition-colors"
        >
          <Send className="w-3.5 h-3.5" />
          <span>Execute</span>
        </button>
      </form>
    </div>
  );
}
