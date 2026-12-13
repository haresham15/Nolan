"use client";

import React from "react";
import { useJarvisHudStore } from "@/store/hudStore";

export function NolanMiniOrb({ className = "" }: { className?: string }) {
  const { orbMood, commandState, pendingGates, setActiveRoute } = useJarvisHudStore();

  const isGated = pendingGates.length > 0 || orbMood === "APPROVAL_REQUIRED";
  const isExecuting = commandState === "executing" || commandState === "planning" || commandState === "classifying";

  // Determine current orbital theme
  const getOrbColorTheme = () => {
    if (isGated) {
      return {
        core: "#FF4D1C", // Ember
        ring1: "rgba(255, 77, 28, 0.7)",
        ring2: "rgba(217, 255, 0, 0.4)", // Volt
        glow: "rgba(255, 77, 28, 0.5)",
        pulse: "animate-pulse",
      };
    }
    if (isExecuting) {
      return {
        core: "#00E5FF", // Arc Cyan
        ring1: "rgba(0, 229, 255, 0.8)",
        ring2: "rgba(37, 99, 235, 0.5)", // Cobalt
        glow: "rgba(0, 229, 255, 0.6)",
        pulse: "animate-spin",
      };
    }
    // Idle / Standby
    return {
      core: "#00E5FF",
      ring1: "rgba(0, 229, 255, 0.4)",
      ring2: "rgba(37, 99, 235, 0.3)",
      glow: "rgba(0, 229, 255, 0.25)",
      pulse: "",
    };
  };

  const theme = getOrbColorTheme();

  return (
    <button
      type="button"
      onClick={() => setActiveRoute("orb")}
      className={`relative w-12 h-12 flex items-center justify-center rounded-full cursor-pointer group focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 ${className}`}
      title="Open Nolan Orb"
    >
      {/* Outer ambient aura glow */}
      <div
        className="absolute inset-0 rounded-full blur-md transition-all duration-500"
        style={{
          background: `radial-gradient(circle, ${theme.glow} 0%, transparent 70%)`,
        }}
      />

      {/* Outer rotating ring */}
      <div
        className="absolute inset-0.5 rounded-full border border-dashed transition-all"
        style={{
          borderColor: theme.ring2,
          animation: isExecuting
            ? "spin 3s linear infinite"
            : "spin 12s linear infinite",
        }}
      />

      {/* Middle concentric gimbal ring */}
      <div
        className="absolute inset-2 rounded-full border border-dotted transition-all"
        style={{
          borderColor: theme.ring1,
          animation: isExecuting
            ? "spin 1.8s linear infinite reverse"
            : "spin 8s linear infinite reverse",
        }}
      />

      {/* Inner pulsating core nucleus */}
      <div
        className={`w-4 h-4 rounded-full transition-all duration-300 shadow-lg ${
          isGated ? "animate-ping" : ""
        }`}
        style={{
          backgroundColor: theme.core,
          boxShadow: `0 0 14px ${theme.core}, 0 0 4px #FFFFFF`,
        }}
      />

      {/* Precision crosshair overlay */}
      <div className="absolute inset-0 flex items-center justify-center opacity-40 group-hover:opacity-90 transition-opacity pointer-events-none">
        <div className="w-full h-[1px] bg-white/20" />
        <div className="h-full w-[1px] bg-white/20 absolute" />
      </div>
    </button>
  );
}
