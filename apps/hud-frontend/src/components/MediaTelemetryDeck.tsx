"use client";

import React, { useState } from "react";
import { Film, Play, Pause, SkipForward, Headphones, Volume2 } from "lucide-react";

export function MediaTelemetryDeck() {
  const [isPlaying, setIsPlaying] = useState(false);
  const [activeDevice, setActiveDevice] = useState<"AIRPODS" | "SPEAKERS">("SPEAKERS");

  return (
    <div className="bg-jarvis-panel/70 border border-jarvis-border/60 rounded-xl p-4 backdrop-blur-md">
      <div className="flex items-center justify-between pb-3 border-b border-jarvis-border/40 mb-3">
        <div className="flex items-center gap-2">
          <Film className="w-4 h-4 text-jarvis-gold" />
          <span className="font-mono text-xs uppercase tracking-wider text-neutral-300">
            Creative & Media Telemetry
          </span>
        </div>
        <span className="text-[10px] font-mono text-neutral-400">DaVinci 20 Hook</span>
      </div>

      <div className="space-y-3">
        {/* DaVinci Render Status */}
        <div className="p-2.5 rounded-lg bg-jarvis-card/80 border border-jarvis-border">
          <div className="flex items-center justify-between text-xs font-mono text-neutral-300 mb-1">
            <span>DaVinci Render Queue</span>
            <span className="text-emerald-400 font-semibold">Ready (Idle)</span>
          </div>
          <div className="w-full bg-jarvis-surface h-1.5 rounded-full overflow-hidden">
            <div className="bg-jarvis-gold h-full w-full opacity-30" />
          </div>
        </div>

        {/* Music Playback & Audio Switcher */}
        <div className="p-2.5 rounded-lg bg-jarvis-card/80 border border-jarvis-border flex items-center justify-between">
          <div className="flex items-center gap-2">
            <button
              onClick={() => setIsPlaying(!isPlaying)}
              className="p-2 rounded-lg bg-jarvis-surface hover:bg-jarvis-border text-neutral-200 border border-jarvis-border transition-colors"
            >
              {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            </button>
            <div className="flex flex-col">
              <span className="text-xs font-medium text-neutral-200">Syntinuum Focus Lo-Fi</span>
              <span className="text-[10px] font-mono text-neutral-400">Spotify Auto-Ducking Active</span>
            </div>
          </div>

          {/* Audio Endpoint Switcher */}
          <div className="flex items-center gap-1 bg-jarvis-surface p-1 rounded-lg border border-jarvis-border">
            <button
              onClick={() => setActiveDevice("AIRPODS")}
              className={`p-1.5 rounded text-[10px] font-mono transition-colors ${
                activeDevice === "AIRPODS"
                  ? "bg-jarvis-cyan/20 text-jarvis-cyan font-semibold"
                  : "text-neutral-400 hover:text-neutral-200"
              }`}
              title="Route audio to AirPods Pro"
            >
              <Headphones className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setActiveDevice("SPEAKERS")}
              className={`p-1.5 rounded text-[10px] font-mono transition-colors ${
                activeDevice === "SPEAKERS"
                  ? "bg-jarvis-cyan/20 text-jarvis-cyan font-semibold"
                  : "text-neutral-400 hover:text-neutral-200"
              }`}
              title="Route audio to Studio Speakers"
            >
              <Volume2 className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
