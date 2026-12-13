"use client";

import React, { useEffect } from "react";
import { NolanMiniOrb } from "@/components/NolanMiniOrb";
import { useNolanHudStore } from "@/store/hudStore";

export default function MiniOrbWindowPage() {
  useEffect(() => {
    document.documentElement.style.background = "transparent";
    document.body.style.background = "transparent";

    useNolanHudStore.getState().initWebSocket();

    const tauri = (window as any).__TAURI__;
    let cancelled = false;
    let unlistenKill: (() => void) | undefined;
    let unlistenVoice: (() => void) | undefined;

    if (tauri?.event?.listen) {
      tauri.event
        .listen("shortcut:kill_switch", () => {
          useNolanHudStore.setState((state) => ({
            commandState: "failed",
            voiceState: "idle",
            voiceCaptureActive: false,
            pendingGates: [],
            computerUseState: {
              ...state.computerUseState,
              active: false,
              perimeterActive: false,
              lastUpdatedAt: new Date().toISOString(),
            },
          }));
        })
        .then((fn: () => void) => {
          if (cancelled) {
            fn();
          } else {
            unlistenKill = fn;
          }
        })
        .catch(() => {});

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
    }

    return () => {
      cancelled = true;
      unlistenKill?.();
      unlistenVoice?.();
    };
  }, []);

  const handleRimDoubleClick = () => {
    const tauri = (window as any).__TAURI__;
    if (tauri?.core?.invoke) {
      void tauri.core.invoke("trigger_quick_command").catch(() => {});
    }
  };

  return (
    <main
      data-nolan-transparent-window="true"
      data-tauri-drag-region
      onDoubleClick={handleRimDoubleClick}
      className="w-screen h-screen bg-transparent flex items-center justify-center relative select-none overflow-hidden"
    >
      <div className="relative flex items-center justify-center">
        <NolanMiniOrb className="w-16 h-16" />
      </div>
    </main>
  );
}
