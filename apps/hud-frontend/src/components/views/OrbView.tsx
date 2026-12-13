"use client";

import React, { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { KeyRound, Maximize2, Mic, MicOff, Minimize2, Monitor, MonitorOff, Sparkles, Zap } from "lucide-react";
import {
  ChatDrawer,
  createEmptyAudioBands,
  GeminiLiveClient,
  NolanAudioEngine,
  NolanVisualState,
  OrbChatMessage,
  TelemetryOverlay,
} from "@nolan/orb-core";
import { useNolanHudStore } from "@/store/hudStore";
import { LiveJobTray } from "@/components/LiveJobTray";

const NolanOrb = dynamic(() => import("@nolan/orb-core").then((m) => m.NolanOrb), {
  ssr: false,
  loading: () => (
    <div className="w-full h-full flex items-center justify-center">
      <div className="w-24 h-24 rounded-full bg-amber-500/20 border border-amber-400/50 animate-pulse shadow-[0_0_48px_rgba(255,149,0,0.45)]" />
    </div>
  ),
});

const DAEMON_BASE = "http://127.0.0.1:8420";

export function OrbView() {
  const {
    orbMood,
    setOrbMood,
    neonPlanGoal,
    neonWorkers,
    neonPendingApproval,
    orbToolPulseTs,
    lastJobNarration,
    dispatchNeonGoal,
    dispatchLiveJob,
    fetchLiveJobs,
    resolveGate,
    voiceCaptureActive,
    pendingVoiceToggle,
    setVoiceCaptureActive,
    setVoiceState,
    consumePendingVoiceToggle,
  } = useNolanHudStore();

  const [zenMode, setZenMode] = useState(false);
  const [voiceLive, setVoiceLive] = useState(false);
  const [shareScreen, setShareScreen] = useState(false);
  const [byokKey, setByokKey] = useState("");
  const [showKeyInput, setShowKeyInput] = useState(false);
  const [chatMsgs, setChatMsgs] = useState<OrbChatMessage[]>([
    {
      id: "nolan-welcome",
      role: "NOLAN",
      text: "Nolan Neural Sphere online, sir. Connect Gemini 3.8 Live voice or dispatch a multi-agent Neon plan below.",
      timestamp: new Date().toLocaleTimeString(),
    },
  ]);

  const audioBandsRef = useRef(createEmptyAudioBands());
  const audioEngineRef = useRef<NolanAudioEngine | null>(null);
  const liveClientRef = useRef<GeminiLiveClient | null>(null);
  const voiceLiveRef = useRef(false);

  useEffect(() => {
    voiceLiveRef.current = voiceLive;
  }, [voiceLive]);

  useEffect(() => {
    void fetchLiveJobs();
    if (typeof window !== "undefined") {
      const saved = window.localStorage.getItem("nolan_byok_gemini_key");
      if (saved) setByokKey(saved);
    }
    return () => {
      liveClientRef.current?.disconnect();
      void audioEngineRef.current?.stop();
      if (voiceLiveRef.current) {
        useNolanHudStore.getState().setVoiceCaptureActive(false);
        useNolanHudStore.getState().setVoiceState("idle");
      }
    };
  }, [fetchLiveJobs]);

  useEffect(() => {
    if (!lastJobNarration) return;
    pushChat("NOLAN", lastJobNarration.narration);
    if (liveClientRef.current?.isConnected) {
      liveClientRef.current.injectJobNarration(
        lastJobNarration.job_id,
        lastJobNarration.status,
        lastJobNarration.narration
      );
    }
  }, [lastJobNarration]);

  useEffect(() => {
    if (!shareScreen || !voiceLive) return;
    let cancelled = false;
    const timer = setInterval(async () => {
      if (cancelled || !liveClientRef.current?.isConnected) return;
      try {
        const res = await fetch(`${DAEMON_BASE}/api/v1/context/screen/stream/frame`, { method: "POST" });
        if (!res.ok) return;
        const data = await res.json();
        if (data.success && data.changed && data.image_b64) {
          liveClientRef.current?.sendScreenFrame(data.image_b64, data.mime_type || "image/png");
        }
      } catch {
        // ignore transient frame poll errors
      }
    }, 1000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [shareScreen, voiceLive]);

  const toggleShareScreen = async () => {
    const next = !shareScreen;
    setShareScreen(next);
    try {
      await fetch(`${DAEMON_BASE}/api/v1/context/screen/stream/toggle`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: next }),
      });
    } catch {
      // ignore if daemon unreachable
    }
  };

  const pushChat = (role: OrbChatMessage["role"], text: string) => {
    setChatMsgs((prev) => [
      ...prev.slice(-40),
      { id: `${Date.now()}-${Math.random()}`, role, text, timestamp: new Date().toLocaleTimeString() },
    ]);
  };

  const stopLiveVoice = async () => {
    liveClientRef.current?.disconnect();
    await audioEngineRef.current?.stop();
    voiceLiveRef.current = false;
    setVoiceLive(false);
    setVoiceCaptureActive(false);
    setVoiceState("idle");
    setOrbMood("IDLE");
  };

  const startLiveVoice = async () => {
    if (voiceLiveRef.current) return;

    let token = byokKey.trim();
    if (!token && typeof window !== "undefined") {
      token = (window.localStorage.getItem("nolan_byok_gemini_key") || "").trim();
    }
    let isEphemeral = false;

    // Prefer single-use ephemeral token minted from Windows DPAPI vault
    try {
      const res = await fetch(`${DAEMON_BASE}/api/v1/voice/ephemeral_token`, { method: "POST" });
      const data = await res.json();
      if (data.success && data.token) {
        token = data.token;
        isEphemeral = true;
      }
    } catch {
      // Fallback to BYOK key
    }

    if (!token) {
      setShowKeyInput(true);
      voiceLiveRef.current = false;
      setVoiceLive(false);
      setVoiceCaptureActive(false);
      setVoiceState("idle");
      setOrbMood("IDLE");
      pushChat("SYSTEM", "Store GEMINI_API_KEY in DPAPI vault (`nolan.ps1 set-key GEMINI_API_KEY ...`) or enter a BYOK key to connect Gemini 3.8 Live.");
      return;
    }

    try {
      const client = new GeminiLiveClient();
      const engine = new NolanAudioEngine({
        captureWorkletUrl: "/worklets/capture-processor.js",
        playbackWorkletUrl: "/worklets/playback-processor.js",
        onPcm16kChunk: (buf) => client.sendAudioChunk(buf),
      });
      liveClientRef.current = client;
      audioEngineRef.current = engine;

      await client.connect({
        apiKey: token,
        isEphemeralToken: isEphemeral,
        callbacks: {
          onStateChange: (s) => {
            setOrbMood(s);
            if (s === "LISTENING") setVoiceState("listening");
            else if (s === "SPEAKING") setVoiceState("speaking");
            else if (s === "THINKING") setVoiceState("thinking");
          },
          onAudioOutput: (pcm24k) => engine.enqueuePcm24k(pcm24k),
          onInterrupted: () => engine.flushPlayback(),
          onTranscript: (role, text) => pushChat(role, text),
          onError: (err) => pushChat("SYSTEM", `Gemini Live error: ${err}`),
          onConnected: (ok) => {
            voiceLiveRef.current = ok;
            setVoiceLive(ok);
            setVoiceCaptureActive(ok);
            setVoiceState(ok ? "listening" : "idle");
          },
          tools: {
            onDispatchNolanJob: async (intent, domain, priority, ctx) => {
              pushChat("SYSTEM", `Async job queued (${domain || "general"}): ${intent}`);
              return await dispatchLiveJob(intent, domain || "general", priority || "normal", ctx);
            },
            onGetJobStatus: async (jobId) => {
              const res = await fetch(`${DAEMON_BASE}/api/v1/live/jobs/${encodeURIComponent(jobId)}`);
              return await res.json();
            },
            onTriggerProtocol: async (protocolId) => {
              const res = await fetch(`${DAEMON_BASE}/api/v1/protocols/${encodeURIComponent(protocolId)}/trigger`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({}),
              });
              return await res.json();
            },
            onDispatchOrchestration: async (goal, ctx) => {
              pushChat("SYSTEM", `Neon deep-path dispatched: ${goal}`);
              return await dispatchNeonGoal(goal, ctx);
            },
            onResolveApproval: async (gateId, resolution, passkey) => {
              await resolveGate(gateId, resolution, passkey);
              setOrbMood("LISTENING");
              return { ok: true, gateId, resolution };
            },
          },
        },
      });
      await engine.start();
      voiceLiveRef.current = true;
      setVoiceLive(true);
      setVoiceCaptureActive(true);
      setVoiceState("listening");
    } catch (err) {
      pushChat("SYSTEM", `Unable to initialize voice pipeline: ${String(err)}`);
      voiceLiveRef.current = false;
      setVoiceLive(false);
      setVoiceCaptureActive(false);
      setVoiceState("idle");
      setOrbMood("IDLE");
    }
  };

  const toggleLiveVoice = async () => {
    if (voiceLiveRef.current) {
      await stopLiveVoice();
    } else {
      await startLiveVoice();
    }
  };

  // Sync BottomTelemetryBar / global voice toggle requests with NolanAudioEngine + GeminiLiveClient
  useEffect(() => {
    if (!pendingVoiceToggle) return;
    consumePendingVoiceToggle();
    if (voiceCaptureActive && !voiceLiveRef.current) {
      void startLiveVoice();
    } else if (!voiceCaptureActive && voiceLiveRef.current) {
      void stopLiveVoice();
    }
  }, [pendingVoiceToggle, voiceCaptureActive, consumePendingVoiceToggle]);

  const handleSend = async (text: string) => {
    pushChat("USER", text);
    if (liveClientRef.current?.isConnected) {
      liveClientRef.current.sendText(text);
    } else {
      const res = await dispatchNeonGoal(text);
      if (res?.voice_summary) {
        pushChat("NOLAN", res.voice_summary);
      }
    }
  };

  const handleResolveOrbApproval = async (gateId: string, resolution: "APPROVED" | "DENIED") => {
    await resolveGate(gateId, resolution);
    useNolanHudStore.setState({ neonPendingApproval: null, orbMood: voiceLive ? "LISTENING" : "IDLE" });
    pushChat("SYSTEM", `Approval gate ${gateId.slice(0, 8)} ${resolution}.`);
  };

  const states: NolanVisualState[] = [
    "IDLE",
    "LISTENING",
    "THINKING",
    "DISPATCHED_LOCAL",
    "SPEAKING",
    "INSPECTING_PAGE",
    "APPROVAL_REQUIRED",
  ];

  return (
    <div className={`${zenMode ? "fixed inset-0 z-50 bg-[#080b12] p-5" : "h-[calc(100vh-7.5rem)] max-w-6xl mx-auto"} flex flex-col gap-4`}>
      {/* Controls Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <Sparkles className="w-5 h-5 text-amber-400" aria-hidden="true" />
          <div>
            <h1 className="text-lg font-semibold text-neutral-100 tracking-tight">Nolan Sphere</h1>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowKeyInput((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-jarvis-panel border border-jarvis-border text-xs font-sans text-neutral-300 hover:text-amber-200"
          >
            <KeyRound className="w-3.5 h-3.5 text-amber-400" aria-hidden="true" />
            API Key
          </button>

          <button
            type="button"
            onClick={() => void dispatchNeonGoal("Inspect this Dia repo page, pull open issues, and draft a fix plan")}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-jarvis-panel border border-amber-500/40 text-xs font-sans text-amber-200 hover:bg-amber-500/15"
          >
            <Zap className="w-3.5 h-3.5 text-amber-400" aria-hidden="true" />
            Test Swarm
          </button>

          <button
            type="button"
            onClick={() => void toggleShareScreen()}
            aria-pressed={shareScreen}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-sans ${
              shareScreen
                ? "bg-cyan-500/20 border-cyan-400/60 text-cyan-200"
                : "bg-jarvis-panel border-jarvis-border text-neutral-300 hover:text-cyan-200"
            }`}
          >
            {shareScreen ? <Monitor className="w-3.5 h-3.5 text-cyan-300" aria-hidden="true" /> : <MonitorOff className="w-3.5 h-3.5 text-neutral-400" aria-hidden="true" />}
            {shareScreen ? "Sharing 1 fps" : "Share Active Window"}
          </button>

          <button
            type="button"
            onClick={() => void toggleLiveVoice()}
            className={`inline-flex items-center gap-2 px-4 py-1.5 rounded-lg text-xs font-sans font-medium border ${
              voiceLive
                ? "bg-red-500/20 border-red-400/70 text-red-200"
                : "bg-amber-400 text-neutral-950 border-amber-300 hover:bg-amber-300"
            }`}
          >
            {voiceLive ? <MicOff className="w-3.5 h-3.5" aria-hidden="true" /> : <Mic className="w-3.5 h-3.5" aria-hidden="true" />}
            {voiceLive ? "Disconnect" : "Connect Voice"}
          </button>

          <button
            type="button"
            onClick={() => setZenMode((v) => !v)}
            aria-label={zenMode ? "Exit fullscreen holographic mode" : "Enter fullscreen holographic mode"}
            className="p-2 rounded-lg bg-jarvis-panel border border-jarvis-border text-neutral-300 hover:text-amber-200"
          >
            {zenMode ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {showKeyInput && (
        <div className="p-3 rounded-xl bg-jarvis-panel border border-amber-500/35 flex flex-col sm:flex-row items-center gap-2.5">
          <input
            type="password"
            value={byokKey}
            onChange={(e) => {
              setByokKey(e.target.value);
              if (typeof window !== "undefined") window.localStorage.setItem("nolan_byok_gemini_key", e.target.value);
            }}
            placeholder="Gemini API Key (optional if daemon DPAPI key is configured)"
            aria-label="Gemini API Key"
            className="flex-1 w-full px-3 py-1.5 rounded-lg bg-jarvis-surface border border-jarvis-border text-xs font-mono text-neutral-100"
          />
        </div>
      )}

      {/* Main Split: 3D Holographic Stage + Glassmorphic Chat Drawer */}
      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-8 relative rounded-2xl border border-amber-500/25 bg-[radial-gradient(ellipse_at_center,rgba(255,149,0,0.12)_0%,rgba(10,13,20,0.96)_68%)] overflow-hidden min-h-[360px]">
          <NolanOrb
            state={orbMood}
            workers={neonWorkers}
            audioEngine={audioEngineRef.current}
            audioBandsRef={audioBandsRef}
            particleCount={28000}
            toolPulseTimestamp={orbToolPulseTs}
          />
          <div className="absolute inset-0 pointer-events-none">
            <TelemetryOverlay
              state={orbMood}
              planGoal={neonPlanGoal}
              workers={neonWorkers}
              pendingApproval={neonPendingApproval}
              onResolveApproval={(gid, res) => void handleResolveOrbApproval(gid, res)}
            />
          </div>
        </div>

        <div className="lg:col-span-4 min-h-[300px] flex flex-col gap-3">
          {/* Visual State Machine Preview Strip */}
          <div className="p-2.5 rounded-xl bg-jarvis-panel border border-jarvis-border/80 flex flex-wrap gap-1.5">
            {states.map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setOrbMood(st)}
                className={`px-2 py-1 rounded-md text-[10px] font-mono transition-colors ${
                  orbMood === st
                    ? "bg-amber-400 text-neutral-950 font-semibold"
                    : "bg-jarvis-surface text-neutral-400 hover:text-neutral-100"
                }`}
              >
                {st.replace("_", " ")}
              </button>
            ))}
          </div>

          <LiveJobTray
            compact
            onResolveGate={(gid, res) => void handleResolveOrbApproval(gid, res)}
          />

          <div className="flex-1 min-h-0">
            <ChatDrawer
              messages={chatMsgs}
              onSendMessage={(txt) => void handleSend(txt)}
              onInspectCommand={(q) => void handleSend(`Inspect the active Dia browser tab: ${q}`)}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
