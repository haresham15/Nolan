"use client";

import React, { useEffect, useRef, useState } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { Mic, MicOff, Volume2, Sparkles, X, ChevronUp, ChevronDown } from "lucide-react";

export function ContextualVoiceDock() {
  const { voiceState, setVoiceState, sttEngine, switchSttEngine, sendCommand } = useJarvisHudStore();
  const [expanded, setExpanded] = useState(false);
  const [transcriptPreview, setTranscriptPreview] = useState("");
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  // Auto-expand dock when voice is active (listening/speaking/thinking)
  useEffect(() => {
    if (voiceState !== "idle") {
      setExpanded(true);
    }
  }, [voiceState]);

  // Audio Spectrogram Canvas rendering
  useEffect(() => {
    if (!expanded) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let animId: number;
    let phase = 0;

    const render = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const isVoiceActive = voiceState === "listening" || voiceState === "speaking";
      const bars = 24;
      const barWidth = 3;
      const gap = 3;
      const totalWidth = bars * (barWidth + gap);
      const startX = (canvas.width - totalWidth) / 2;

      for (let i = 0; i < bars; i++) {
        let height = 4;
        if (isVoiceActive) {
          height = Math.sin(phase + i * 0.4) * 12 + 14;
        } else if (voiceState === "thinking") {
          height = Math.sin(phase * 1.5 + i * 0.2) * 6 + 8;
        }

        ctx.fillStyle = isVoiceActive
          ? "rgba(56, 189, 248, 0.85)"
          : voiceState === "thinking"
          ? "rgba(251, 191, 36, 0.85)"
          : "rgba(148, 163, 184, 0.3)";

        const x = startX + i * (barWidth + gap);
        const y = (canvas.height - height) / 2;
        ctx.fillRect(x, y, barWidth, height);
      }

      phase += 0.12;
      animId = requestAnimationFrame(render);
    };

    render();
    return () => cancelAnimationFrame(animId);
  }, [expanded, voiceState]);

  const toggleMic = () => {
    if (voiceState === "idle") {
      setVoiceState("listening");
      setTranscriptPreview("Listening with Wispr Flow auto-editing...");
      setTimeout(() => {
        setVoiceState("thinking");
        setTranscriptPreview("Processing acoustic intent...");
        setTimeout(() => {
          setVoiceState("idle");
          setTranscriptPreview("");
        }, 2000);
      }, 3500);
    } else {
      setVoiceState("idle");
      setTranscriptPreview("");
    }
  };

  return (
    <div className="fixed bottom-4 right-4 z-40 select-none">
      {/* Expanded Voice Capsule */}
      {expanded ? (
        <div className="bg-jarvis-panel/95 border border-jarvis-border/90 rounded-2xl p-3.5 shadow-2xl backdrop-blur-xl w-80 space-y-2.5 animate-in fade-in slide-in-from-bottom-2 duration-200">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  voiceState === "listening"
                    ? "bg-jarvis-cyan shadow-[0_0_8px_rgba(56,189,248,0.9)] animate-ping"
                    : voiceState === "thinking"
                    ? "bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.9)] animate-pulse"
                    : voiceState === "speaking"
                    ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.9)]"
                    : "bg-neutral-500"
                }`}
              />
              <span className="font-mono text-xs font-semibold text-neutral-200 capitalize">
                Voice ({voiceState})
              </span>
            </div>

            <div className="flex items-center gap-1.5">
              {/* Engine Switcher */}
              <button
                onClick={() =>
                  switchSttEngine(sttEngine === "WISPR_FLOW" ? "FASTER_WHISPER" : "WISPR_FLOW")
                }
                className="text-[10px] font-mono px-2 py-0.5 rounded bg-jarvis-surface hover:bg-jarvis-card border border-jarvis-border/60 text-jarvis-cyan transition-colors"
                title="Toggle Speech-to-Text Engine"
              >
                {sttEngine === "WISPR_FLOW" ? "✨ Wispr Flow" : "Whisper"}
              </button>

              <button
                onClick={() => setExpanded(false)}
                className="p-1 rounded hover:bg-jarvis-card text-neutral-400 hover:text-neutral-200"
                title="Minimize Voice Dock"
              >
                <ChevronDown className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {/* Real-time Spectrogram Canvas */}
          <div className="flex items-center justify-center bg-jarvis-surface/60 rounded-lg p-1.5 border border-jarvis-border/40">
            <canvas ref={canvasRef} width={240} height={32} className="w-full h-8" />
          </div>

          {transcriptPreview && (
            <div className="p-2 rounded bg-jarvis-surface/80 border border-jarvis-border/50 font-mono text-[11px] text-neutral-300">
              {transcriptPreview}
            </div>
          )}

          {/* Action Row */}
          <div className="flex items-center justify-between pt-1">
            <span className="text-[10px] font-mono text-neutral-400">Context: Active Window biased</span>
            <button
              onClick={toggleMic}
              className={`px-3 py-1 rounded-md text-xs font-mono font-medium flex items-center gap-1.5 transition-colors ${
                voiceState === "listening"
                  ? "bg-red-500/20 text-red-400 border border-red-500/40"
                  : "bg-jarvis-cyan/15 hover:bg-jarvis-cyan/25 text-jarvis-cyan border border-jarvis-cyan/30"
              }`}
            >
              {voiceState === "listening" ? (
                <>
                  <MicOff className="w-3 h-3" /> Stop
                </>
              ) : (
                <>
                  <Mic className="w-3 h-3" /> Speak
                </>
              )}
            </button>
          </div>
        </div>
      ) : (
        /* Collapsed Minimal Capsule (Never blocks composer!) */
        <button
          onClick={() => setExpanded(true)}
          className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-jarvis-panel/90 hover:bg-jarvis-surface border border-jarvis-border/80 text-xs font-mono text-neutral-300 shadow-lg backdrop-blur-md transition-all hover:scale-105 group"
          title="Open Voice Dock"
        >
          <span
            className={`w-2 h-2 rounded-full ${
              voiceState === "listening"
                ? "bg-jarvis-cyan animate-ping"
                : voiceState === "thinking"
                ? "bg-amber-400 animate-pulse"
                : "bg-emerald-400"
            }`}
          />
          <Mic className="w-3.5 h-3.5 text-jarvis-cyan group-hover:text-neutral-100 transition-colors" />
          <span className="text-[11px] text-neutral-400 font-sans">Voice dock</span>
          <ChevronUp className="w-3 h-3 text-neutral-500 ml-1" />
        </button>
      )}
    </div>
  );
}
