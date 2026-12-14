"use client";

import React, { useEffect, useRef } from "react";
import { useNolanHudStore } from "@/store/hudStore";
import { Mic, MicOff, AlertOctagon, Radio } from "lucide-react";

/**
 * Returns true when two Escape presses occur within the rapid double-Esc window (< 350ms).
 */
export function isDoubleEscapeTrigger(
  previousEscMs: number | null,
  currentEscMs: number,
  windowMs = 350
): boolean {
  if (previousEscMs === null) return false;
  return currentEscMs - previousEscMs >= 0 && currentEscMs - previousEscMs < windowMs;
}

export function BottomTelemetryBar() {
  const voiceState = useNolanHudStore((s) => s.voiceState);
  const voiceCaptureActive = useNolanHudStore((s) => s.voiceCaptureActive);
  const requestVoiceToggle = useNolanHudStore((s) => s.requestVoiceToggle);
  const emergencyAbort = useNolanHudStore((s) => s.emergencyAbort);
  const commandState = useNolanHudStore((s) => s.commandState);
  const currentDag = useNolanHudStore((s) => s.currentDag);
  const liveJobs = useNolanHudStore((s) => s.liveJobs);
  const messages = useNolanHudStore((s) => s.messages);
  const pendingGates = useNolanHudStore((s) => s.pendingGates);
  const computerUseState = useNolanHudStore((s) => s.computerUseState);

  const lastEscTsRef = useRef<number | null>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.defaultPrevented) return;
      if (e.key === "F12") {
        e.preventDefault();
        void emergencyAbort();
        return;
      }

      if (e.key === "Escape" && !e.repeat) {
        const now = Date.now();
        if (isDoubleEscapeTrigger(lastEscTsRef.current, now, 350)) {
          e.preventDefault();
          lastEscTsRef.current = null;
          void emergencyAbort();
        } else {
          lastEscTsRef.current = now;
        }
      }
    };

    window.addEventListener("keydown", handleKeyDown);

    const tauri = (window as any).__TAURI__;
    let cancelled = false;
    let unlistenKillSwitch: (() => void) | undefined;

    if (tauri?.event?.listen) {
      tauri.event
        .listen("shortcut:kill_switch", () => {
          void useNolanHudStore.getState().emergencyAbort();
        })
        .then((fn: () => void) => {
          if (cancelled) {
            fn();
          } else {
            unlistenKillSwitch = fn;
          }
        })
        .catch(() => {});
    }

    return () => {
      cancelled = true;
      unlistenKillSwitch?.();
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [emergencyAbort]);

  useEffect(() => {
    const tauri = (window as any).__TAURI__;
    if (!tauri?.event?.listen) return;

    let cancelled = false;
    let unlistenVoice: (() => void) | undefined;

    tauri.event
      .listen("shortcut:voice:listen", () => {
        useNolanHudStore.getState().requestVoiceToggle({ emitTauri: false });
      })
      .then((fn: () => void) => {
        if (cancelled) {
          fn();
        } else {
          unlistenVoice = fn;
        }
      })
      .catch(() => {});

    return () => {
      cancelled = true;
      unlistenVoice?.();
    };
  }, []);

  const isMicActive =
    voiceCaptureActive || voiceState === "listening" || voiceState === "speaking";

  const micLabel =
    voiceState === "interrupted"
      ? "[Mic: Halted]"
      : voiceState === "speaking"
      ? "[Mic: Speaking]"
      : voiceState === "thinking"
      ? "[Mic: Thinking]"
      : isMicActive
      ? "[Mic: Live]"
      : "[Mic: Standby]";

  const toggleMicState = () => {
    requestVoiceToggle();
  };

  const activeJob = liveJobs.find(
    (job) => job.status === "RUNNING" || job.status === "WAITING_APPROVAL"
  );
  const latestMessage = messages.length > 0 ? messages[messages.length - 1] : null;
  const isExecuting =
    commandState === "executing" ||
    commandState === "planning" ||
    commandState === "classifying" ||
    Boolean(activeJob);

  const isDangerAlert = computerUseState.active || pendingGates.length > 0;

  let dispatchSnippet = "Telemetry nominal • Ready for voice or command dispatch";
  if (computerUseState.active) {
    dispatchSnippet = `OS Control Active • Virtual Desktop #${computerUseState.targetDesktop} (${computerUseState.mode})`;
  } else if (pendingGates.length > 0) {
    dispatchSnippet = `Tier-${pendingGates[0].tier} Gate Pending • ${pendingGates[0].tool_name}`;
  } else if (activeJob) {
    dispatchSnippet = `Dispatch: ${activeJob.goal}`;
  } else if (
    currentDag &&
    (commandState === "executing" || commandState === "planning" || commandState === "classifying")
  ) {
    dispatchSnippet = `Active DAG: ${currentDag.prompt}`;
  } else if (latestMessage) {
    dispatchSnippet = `${latestMessage.sender}: ${latestMessage.text}`;
  }

  return (
    <footer
      aria-label="Live voice and kill switch telemetry bar"
      className="h-10 px-4 nolan-glass-panel border-t border-white/10 flex items-center justify-between gap-4 select-none shrink-0 z-30"
    >
      {/* Left: Live Mic Status */}
      <button
        type="button"
        onClick={toggleMicState}
        className={`flex items-center gap-2 px-2.5 py-1 rounded border text-xs font-mono transition-colors duration-150 motion-reduce:transition-none cursor-pointer shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#00E5FF] ${
          isMicActive
            ? "bg-[#2563EB]/20 border-[#00E5FF]/50 text-[#00E5FF]"
            : voiceState === "interrupted"
            ? "bg-[#FF4D1C]/15 border-[#FF4D1C]/50 text-[#FF4D1C]"
            : "bg-[#121721] border-white/10 text-[#F4F7FB] hover:border-white/20"
        }`}
        aria-pressed={isMicActive}
        title="Toggle live microphone state"
      >
        {voiceState === "interrupted" ? (
          <MicOff className="w-3.5 h-3.5 text-[#FF4D1C]" aria-hidden="true" />
        ) : (
          <Mic
            className={`w-3.5 h-3.5 ${isMicActive ? "text-[#00E5FF]" : "text-[#8492A6]"}`}
            aria-hidden="true"
          />
        )}
        <span>{micLabel}</span>
      </button>

      {/* Center: Spoken / Active Dispatch Snippet */}
      <div className="flex items-center gap-2 min-w-0 flex-1">
        <Radio
          aria-hidden="true"
          className={`w-3.5 h-3.5 shrink-0 ${
            isDangerAlert
              ? "text-[#FF4D1C]"
              : isExecuting
              ? "text-[#00E5FF]"
              : "text-[#2563EB]"
          }`}
        />
        <p
          className={`text-xs font-mono truncate ${
            isDangerAlert ? "text-[#FF4D1C]" : "text-[#F4F7FB]"
          }`}
          title={dispatchSnippet}
        >
          {dispatchSnippet}
        </p>
      </div>

      {/* Right: Reddish-Orange F12 / Double-Esc Kill Switch */}
      <button
        type="button"
        onClick={() => void emergencyAbort()}
        className={`flex items-center gap-1.5 px-3 py-1 rounded border text-xs font-mono font-semibold transition-colors duration-150 motion-reduce:transition-none cursor-pointer shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#FF4D1C] ${
          isExecuting || computerUseState.active
            ? "bg-[#FF4D1C]/25 border-[#FF4D1C] text-[#F4F7FB] hover:bg-[#FF4D1C]/35"
            : "bg-[#FF4D1C]/15 border-[#FF4D1C]/60 text-[#FF4D1C] hover:bg-[#FF4D1C]/25"
        }`}
        title="Emergency Abort all active agents & computer use (F12 or rapid double-Esc)"
      >
        <AlertOctagon className="w-3.5 h-3.5 text-[#FF4D1C]" aria-hidden="true" />
        <span>[KILL SWITCH: F12]</span>
      </button>
    </footer>
  );
}
