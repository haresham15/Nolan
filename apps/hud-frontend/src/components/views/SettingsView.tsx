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
    { key: "GEMINI_API_KEY", label: "Google Gemini 4 Argon / Pro", status: "CONFIGURED" },
    { key: "ANTHROPIC_API_KEY", label: "Claude Code CLI Bridge (agy/CLI)", status: "CONFIGURED" },
    { key: "WISPR_FLOW_API_KEY", label: "Wispr Flow Context-Aware STT", status: "CONFIGURED (LOCAL DUAL-MODE)" },
    { key: "HOME_ASSISTANT_TOKEN", label: "Home Assistant & Matter Hub", status: "CONFIGURED" },
    { key: "CANVAS_API_TOKEN", label: "Canvas LMS University Connector", status: "CONFIGURED" },
    { key: "SIRI_HMAC_SECRET", label: "iOS Siri Shortcuts HMAC-SHA256", status: "CONFIGURED" },
  ];

  const shortcuts = [
    { key: "Ctrl + K / Win + J", desc: "Open global command palette" },
    { key: "Ctrl + B", desc: "Toggle navigation sidebar" },
    { key: "Ctrl + I", desc: "Toggle execution inspector panel" },
    { key: "Enter", desc: "Submit command in composer" },
    { key: "Shift + Enter", desc: "Insert line break in composer" },
    { key: "Esc", desc: "Close modal / Emergency abort execution" },
  ];

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12 font-sans select-none">
      {/* Header */}
      <div className="pb-4 border-b border-jarvis-border/70">
        <div className="flex items-center gap-2 mb-1">
          <span className="text-xs font-mono text-jarvis-cyan px-2 py-0.5 rounded bg-jarvis-cyan/10 border border-jarvis-cyan/30 font-semibold">
            Windows 11 DPAPI Encrypted
          </span>
          <span className="text-xs font-mono text-neutral-400">Security & Configuration</span>
        </div>
        <h2 className="text-xl font-bold text-neutral-100 tracking-tight">
          Settings, Persona & Security Policy
        </h2>
        <p className="text-sm text-neutral-400 mt-0.5">
          Configure J.A.R.V.I.S. conversational persona, voice engine, keyboard shortcuts, and hardware guardrails
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Persona Engine & Voice */}
        <div className="space-y-6">
          {/* Persona Card */}
          <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
            <div className="flex items-center gap-2 text-sm font-bold text-neutral-100">
              <Cpu className="w-4 h-4 text-jarvis-cyan" />
              <span>Persona & Verbal Delivery Engine</span>
            </div>

            <div className="space-y-2">
              <label className="text-xs font-mono text-neutral-400">Persona Profile</label>
              <select
                value={personaStyle}
                onChange={(e) => setPersonaStyle(e.target.value)}
                className="w-full bg-jarvis-surface border border-jarvis-border rounded-lg px-3 py-2 text-xs font-mono text-neutral-200 focus:outline-none focus:border-jarvis-cyan"
              >
                <option value="BRITISH_WIT">British Wit & Situational Brevity (Default)</option>
                <option value="TECHNICAL_EXCISE">Concise Technical Executive (Minimal Speech)</option>
                <option value="ACADEMIC_PEER">Academic Researcher & Peer Reviewer</option>
              </select>
              <p className="text-[11px] font-sans text-neutral-400 leading-relaxed pt-1">
                J.A.R.V.I.S. maintains situational awareness, delivering dry wit during routine status checks and rigorous precision during complex software builds.
              </p>
            </div>
          </div>

          {/* Voice Engine */}
          <div className="p-6 rounded-2xl bg-jarvis-panel border border-jarvis-border/80 space-y-4">
            <div className="flex items-center gap-2 text-sm font-bold text-neutral-100">
              <Mic className="w-4 h-4 text-jarvis-cyan" />
              <span>Speech-to-Text & Context Biasing</span>
            </div>

            <div className="space-y-3">
              <div className="flex items-center justify-between p-3 rounded-xl bg-jarvis-surface border border-jarvis-border/60">
                <div>
                  <h4 className="text-xs font-bold text-neutral-200">Active Dictation Engine</h4>
                  <p className="text-[11px] font-mono text-neutral-400">
                    {sttEngine === "WISPR_FLOW"
                      ? "Wispr Flow (Speech Auto-Editing Active)"
                      : "Faster-Whisper (Local Fallback)"}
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
                  <h4 className="text-xs font-bold text-neutral-200">Active Window Context Biasing</h4>
                  <p className="text-[11px] text-neutral-400">
                    Injects IDE/browser titles into STT prompt for vocabulary accuracy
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
                  {activeWindowBiasing ? "ENABLED" : "DISABLED"}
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
                <span>Windows DPAPI Credential Vault</span>
              </div>
              <span className="text-[10px] font-mono text-emerald-400 font-bold">100% Redacted</span>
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
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 font-bold">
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
              <span>Keyboard Navigation Shortcuts</span>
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
