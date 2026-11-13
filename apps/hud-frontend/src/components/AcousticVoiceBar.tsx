"use client";

import React, { useEffect, useState } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { Mic, Activity, Volume2, AlertOctagon } from "lucide-react";

export function AcousticVoiceBar() {
  const { voiceState, setVoiceState } = useJarvisHudStore();
  const [waveHeights, setWaveHeights] = useState<number[]>(Array(36).fill(12));

  useEffect(() => {
    const interval = setInterval(() => {
      setWaveHeights((prev) =>
        prev.map(() => {
          if (voiceState === "idle") return 6 + Math.random() * 8;
          if (voiceState === "listening") return 14 + Math.random() * 26;
          if (voiceState === "thinking") return 10 + Math.random() * 18;
          if (voiceState === "speaking") return 18 + Math.random() * 32;
          if (voiceState === "interrupted") return 4 + Math.random() * 8;
          return 10;
        })
      );
    }, 90);

    return () => clearInterval(interval);
  }, [voiceState]);

  const stateColors = {
    idle: "bg-jarvis-cyan/30 border-jarvis-cyan/40",
    listening: "bg-jarvis-cyan border-jarvis-cyan animate-pulse",
    thinking: "bg-jarvis-gold border-jarvis-gold",
    speaking: "bg-jarvis-gold/80 border-jarvis-gold animate-bounce",
    interrupted: "bg-jarvis-tier3 border-jarvis-tier3",
  };

  const statusLabels = {
    idle: "STANDBY // 'HEY JARVIS' OR ALT+SPACE",
    listening: "LISTENING // BUFFERING WASAPI LOOPBACK...",
    thinking: "HYDROGEN TRIAGE // DECOMPOSING DAG...",
    speaking: "J.A.R.V.I.S. TTS SYNTHESIS ACTIVE",
    interrupted: "VAD BARGE-IN DETECTED // HALTING TTS",
  };

  return (
    <div className="w-full bg-jarvis-surface/90 border border-jarvis-border/70 rounded-xl px-4 py-3 flex items-center justify-between backdrop-blur-md">
      {/* State label & icon */}
      <div className="flex items-center gap-3 w-72">
        <div
          className={`w-7 h-7 rounded-lg flex items-center justify-center border transition-colors ${
            stateColors[voiceState]
          }`}
        >
          {voiceState === "speaking" ? (
            <Volume2 className="w-3.5 h-3.5 text-neutral-900" />
          ) : voiceState === "interrupted" ? (
            <AlertOctagon className="w-3.5 h-3.5 text-white" />
          ) : (
            <Mic className="w-3.5 h-3.5 text-neutral-100" />
          )}
        </div>
        <div className="flex flex-col">
          <span className="font-mono text-[10px] text-neutral-400">ACOUSTIC SPECTROGRAM</span>
          <span className="font-mono text-xs font-semibold tracking-wider text-jarvis-cyan">
            {statusLabels[voiceState]}
          </span>
        </div>
      </div>

      {/* Waveform Bars */}
      <div className="flex-1 flex items-center justify-center gap-1 h-10 px-8">
        {waveHeights.map((h, i) => (
          <div
            key={i}
            style={{ height: `${h}px` }}
            className={`w-1 rounded-full transition-all duration-75 ${
              voiceState === "speaking"
                ? "bg-jarvis-gold/80 shadow-[0_0_8px_rgba(217,119,6,0.5)]"
                : voiceState === "listening"
                ? "bg-jarvis-cyan shadow-[0_0_8px_rgba(56,189,248,0.5)]"
                : voiceState === "interrupted"
                ? "bg-jarvis-tier3"
                : "bg-jarvis-border"
            }`}
          />
        ))}
      </div>

      {/* Manual Barge-In Trigger / Testing Controls */}
      <div className="flex items-center gap-2">
        <button
          onClick={() =>
            setVoiceState(voiceState === "listening" ? "speaking" : "listening")
          }
          className="px-2.5 py-1 rounded bg-jarvis-card hover:bg-jarvis-border text-[11px] font-mono text-neutral-300 border border-jarvis-border transition-colors"
        >
          {voiceState === "listening" ? "Simulate Speak" : "Simulate Mic"}
        </button>
        {voiceState === "speaking" && (
          <button
            onClick={() => setVoiceState("interrupted")}
            className="px-2.5 py-1 rounded bg-jarvis-tier3/20 text-jarvis-tier3 border border-jarvis-tier3/40 text-[11px] font-mono hover:bg-jarvis-tier3/30 transition-colors"
          >
            Barge-In
          </button>
        )}
      </div>
    </div>
  );
}
