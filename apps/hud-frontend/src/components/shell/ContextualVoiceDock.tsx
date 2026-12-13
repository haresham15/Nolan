"use client";

import React, { useEffect, useRef, useState, useCallback } from "react";
import { useJarvisHudStore } from "@/store/hudStore";
import { Mic, MicOff, Sparkles, ChevronDown, ChevronUp, Volume2, AlertCircle } from "lucide-react";

export function ContextualVoiceDock() {
  const {
    voiceState,
    setVoiceState,
    sttEngine,
    switchSttEngine,
    setActiveRoute,
    orbMood,
    sendCommand,
  } = useJarvisHudStore();

  const [expanded, setExpanded] = useState(false);
  const [transcriptPreview, setTranscriptPreview] = useState("");
  const [micError, setMicError] = useState<string | null>(null);
  const [isListening, setIsListening] = useState(false);
  const [voiceRoute, setVoiceRoute] = useState<"LOCAL" | "GEMINI_WEB">("LOCAL");

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const animFrameRef = useRef<number | null>(null);
  const recognitionRef = useRef<any>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const accumulatedTextRef = useRef<string>("");

  // Auto-expand dock when voice is active
  useEffect(() => {
    if (voiceState !== "idle") {
      setExpanded(true);
    }
  }, [voiceState]);

  // Audio Spectrogram Canvas rendering loop
  useEffect(() => {
    if (!expanded) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let phase = 0;
    const dataArray = new Uint8Array(64);

    const render = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const isVoiceActive = voiceState === "listening" || voiceState === "speaking";
      const bars = 28;
      const barWidth = 4;
      const gap = 3;
      const totalWidth = bars * (barWidth + gap);
      const startX = (canvas.width - totalWidth) / 2;

      // Extract real audio frequency if mic is active
      let liveVolumes: number[] = [];
      if (analyserRef.current && isListening) {
        analyserRef.current.getByteFrequencyData(dataArray);
        const step = Math.floor(dataArray.length / bars) || 1;
        for (let i = 0; i < bars; i++) {
          const val = dataArray[i * step] || 0;
          // Map 0-255 to 4-34px
          liveVolumes.push(Math.max(4, (val / 255) * 32));
        }
      }

      for (let i = 0; i < bars; i++) {
        let height = 4;
        if (liveVolumes.length > 0) {
          height = liveVolumes[i];
        } else if (isVoiceActive) {
          height = Math.sin(phase + i * 0.35) * 12 + 14;
        } else if (voiceState === "thinking") {
          height = Math.sin(phase * 1.5 + i * 0.25) * 6 + 8;
        }

        // Gradient from Arc Cyan to Cobalt
        const grad = ctx.createLinearGradient(0, canvas.height, 0, 0);
        if (isVoiceActive) {
          grad.addColorStop(0, "#2563EB");
          grad.addColorStop(1, "#00E5FF");
        } else if (voiceState === "thinking") {
          grad.addColorStop(0, "#D97706");
          grad.addColorStop(1, "#FBBF24");
        } else {
          grad.addColorStop(0, "rgba(255, 255, 255, 0.08)");
          grad.addColorStop(1, "rgba(255, 255, 255, 0.2)");
        }

        ctx.fillStyle = grad;
        const x = startX + i * (barWidth + gap);
        const y = (canvas.height - height) / 2;
        ctx.fillRect(x, y, barWidth, height);
      }

      phase += 0.12;
      animFrameRef.current = requestAnimationFrame(render);
    };

    render();
    return () => {
      if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
    };
  }, [expanded, voiceState, isListening]);

  // Clean speech synthesis helper to talk back out loud
  const speakResponse = useCallback((text: string) => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.rate = 1.05;
      utterance.pitch = 1.0;

      // Prefer a natural English voice if available
      const voices = window.speechSynthesis.getVoices();
      const preferred = voices.find(
        (v) =>
          v.lang.startsWith("en") &&
          (v.name.includes("Natural") || v.name.includes("Google") || v.name.includes("George") || v.name.includes("David"))
      );
      if (preferred) utterance.voice = preferred;

      utterance.onstart = () => setVoiceState("speaking");
      utterance.onend = () => setVoiceState("idle");
      utterance.onerror = () => setVoiceState("idle");

      window.speechSynthesis.speak(utterance);
    } catch (e) {
      console.warn("Speech synthesis error:", e);
      setVoiceState("idle");
    }
  }, [setVoiceState]);

  // Dispatches recognized speech to the command engine or Commercial Gemini Web
  const handleFinalSpeech = useCallback(
    async (rawText: string) => {
      if (!rawText.trim()) {
        setVoiceState("idle");
        setTranscriptPreview("");
        return;
      }

      // Instant Barge-In: kill any existing speech output immediately
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }

      setVoiceState("thinking");

      // COMMERCIAL GEMINI WEB ROUTE ($0 API, Google Account Sync)
      if (voiceRoute === "GEMINI_WEB") {
        setTranscriptPreview(`Consulting Commercial Gemini: "${rawText}"...`);
        try {
          const res = await fetch("http://127.0.0.1:8420/api/v1/voice/gemini_web/send", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ prompt: rawText }),
          });
          const data = await res.json();

          if (data.requires_auth) {
            setMicError("Google Sign-In required on gemini.google.com");
            setVoiceState("idle");
            speakResponse("Please sign in to Google in the open Gemini window.");
            return;
          }

          if (data.success && data.text) {
            const replyText = data.text;
            useJarvisHudStore.getState().addMessage({
              id: String(Date.now()),
              sender: "USER",
              text: rawText,
              timestamp: new Date().toLocaleTimeString(),
            });
            useJarvisHudStore.getState().addMessage({
              id: String(Date.now() + 1),
              sender: "NOLAN",
              text: replyText,
              modelBadge: "Gemini Web (Commercial)",
              timestamp: new Date().toLocaleTimeString(),
            });

            setTranscriptPreview(`Gemini: "${replyText.slice(0, 100)}..."`);
            speakResponse(replyText);
          } else {
            setMicError(data.error || "No response received from Gemini Web.");
            setVoiceState("idle");
          }
        } catch (err: any) {
          setMicError("Failed to reach Gemini Web bridge on :8420.");
          setVoiceState("idle");
        }
        return;
      }

      // LOCAL HYDROGEN ROUTE (Local DAG, IoT, Workspaces)
      setTranscriptPreview(`Applying Wispr context: "${rawText}"...`);

      let processedText = rawText;
      try {
        const autoEditRes = await fetch("http://127.0.0.1:8420/api/v1/voice/auto_edit", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: rawText }),
        });
        if (autoEditRes.ok) {
          const autoData = await autoEditRes.json();
          processedText = autoData.clean_text || rawText;
        }
      } catch (err) {
        console.warn("Auto-edit fallback:", err);
      }

      setTranscriptPreview(`Dispatching: "${processedText}"`);
      await sendCommand(processedText, "VOICE");

      // Voice back confirmation
      speakResponse(`Executing: ${processedText}`);

      setTimeout(() => {
        setVoiceState("idle");
        setTranscriptPreview("");
      }, 2500);
    },
    [sendCommand, setVoiceState, speakResponse, voiceRoute]
  );

  // Stop active microphone & speech recognition
  const stopListening = useCallback(() => {
    setIsListening(false);

    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch (e) {}
      recognitionRef.current = null;
    }

    if (mediaRecorderRef.current && mediaRecorderRef.current.state === "recording") {
      try {
        mediaRecorderRef.current.stop();
      } catch (e) {}
    }

    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }

    if (audioContextRef.current && audioContextRef.current.state !== "closed") {
      try {
        audioContextRef.current.close();
      } catch (e) {}
      audioContextRef.current = null;
    }

    const captured = accumulatedTextRef.current.trim();
    if (captured) {
      handleFinalSpeech(captured);
    } else {
      setVoiceState("idle");
      setTranscriptPreview("");
    }
  }, [handleFinalSpeech, setVoiceState]);

  // Start real microphone capture and speech recognition
  const startListening = async () => {
    // Instant Barge-In: interrupt any active voice response immediately
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setMicError(null);
    accumulatedTextRef.current = "";
    setTranscriptPreview(
      voiceRoute === "GEMINI_WEB"
        ? "Consulting Gemini Web... Ask anything."
        : "Listening... Speak your command."
    );
    setVoiceState("listening");
    setIsListening(true);
    setExpanded(true);

    try {
      // 1. Request real microphone stream
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;

      // 2. Set up Web Audio API Analyser for real audio spectrogram visualization
      const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext;
      if (AudioContextClass) {
        const audioCtx = new AudioContextClass();
        audioContextRef.current = audioCtx;
        const analyser = audioCtx.createAnalyser();
        analyser.fftSize = 64;
        analyserRef.current = analyser;

        const source = audioCtx.createMediaStreamSource(stream);
        source.connect(analyser);
      }

      // 3. Set up Speech Recognition (Native Web Speech API)
      const SpeechRecognitionClass =
        (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

      if (SpeechRecognitionClass) {
        const recognition = new SpeechRecognitionClass();
        recognitionRef.current = recognition;
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = "en-US";

        recognition.onresult = (event: any) => {
          let interimTranscript = "";
          let finalTranscript = "";

          for (let i = event.resultIndex; i < event.results.length; ++i) {
            const transcript = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
              finalTranscript += transcript + " ";
            } else {
              interimTranscript += transcript;
            }
          }

          if (finalTranscript) {
            accumulatedTextRef.current += finalTranscript;
          }

          const liveText = (accumulatedTextRef.current + " " + interimTranscript).trim();
          if (liveText) {
            setTranscriptPreview(`"${liveText}"`);
          }
        };

        recognition.onerror = (event: any) => {
          console.warn("Speech recognition error:", event.error);
          if (event.error !== "no-speech") {
            setMicError(`Voice error: ${event.error}`);
          }
        };

        recognition.onend = () => {
          // If stopped intentionally, stopListening handles dispatch
          if (isListening && accumulatedTextRef.current) {
            stopListening();
          }
        };

        recognition.start();
      } else {
        // Fallback: MediaRecorder stream sent to daemon STT endpoint
        audioChunksRef.current = [];
        const recorder = new MediaRecorder(stream);
        mediaRecorderRef.current = recorder;

        recorder.ondataavailable = (e) => {
          if (e.data.size > 0) audioChunksRef.current.push(e.data);
        };

        recorder.onstop = async () => {
          const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
          const reader = new FileReader();
          reader.readAsDataURL(blob);
          reader.onloadend = async () => {
            const base64Audio = (reader.result as string).split(",")[1];
            try {
              const res = await fetch("http://127.0.0.1:8420/api/v1/voice/transcribe", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ audio_b64: base64Audio }),
              });
              if (res.ok) {
                const data = await res.json();
                handleFinalSpeech(data.text || "");
              }
            } catch (err) {
              setMicError("Speech transcription failed on daemon.");
            }
          };
        };

        recorder.start(500);
      }
    } catch (err: any) {
      console.error("Microphone access error:", err);
      setIsListening(false);
      setVoiceState("idle");
      setMicError(
        err.name === "NotAllowedError"
          ? "Microphone access denied. Please allow microphone permissions in Edge/Chrome."
          : "Microphone hardware not found or busy."
      );
    }
  };

  const toggleMic = () => {
    if (isListening) {
      stopListening();
    } else {
      startListening();
    }
  };

  return (
    <div className="fixed bottom-4 right-4 z-40 select-none">
      {/* Expanded Voice Capsule */}
      {expanded ? (
        <div className="p-4 w-88 space-y-3 bg-[#0D1117]/95 backdrop-blur-2xl rounded-xl border border-white/10 shadow-2xl animate-in fade-in slide-in-from-bottom-2 duration-150">
          <div className="flex items-center justify-between border-b border-white/10 pb-2">
            <div className="flex items-center gap-2">
              <span
                className={`w-2 h-2 rounded-full ${
                  isListening
                    ? "bg-[#00E5FF] shadow-[0_0_8px_#00E5FF] animate-ping"
                    : voiceState === "thinking"
                    ? "bg-amber-400 shadow-[0_0_8px_#FBBF24] animate-pulse"
                    : voiceState === "speaking"
                    ? "bg-emerald-400 shadow-[0_0_8px_#34D399]"
                    : "bg-neutral-500"
                }`}
              />
              <span className="font-sans text-xs font-semibold text-neutral-200">
                Voice • {isListening ? "Listening" : voiceState}
              </span>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() =>
                  switchSttEngine(sttEngine === "WISPR_FLOW" ? "FASTER_WHISPER" : "WISPR_FLOW")
                }
                className="text-[10px] font-mono px-2 py-0.5 rounded bg-white/5 border border-white/10 text-neutral-300 hover:text-white transition-colors"
                title="Toggle Speech Engine"
              >
                {sttEngine === "WISPR_FLOW" ? "Wispr" : "Whisper"}
              </button>

              <button
                type="button"
                onClick={() => {
                  if (isListening) stopListening();
                  setExpanded(false);
                }}
                className="p-1 rounded text-neutral-400 hover:text-white cursor-pointer"
                title="Minimize Voice Dock"
              >
                <ChevronDown className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {/* Dual Voice Route Selector: LOCAL vs GEMINI WEB */}
          <div className="flex items-center gap-1.5 p-1 rounded-lg bg-black/40 border border-white/5">
            <button
              type="button"
              onClick={() => setVoiceRoute("LOCAL")}
              className={`flex-1 py-1 rounded text-[10px] font-sans font-medium transition-all cursor-pointer ${
                voiceRoute === "LOCAL"
                  ? "bg-jarvis-cyan/20 border border-jarvis-cyan/50 text-jarvis-cyan shadow-sm"
                  : "text-neutral-400 hover:text-neutral-200"
              }`}
            >
              ⚡ Local (Hydrogen)
            </button>
            <button
              type="button"
              onClick={() => setVoiceRoute("GEMINI_WEB")}
              className={`flex-1 py-1 rounded text-[10px] font-sans font-medium transition-all cursor-pointer ${
                voiceRoute === "GEMINI_WEB"
                  ? "bg-purple-500/20 border border-purple-500/50 text-purple-300 shadow-sm"
                  : "text-neutral-400 hover:text-neutral-200"
              }`}
            >
              ✨ Gemini Web ($0)
            </button>
          </div>

          {/* Real-time Spectrogram Canvas reacting to live microphone audio */}
          <div className="p-2 rounded bg-black/40 flex items-center justify-center">
            <canvas ref={canvasRef} width={280} height={36} className="w-full h-9" />
          </div>

          {/* Live Transcript / Error feedback box */}
          {micError ? (
            <div className="space-y-1.5">
              <div className="p-2.5 rounded bg-red-950/60 border border-red-500/40 text-red-300 text-xs flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0 text-red-400" />
                <span>{micError}</span>
              </div>
              {micError.includes("Google Sign-In") && (
                <button
                  type="button"
                  onClick={async () => {
                    await fetch("http://127.0.0.1:8420/api/v1/voice/gemini_web/auth", { method: "POST" });
                  }}
                  className="w-full py-1.5 px-3 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-xs text-amber-200 font-semibold cursor-pointer transition-colors"
                >
                  Sign in to Google Gemini Web
                </button>
              )}
            </div>
          ) : transcriptPreview ? (
            <div className="p-2.5 rounded bg-black/60 border border-white/10 text-xs text-neutral-200">
              <span>{transcriptPreview}</span>
            </div>
          ) : (
            <div className="text-xs text-neutral-400 text-center py-1">
              {isListening ? "Listening..." : "Click to speak"}
            </div>
          )}

          {/* Action Row */}
          <div className="flex items-center justify-between pt-1 gap-2">
            <button
              type="button"
              onClick={() => setActiveRoute("orb")}
              className="text-xs px-2.5 py-1.5 rounded bg-white/5 border border-white/10 text-neutral-300 hover:text-white flex items-center gap-1 cursor-pointer transition-colors"
            >
              <Sparkles className="w-3.5 h-3.5 text-amber-400" />
              <span>Orb</span>
            </button>

            <button
              type="button"
              onClick={toggleMic}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-sans font-medium flex items-center gap-1.5 cursor-pointer transition-colors ${
                isListening
                  ? "bg-red-500/20 border border-red-500/50 text-red-200"
                  : "bg-[#00E5FF] hover:bg-[#00E5FF]/90 text-neutral-950 font-semibold"
              }`}
            >
              {isListening ? (
                <>
                  <MicOff className="w-3.5 h-3.5" />
                  <span>Done</span>
                </>
              ) : (
                <>
                  <Mic className="w-3.5 h-3.5" />
                  <span>Push to talk</span>
                </>
              )}
            </button>
          </div>
        </div>
      ) : (
        /* Anchored Voice Capsule */
        <button
          type="button"
          onClick={() => {
            setExpanded(true);
            startListening();
          }}
          className="px-3.5 py-2 rounded-full bg-[#0D1117] border border-white/10 hover:border-white/20 flex items-center gap-2 text-xs font-sans text-neutral-200 shadow-lg transition-all cursor-pointer group"
          title="Click to talk to Nolan"
        >
          <span
            className={`w-2 h-2 rounded-full ${
              isListening
                ? "bg-[#00E5FF] animate-ping"
                : voiceState === "thinking"
                ? "bg-amber-400 animate-pulse"
                : voiceState === "speaking"
                ? "bg-emerald-400"
                : "bg-emerald-400"
            }`}
          />
          <Mic className="w-3.5 h-3.5 text-neutral-300 group-hover:text-white transition-colors" />
          <span className="font-medium text-xs">Voice</span>
          <ChevronUp className="w-3 h-3 text-neutral-400" />
        </button>
      )}
    </div>
  );
}
