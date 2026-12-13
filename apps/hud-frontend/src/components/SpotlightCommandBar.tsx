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
    { label: "Deep Sprint", action: () => triggerProtocol("PROTOCOL_02_DEEP_SPRINT") },
    { label: "Morning Briefing", action: () => triggerProtocol("PROTOCOL_01_MORNING_BOOT") },
    { label: "Cinema Lighting", action: () => handleExecute("Set room lights to cinema mode") },
    { label: "Night Sleep Mode", action: () => triggerProtocol("PROTOCOL_08_NIGHT_SHUTDOWN") },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-24 bg-black/60 backdrop-blur-sm animate-in fade-in duration-150">
      <div className="w-full max-w-xl bg-[#0D1117] border border-white/10 rounded-xl shadow-2xl overflow-hidden">
        {/* Input Bar */}
        <div className="flex items-center px-4 py-3 bg-[#0A0D14] border-b border-white/10">
          <Search className="w-4 h-4 text-neutral-400 mr-3" />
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
            placeholder="Ask a question or enter a command..."
            className="w-full bg-transparent text-sm text-neutral-100 placeholder-neutral-500 font-sans focus:outline-none"
          />
          <button
            onClick={() => handleExecute("Report status")}
            className="p-1.5 rounded-lg text-neutral-400 hover:text-white transition-colors"
            title="Voice command"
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
        <div className="p-3">
          <div className="text-[11px] font-medium text-neutral-400 mb-2 px-1">
            Quick Actions
          </div>
          <div className="space-y-1">
            {quickProtocols.map((p, idx) => (
              <button
                key={idx}
                onClick={() => {
                  p.action();
                  setSpotlightOpen(false);
                }}
                className="w-full flex items-center justify-between px-3 py-2 rounded-lg hover:bg-white/5 border border-transparent hover:border-white/10 text-xs font-sans text-neutral-200 transition-colors text-left cursor-pointer"
              >
                <div className="flex items-center gap-2">
                  <Sparkles className="w-3.5 h-3.5 text-neutral-400" />
                  <span>{p.label}</span>
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
