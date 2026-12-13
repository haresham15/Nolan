import React, { useEffect, useRef, useState } from "react";
import { KeyRound, Mic, MicOff, Settings, Trash2 } from "lucide-react";
import {
  ChatDrawer,
  createEmptyAudioBands,
  GeminiLiveClient,
  NolanAudioEngine,
  NolanOrb,
  NolanVisualState,
  OrbChatMessage,
  OrbitingWorkerNode,
  TelemetryOverlay,
} from "@nolan/orb-core";
import { inspectPageWithGemini } from "../inspector/geminiInspector";

const DAEMON_BASE = "http://127.0.0.1:8420";

export function SidePanelApp() {
  const [orbState, setOrbState] = useState<NolanVisualState>("IDLE");
  const [workers, setWorkers] = useState<OrbitingWorkerNode[]>([]);
  const [messages, setMessages] = useState<OrbChatMessage[]>([]);
  const [apiKey, setApiKey] = useState("");
  const [useLocalDaemon, setUseLocalDaemon] = useState(true);
  const [showSettings, setShowSettings] = useState(false);
  const [voiceLive, setVoiceLive] = useState(false);
  const [toolPulseTs, setToolPulseTs] = useState(0);

  const audioBandsRef = useRef(createEmptyAudioBands());
  const audioEngineRef = useRef<NolanAudioEngine | null>(null);
  const liveClientRef = useRef<GeminiLiveClient | null>(null);

  useEffect(() => {
    void (async () => {
      const stored = await chrome.storage.local.get(["nolanGeminiApiKey", "nolanUseLocalDaemon"]);
      if (typeof stored.nolanGeminiApiKey === "string") setApiKey(stored.nolanGeminiApiKey);
      if (typeof stored.nolanUseLocalDaemon === "boolean") setUseLocalDaemon(stored.nolanUseLocalDaemon);
    })();
    return () => {
      liveClientRef.current?.disconnect();
      void audioEngineRef.current?.stop();
    };
  }, []);

  const pushMsg = (role: OrbChatMessage["role"], text: string, highlightsCount?: number) => {
    setMessages((prev) => [
      ...prev.slice(-40),
      { id: `${Date.now()}-${Math.random()}`, role, text, timestamp: new Date().toLocaleTimeString(), highlightsCount },
    ]);
  };

  const saveSettings = async (nextKey: string, nextDaemon: boolean) => {
    setApiKey(nextKey);
    setUseLocalDaemon(nextDaemon);
    await chrome.storage.local.set({ nolanGeminiApiKey: nextKey, nolanUseLocalDaemon: nextDaemon });
  };

  const runPageInspection = async (query: string) => {
    setOrbState("INSPECTING_PAGE");
    setToolPulseTs(Date.now());
    pushMsg("USER", `/inspect ${query}`);

    try {
      const captured = await chrome.runtime.sendMessage({ type: "INSPECT_ACTIVE_TAB", includeScreenshot: true });
      if (!captured?.ok || !captured.bundle) {
        pushMsg("SYSTEM", captured?.error || "Unable to inspect active Dia tab.");
        setOrbState(voiceLive ? "LISTENING" : "IDLE");
        return { ok: false, error: captured?.error || "Extraction failed" };
      }

      if (!apiKey.trim()) {
        pushMsg("SYSTEM", "Set GEMINI_API_KEY in settings for direct BYOK multimodal page inspection.");
        setOrbState(voiceLive ? "LISTENING" : "IDLE");
        return { ok: false, error: "GEMINI_API_KEY missing" };
      }

      const result = await inspectPageWithGemini({
        apiKey: apiKey.trim(),
        query,
        bundle: captured.bundle,
        screenshotJpegB64: captured.screenshotJpegB64,
      });

      if (result.highlights.length > 0) {
        await chrome.runtime.sendMessage({
          type: "HIGHLIGHT_ELEMENTS",
          targets: result.highlights.map((h) => ({ nolanId: h.nolanId, label: h.label })),
        });
      }

      pushMsg("NOLAN", result.markdownAnalysis, result.highlights.length);
      if (liveClientRef.current?.isConnected) {
        liveClientRef.current.sendText(`Summarize briefly aloud for the user: ${result.summary}`);
      }
      setOrbState(voiceLive ? "LISTENING" : "IDLE");
      return { ok: true, summary: result.summary, highlights: result.highlights.length };
    } catch (err) {
      pushMsg("SYSTEM", `Inspection error: ${String(err)}`);
      setOrbState(voiceLive ? "LISTENING" : "IDLE");
      return { ok: false, error: String(err) };
    }
  };

  const dispatchToNeon = async (goal: string, context?: string) => {
    setOrbState("THINKING");
    setToolPulseTs(Date.now());
    try {
      const res = await fetch(`${DAEMON_BASE}/api/v1/neon/dispatch`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ goal, context }),
      });
      const data = await res.json();
      if (Array.isArray(data.workers)) {
        setWorkers(
          data.workers.map((w: Record<string, unknown>) => ({
            workerId: String(w.worker_id || ""),
            taskId: String(w.task_id || ""),
            profile: (w.profile as OrbitingWorkerNode["profile"]) || "hydrogen-dev",
            label: String(w.summary || goal),
            status: (w.status as OrbitingWorkerNode["status"]) || "COMPLETED",
            updatedAt: Date.now(),
          }))
        );
      }
      pushMsg("NOLAN", data.voice_summary || "Neon orchestration complete.");
      setOrbState(voiceLive ? "LISTENING" : "IDLE");
      return data;
    } catch (err) {
      pushMsg("SYSTEM", `Neon daemon unreachable on :8420 (${String(err)}).`);
      setOrbState(voiceLive ? "LISTENING" : "IDLE");
      return { ok: false, error: String(err) };
    }
  };

  const toggleLiveVoice = async () => {
    if (voiceLive) {
      liveClientRef.current?.disconnect();
      await audioEngineRef.current?.stop();
      setVoiceLive(false);
      setOrbState("IDLE");
      return;
    }

    let token = apiKey.trim();
    let isEphemeral = false;

    if (useLocalDaemon) {
      try {
        const res = await fetch(`${DAEMON_BASE}/api/v1/voice/ephemeral_token`, { method: "POST" });
        const data = await res.json();
        if (data.success && data.token) {
          token = data.token;
          isEphemeral = true;
        }
      } catch {
        // fallback to BYOK key
      }
    }

    if (!token) {
      setShowSettings(true);
      pushMsg("SYSTEM", "Enter your GEMINI_API_KEY (or store it in local Nolan DPAPI vault) to start Gemini 3.8 Live voice.");
      return;
    }

    try {
      const client = new GeminiLiveClient();
      const engine = new NolanAudioEngine({
        captureWorkletUrl: chrome.runtime.getURL("worklets/capture-processor.js"),
        playbackWorkletUrl: chrome.runtime.getURL("worklets/playback-processor.js"),
        onPcm16kChunk: (buf) => client.sendAudioChunk(buf),
      });

      liveClientRef.current = client;
      audioEngineRef.current = engine;

      await client.connect({
        apiKey: token,
        isEphemeralToken: isEphemeral,
        callbacks: {
          onStateChange: (s) => setOrbState(s),
          onAudioOutput: (bytes) => engine.enqueuePcm24k(bytes),
          onInterrupted: () => engine.flushPlayback(),
          onTranscript: (role, text) => pushMsg(role, text),
          onError: (err) => pushMsg("SYSTEM", `Live voice error: ${err}`),
          onConnected: (c) => setVoiceLive(c),
          tools: {
            onInspectActivePage: (q) => runPageInspection(q),
            onDispatchOrchestration: (goal, ctx) => dispatchToNeon(goal, ctx),
            onHighlightElements: async (ids, note) => {
              await chrome.runtime.sendMessage({
                type: "HIGHLIGHT_ELEMENTS",
                targets: ids.map((id) => ({ nolanId: id, label: note })),
              });
              return { ok: true, count: ids.length };
            },
          },
        },
      });

      await engine.start();
      setVoiceLive(true);
    } catch (err) {
      pushMsg("SYSTEM", `Voice start failed: ${String(err)}`);
      setVoiceLive(false);
      setOrbState("IDLE");
    }
  };

  return (
    <div className="h-screen w-screen flex flex-col bg-[#0d1017] text-neutral-100 overflow-hidden">
      {/* Header */}
      <header className="px-3.5 py-2.5 border-b border-amber-500/20 flex items-center justify-between bg-[#111520]">
        <div className="flex items-center gap-2">
          <span className="w-2.5 h-2.5 rounded-full bg-amber-400 shadow-[0_0_10px_#FFAE00]" />
          <span className="font-mono text-xs font-semibold tracking-wider text-amber-100">NOLAN · DIA</span>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => void chrome.runtime.sendMessage({ type: "CLEAR_HIGHLIGHTS" })}
            className="p-1.5 rounded-lg text-neutral-400 hover:text-amber-200 hover:bg-white/5"
            title="Clear amber page highlights"
          >
            <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => setShowSettings((v) => !v)}
            className="p-1.5 rounded-lg text-neutral-400 hover:text-amber-200 hover:bg-white/5"
            title="BYOK API Key & Daemon Settings"
          >
            <Settings className="w-3.5 h-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => void toggleLiveVoice()}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg font-mono text-[11px] font-semibold border ${
              voiceLive
                ? "bg-red-500/20 border-red-400/60 text-red-200"
                : "bg-amber-400 text-neutral-950 border-amber-300"
            }`}
          >
            {voiceLive ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
            {voiceLive ? "Stop" : "Live Voice"}
          </button>
        </div>
      </header>

      {/* Collapsible BYOK Settings */}
      {showSettings && (
        <div className="p-3 bg-[#141926] border-b border-amber-500/25 space-y-2 text-xs">
          <label className="flex items-center gap-1.5 font-mono text-[11px] text-amber-200">
            <KeyRound className="w-3.5 h-3.5" />
            BYOK GEMINI_API_KEY (chrome.storage.local)
          </label>
          <input
            type="password"
            value={apiKey}
            onChange={(e) => void saveSettings(e.target.value, useLocalDaemon)}
            placeholder="AIzaSy..."
            className="w-full px-2.5 py-1.5 rounded-lg bg-[#0c0f17] border border-neutral-700 text-neutral-100 font-mono text-xs"
          />
          <label className="flex items-center gap-2 text-[11px] text-neutral-300 cursor-pointer">
            <input
              type="checkbox"
              checked={useLocalDaemon}
              onChange={(e) => void saveSettings(apiKey, e.target.checked)}
            />
            Prefer local Nolan daemon (:8420) ephemeral token &amp; Neon orchestration
          </label>
        </div>
      )}

      {/* 3D Holographic Orb Stage */}
      <div className="relative h-60 shrink-0 border-b border-amber-500/15 bg-gradient-to-b from-[#0d1017] to-[#121622]">
        <NolanOrb
          state={orbState}
          workers={workers}
          audioEngine={audioEngineRef.current}
          audioBandsRef={audioBandsRef}
          particleCount={12000}
          toolPulseTimestamp={toolPulseTs}
        />
        <div className="absolute inset-0 pointer-events-none">
          <TelemetryOverlay state={orbState} workers={workers} />
        </div>
      </div>

      {/* Persistent Chat & /inspect Drawer */}
      <div className="flex-1 min-h-0 p-2.5">
        <ChatDrawer
          messages={messages}
          onSendMessage={(txt) => {
            pushMsg("USER", txt);
            if (liveClientRef.current?.isConnected) {
              liveClientRef.current.sendText(txt);
            } else {
              void dispatchToNeon(txt);
            }
          }}
          onInspectCommand={(q) => void runPageInspection(q)}
        />
      </div>
    </div>
  );
}
