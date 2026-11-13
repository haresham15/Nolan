"use client";

import React, { useState, useEffect } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { Search, Mic, Sparkles, X } from "lucide-react";

export function SpotlightCommandBar() {
  const { spotlightOpen, setSpotlightOpen, sendCommand, triggerProtocol } = useJarvisHudStore();
  const [query, setQuery] = useState("");

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Toggle on Win + J or Alt + Space
      if ((e.altKey && e.code === "Space") || (e.key === "j" && (e.metaKey || e.ctrlKey))) {
        e.preventDefault();
        setSpotlightOpen(!spotlightOpen);
      }
      if (e.key === "Escape" && spotlightOpen) {
        setSpotlightOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [spotlightOpen, setSpotlightOpen]);

  if (!spotlightOpen) return null;

  const handleExecute = (cmdText: string) => {
    sendCommand(cmdText);
    setQuery("");
    setSpotlightOpen(false);
  };

  const quickProtocols = [
    { label: "Deep Engineering Sprint", action: () => triggerProtocol("PROTOCOL_02_DEEP_SPRINT") },
    { label: "Morning Boot Briefing", action: () => triggerProtocol("PROTOCOL_01_MORNING_BOOT") },
    { label: "Cinema / Grading Bias Mode", action: () => handleExecute("Set room lights to cinema mode") },
    { label: "Night Sleep Protocol", action: () => triggerProtocol("PROTOCOL_08_NIGHT_SHUTDOWN") },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-24 bg-black/60 backdrop-blur-sm animate-in fade-in duration-150">
      <div className="w-full max-w-xl bg-jarvis-panel border border-jarvis-cyan/60 rounded-xl shadow-2xl overflow-hidden shadow-[0_0_30px_rgba(56,189,248,0.2)]">
        {/* Input Bar */}
        <div className="flex items-center px-4 py-3 bg-jarvis-surface/90 border-b border-jarvis-border/60">
          <Search className="w-5 h-5 text-jarvis-cyan mr-3" />
          <input
            type="text"
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && query.trim()) {
                handleExecute(query.trim());
              }
            }}
            placeholder="Ask J.A.R.V.I.S. anything or trigger macro protocol..."
            className="w-full bg-transparent text-sm text-neutral-100 placeholder-neutral-500 font-mono focus:outline-none"
          />
          <button
            onClick={() => handleExecute("Jarvis, report status")}
            className="p-1.5 rounded-lg text-neutral-400 hover:text-jarvis-cyan transition-colors"
            title="Push to talk"
          >
            <Mic className="w-4 h-4" />
          </button>
          <button
            onClick={() => setSpotlightOpen(false)}
            className="p-1.5 rounded-lg text-neutral-400 hover:text-neutral-200 ml-1 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Quick Protocol Suggestions */}
        <div className="p-3 bg-jarvis-card/40">
          <div className="text-[10px] font-mono text-neutral-400 uppercase tracking-wider mb-2 px-1">
            Proactive Macro Protocols
          </div>
          <div className="space-y-1">
            {quickProtocols.map((p, idx) => (
              <button
                key={idx}
                onClick={() => {
                  p.action();
                  setSpotlightOpen(false);
                }}
                className="w-full flex items-center justify-between px-3 py-2 rounded-lg bg-jarvis-surface/60 hover:bg-jarvis-surface border border-transparent hover:border-jarvis-cyan/30 text-xs font-mono text-neutral-200 transition-colors text-left"
              >
                <div className="flex items-center gap-2">
                  <Sparkles className="w-3.5 h-3.5 text-jarvis-gold" />
                  <span>{p.label}</span>
                </div>
                <span className="text-[10px] text-neutral-500 font-mono">Execute</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
