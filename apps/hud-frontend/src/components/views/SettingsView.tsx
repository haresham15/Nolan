"use client";

import React, { useState } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import {
  Shield,
  KeyRound,
  Sliders,
  Mic,
  Keyboard,
  Lock,
  CheckCircle2,
  AlertTriangle,
  FolderLock,
  Cpu,
} from "lucide-react";

export function SettingsView() {
  const { sttEngine, switchSttEngine } = useJarvisHudStore();
  const [personaStyle, setPersonaStyle] = useState("BRITISH_WIT");
  const [activeWindowBiasing, setActiveWindowBiasing] = useState(true);

  const credentials = [
    { key: "GEMINI_API_KEY", label: "Google Gemini", status: "Configured" },
    { key: "ANTHROPIC_API_KEY", label: "Anthropic Claude", status: "Configured" },
    { key: "WISPR_FLOW_API_KEY", label: "Wispr Flow STT", status: "Configured" },
    { key: "HOME_ASSISTANT_TOKEN", label: "Home Assistant", status: "Configured" },
    { key: "CANVAS_API_TOKEN", label: "Canvas LMS", status: "Configured" },
    { key: "SIRI_HMAC_SECRET", label: "Siri Shortcuts Secret", status: "Configured" },
  ];

  const shortcuts = [
    { key: "Ctrl + K", desc: "Open command palette" },
    { key: "Ctrl + B", desc: "Toggle navigation sidebar" },
    { key: "Ctrl + I", desc: "Toggle inspector panel" },
    { key: "Enter", desc: "Submit command" },
    { key: "Shift + Enter", desc: "Insert line break" },
    { key: "Esc", desc: "Close modal / Abort execution" },
  ];

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12 font-sans select-none">
      {/* Header */}
      <div className="pb-4 border-b border-jarvis-border/70">
        <h2 className="text-xl font-bold text-neutral-100 tracking-tight">
          Settings
        </h2>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Persona Engine & Voice */}
        <div className="space-y-6">
          {/* Gemini Web Commercial Route Card */}
          <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-neutral-100">
                <Shield className="w-4 h-4 text-jarvis-cyan" />
                <span>Gemini Commercial Web Route</span>
              </div>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                $0 API Cost • Consumer Plan
              </span>
            </div>

            <p className="text-xs text-neutral-400 leading-relaxed">
              Routes deep live brainstorming through your logged-in Google Account / Gemini Advanced web session via persistent CDP profile.
            </p>

            <div className="p-3 rounded-xl bg-jarvis-surface border border-jarvis-border/60 flex items-center justify-between">
              <div>
                <h5 className="text-xs font-semibold text-neutral-200">Google Session Profile</h5>
                <span className="text-[10px] font-mono text-neutral-500">
                  %LOCALAPPDATA%\JarvisGeminiProfile
                </span>
              </div>
              <button
                type="button"
                onClick={async () => {
                  try {
                    await fetch("http://127.0.0.1:8420/api/v1/voice/gemini_web/auth", { method: "POST" });
                  } catch (e) {
                    console.error("Auth window trigger error:", e);
                  }
                }}
                className="px-3 py-1.5 rounded-lg bg-jarvis-cyan hover:bg-jarvis-cyan/90 text-neutral-950 font-semibold text-xs transition-colors cursor-pointer"
              >
                Open Gemini Window
              </button>
            </div>
          </div>

          {/* Voice Engine */}
          <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
            <div className="flex items-center gap-2 text-sm font-bold text-neutral-100">
              <Mic className="w-4 h-4 text-jarvis-cyan" />
              <span>Speech &amp; Dictation</span>
            </div>

            <div className="space-y-3">
              <div className="flex items-center justify-between p-3 rounded-xl bg-jarvis-surface border border-jarvis-border/60">
                <div>
                  <h4 className="text-xs font-semibold text-neutral-200">Engine</h4>
                  <p className="text-[11px] text-neutral-400">
                    {sttEngine === "WISPR_FLOW"
                      ? "Wispr Flow"
                      : "Faster-Whisper"}
                  </p>
                </div>
                <button
                  onClick={() =>
                    switchSttEngine(sttEngine === "WISPR_FLOW" ? "FASTER_WHISPER" : "WISPR_FLOW")
                  }
                  className="px-3 py-1.5 rounded-lg bg-jarvis-panel hover:bg-jarvis-card border border-jarvis-cyan/30 text-xs font-mono text-jarvis-cyan transition-colors"
                >
                  Switch
                </button>
              </div>

              <div className="flex items-center justify-between p-3 rounded-xl bg-jarvis-surface border border-jarvis-border/60">
                <div>
                  <h4 className="text-xs font-semibold text-neutral-200">Window Context Biasing</h4>
                  <p className="text-[11px] text-neutral-400">
                    Injects active window title into dictation prompt
                  </p>
                </div>
                <button
                  onClick={() => setActiveWindowBiasing(!activeWindowBiasing)}
                  className={`px-3 py-1 rounded-md text-xs font-mono font-bold transition-colors ${
                    activeWindowBiasing
                      ? "bg-jarvis-cyan/20 text-jarvis-cyan border border-jarvis-cyan/40"
                      : "bg-neutral-800 text-neutral-400"
                  }`}
                >
                  {activeWindowBiasing ? "Enabled" : "Disabled"}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right: Keyring Vault Audit & Keyboard Guide */}
        <div className="space-y-6">
          {/* Windows DPAPI Vault */}
          <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-neutral-100">
                <KeyRound className="w-4 h-4 text-emerald-400" />
                <span>Credentials</span>
              </div>
              <span className="text-[10px] font-mono text-emerald-400 font-medium">Encrypted</span>
            </div>

            <div className="space-y-2">
              {credentials.map((cred) => (
                <div
                  key={cred.key}
                  className="p-3 rounded-xl bg-jarvis-surface border border-jarvis-border/60 flex items-center justify-between text-xs"
                >
                  <div>
                    <h5 className="font-sans font-semibold text-neutral-200">{cred.label}</h5>
                    <span className="text-[10px] font-mono text-neutral-500">{cred.key}</span>
                  </div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                    {cred.status}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Keyboard Shortcuts Reference */}
          <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
            <div className="flex items-center gap-2 text-sm font-bold text-neutral-100">
              <Keyboard className="w-4 h-4 text-jarvis-cyan" />
              <span>Shortcuts</span>
            </div>

            <div className="space-y-2">
              {shortcuts.map((sc, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between p-2.5 rounded-lg bg-jarvis-surface border border-jarvis-border/50 text-xs"
                >
                  <span className="text-neutral-300 font-sans">{sc.desc}</span>
                  <kbd className="font-mono text-xs px-2 py-0.5 rounded bg-jarvis-panel border border-jarvis-border text-neutral-300">
                    {sc.key}
                  </kbd>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
