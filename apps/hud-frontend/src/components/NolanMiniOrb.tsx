"use client";

import React from "react";
import { useNolanHudStore } from "@/store/hudStore";

export interface MiniOrbThemeInput {
  isGated?: boolean;
  isComputerUseActive?: boolean;
  isHomelabWorking?: boolean;
  isListening?: boolean;
}

export interface MiniOrbTheme {
  core: string;
  ring1: string;
  ring2: string;
  glow: string;
  tone: "ember" | "silver" | "cobalt" | "standby";
  statusLabel: string;
}

/**
 * Computes the Mini-Orb telemetry color palette from current runtime state.
 * Priority: Gate/Computer-Use (#FF4D1C) > HomeLab working (#E2E8F0) > Active/Listening (#2563EB) > Standby (#00E5FF).
 */
export function getMiniOrbTheme({
  isGated = false,
  isComputerUseActive = false,
  isHomelabWorking = false,
  isListening = false,
}: MiniOrbThemeInput): MiniOrbTheme {
  if (isGated || isComputerUseActive) {
    return {
      core: "#FF4D1C",
      ring1: "rgba(255, 77, 28, 0.72)",
      ring2: "rgba(255, 77, 28, 0.36)",
      glow: "rgba(255, 77, 28, 0.48)",
      tone: "ember",
      statusLabel: isComputerUseActive ? "OS Control Active" : "Approval Required",
    };
  }

  if (isHomelabWorking) {
    return {
      core: "#E2E8F0",
      ring1: "rgba(226, 232, 240, 0.75)",
      ring2: "rgba(0, 229, 255, 0.32)",
      glow: "rgba(226, 232, 240, 0.45)",
      tone: "silver",
      statusLabel: "HomeLab Working",
    };
  }

  if (isListening) {
    return {
      core: "#2563EB",
      ring1: "rgba(37, 99, 235, 0.8)",
      ring2: "rgba(0, 229, 255, 0.55)",
      glow: "rgba(37, 99, 235, 0.55)",
      tone: "cobalt",
      statusLabel: "Listening / Active",
    };
  }

  return {
    core: "#00E5FF",
    ring1: "rgba(0, 229, 255, 0.48)",
    ring2: "rgba(37, 99, 235, 0.35)",
    glow: "rgba(0, 229, 255, 0.28)",
    tone: "standby",
    statusLabel: "Standby",
  };
}

export function NolanMiniOrb({ className = "" }: { className?: string }) {
  const orbMood = useNolanHudStore((s) => s.orbMood);
  const commandState = useNolanHudStore((s) => s.commandState);
  const pendingGates = useNolanHudStore((s) => s.pendingGates);
  const computerUseActive = useNolanHudStore((s) => s.computerUseState.active);
  const voiceCaptureActive = useNolanHudStore((s) => s.voiceCaptureActive);
  const voiceState = useNolanHudStore((s) => s.voiceState);
  const homelabStatus = useNolanHudStore((s) => s.homelabStatus);
  const homelabTokensPerSec = useNolanHudStore((s) => s.homelabTokensPerSec);
  const requestVoiceToggle = useNolanHudStore((s) => s.requestVoiceToggle);

  const isGated = pendingGates.length > 0 || orbMood === "APPROVAL_REQUIRED";
  const isHomelabWorking =
    orbMood === "DISPATCHED_LOCAL" ||
    Boolean(homelabStatus?.online && homelabStatus.queue_depth > 0) ||
    homelabTokensPerSec > 0;
  const isListening =
    voiceCaptureActive ||
    voiceState === "listening" ||
    voiceState === "speaking" ||
    orbMood === "LISTENING" ||
    orbMood === "SPEAKING" ||
    orbMood === "THINKING" ||
    commandState === "executing" ||
    commandState === "planning" ||
    commandState === "classifying";

  const theme = getMiniOrbTheme({
    isGated,
    isComputerUseActive: computerUseActive,
    isHomelabWorking,
    isListening,
  });

  const isAnimated = theme.tone !== "standby";

  return (
    <button
      type="button"
      onClick={() => requestVoiceToggle()}
      aria-pressed={voiceCaptureActive}
      aria-label={`Toggle N.O.L.A.N. voice listening (${theme.statusLabel})`}
      title={`N.O.L.A.N. Mini-Orb · ${theme.statusLabel} (Click to toggle voice)`}
      className={`relative w-12 h-12 flex items-center justify-center rounded-full nolan-glass-panel cursor-pointer group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${className}`}
    >
      {/* Ambient radial glow */}
      <span
        aria-hidden="true"
        className="absolute inset-0 rounded-full blur-md transition-opacity duration-300 motion-reduce:transition-none"
        style={{
          background: `radial-gradient(circle, ${theme.glow} 0%, transparent 72%)`,
        }}
      />

      {/* Outer gimbal ring */}
      <span
        aria-hidden="true"
        className={`absolute inset-1 rounded-full border border-dashed motion-reduce:animate-none ${
          isAnimated ? "animate-[spin_4s_linear_infinite]" : "animate-[spin_14s_linear_infinite]"
        }`}
        style={{ borderColor: theme.ring2 }}
      />

      {/* Inner telemetry ring */}
      <span
        aria-hidden="true"
        className={`absolute inset-2 rounded-full border border-dotted motion-reduce:animate-none ${
          isAnimated
            ? "animate-[spin_2.4s_linear_infinite_reverse]"
            : "animate-[spin_9s_linear_infinite_reverse]"
        }`}
        style={{ borderColor: theme.ring1 }}
      />

      {/* Core nucleus */}
      <span
        aria-hidden="true"
        className={`relative w-3.5 h-3.5 rounded-full transition-colors duration-200 motion-reduce:transition-none motion-reduce:animate-none ${
          theme.tone === "ember" || theme.tone === "silver" ? "animate-pulse" : ""
        }`}
        style={{
          backgroundColor: theme.core,
          boxShadow: `0 0 12px ${theme.core}`,
        }}
      />

      {/* Precision crosshair overlay */}
      <span
        aria-hidden="true"
        className="absolute inset-0 flex items-center justify-center opacity-35 group-hover:opacity-80 transition-opacity duration-150 motion-reduce:transition-none pointer-events-none"
      >
        <span className="w-full h-[1px] bg-white/20" />
        <span className="h-full w-[1px] bg-white/20 absolute" />
      </span>
    </button>
  );
}
