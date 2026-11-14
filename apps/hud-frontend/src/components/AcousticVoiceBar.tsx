"use client";

import React, { useEffect, useState, useRef } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { Mic, Activity, Volume2, AlertOctagon, Radio, Sparkles } from "lucide-react";

export function AcousticVoiceBar() {
  const { voiceState, setVoiceState, sttEngine, switchSttEngine } = useJarvisHudStore();
  const [waveHeights, setWaveHeights] = useState<number[]>(Array(36).fill(12));
  const [isLiveMicActive, setIsLiveMicActive] = useState(false);

  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const animFrameRef = useRef<number | null>(null);

  // Fallback synthetic animation when live mic is off
  useEffect(() => {
    if (isLiveMicActive) return;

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
  }, [voiceState, isLiveMicActive]);

  // Real Web Audio API Microphone Stream
  const toggleLiveMic = async () => {
    if (isLiveMicActive) {
      // Stop live mic
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
      if (micStreamRef.current) {
        micStreamRef.current.getTracks().forEach((t) => t.stop());
      }
      if (audioContextRef.current) {
        audioContextRef.current.close();
      }
      setIsLiveMicActive(false);
      setVoiceState("idle");
    } else {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        micStreamRef.current = stream;
        const audioCtx = new (window.AudioContext || (window as any).webkitAudioContext)();
        audioContextRef.current = audioCtx;
        const analyser = audioCtx.createAnalyser();
        analyser.fftSize = 128;
        analyserRef.current = analyser;

        const source = audioCtx.createMediaStreamSource(stream);
        source.connect(analyser);

        setIsLiveMicActive(true);
        setVoiceState("listening");

        const bufferLength = analyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);

        const updateBars = () => {
          analyser.getByteFrequencyData(dataArray);
          // Sample 36 frequency points
          const step = Math.floor(bufferLength / 36) || 1;
          const newHeights = [];
          for (let i = 0; i < 36; i++) {
            const val = dataArray[i * step] || 0;
            // Map 0-255 to 4-38px
            const height = Math.max(4, Math.min(38, (val / 255) * 38));
            newHeights.push(height);
          }
          setWaveHeights(newHeights);
          animFrameRef.current = requestAnimationFrame(updateBars);
        };
        updateBars();
      } catch (err) {
        console.error("Live mic capture denied or unavailable:", err);
      }
    }
  };

  const stateColors = {
    idle: "bg-jarvis-cyan/30 border-jarvis-cyan/40",
    listening: "bg-jarvis-cyan border-jarvis-cyan animate-pulse",
    thinking: "bg-jarvis-gold border-jarvis-gold",
    speaking: "bg-jarvis-gold/80 border-jarvis-gold animate-bounce",
    interrupted: "bg-jarvis-tier3 border-jarvis-tier3",
  };

  const statusLabels = {
    idle: isLiveMicActive ? "LIVE MIC ACTIVE // LISTENING..." : "STANDBY // 'HEY JARVIS' OR ALT+SPACE",
    listening: isLiveMicActive ? "REAL-TIME WASAPI AUDIO STREAM ACTIVE" : "BUFFERING WASAPI LOOPBACK...",
    thinking: "HYDROGEN TRIAGE // DECOMPOSING DAG...",
    speaking: "J.A.R.V.I.S. TTS SYNTHESIS ACTIVE",
    interrupted: "VAD BARGE-IN DETECTED // HALTING TTS",
  };

  return (
    <div className="w-full bg-jarvis-surface/90 border border-jarvis-border/70 rounded-xl px-4 py-3 flex items-center justify-between backdrop-blur-md">
      {/* State label & icon */}
      <div className="flex items-center gap-3 w-80">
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
          <span className="font-mono text-xs font-semibold tracking-wider text-jarvis-cyan truncate max-w-[220px]">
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

      {/* Live Mic Toggle & Testing Controls */}
      <div className="flex items-center gap-2">
        <button
          onClick={() =>
            switchSttEngine(sttEngine === "WISPR_FLOW" ? "FASTER_WHISPER" : "WISPR_FLOW")
          }
          className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-mono border transition-all ${
            sttEngine === "WISPR_FLOW"
              ? "bg-jarvis-cyan/15 text-jarvis-cyan border-jarvis-cyan/50 shadow-[0_0_10px_rgba(56,189,248,0.2)]"
              : "bg-jarvis-card text-neutral-300 border-jarvis-border hover:border-neutral-600"
          }`}
          title="Toggle Speech-to-Text Engine (Wispr Flow Auto-Edit vs Faster-Whisper Turbo)"
        >
          <Sparkles className="w-3 h-3 text-jarvis-cyan" />
          <span>{sttEngine === "WISPR_FLOW" ? "Wispr Flow (Auto-Edit)" : "Whisper Turbo"}</span>
        </button>

        <button
          onClick={toggleLiveMic}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[11px] font-mono border transition-colors ${
            isLiveMicActive
              ? "bg-red-500/20 text-red-300 border-red-500/40 animate-pulse"
              : "bg-jarvis-card hover:bg-jarvis-border text-neutral-200 border-jarvis-border"
          }`}
        >
          <Radio className="w-3.5 h-3.5" />
          <span>{isLiveMicActive ? "Stop Mic" : "Enable Live Mic"}</span>
        </button>

        <button
          onClick={() =>
            setVoiceState(voiceState === "listening" ? "speaking" : "listening")
          }
          className="px-2.5 py-1.5 rounded bg-jarvis-card hover:bg-jarvis-border text-[11px] font-mono text-neutral-300 border border-jarvis-border transition-colors"
        >
          {voiceState === "listening" ? "Speak" : "Simulate"}
        </button>
      </div>
    </div>
  );
}
