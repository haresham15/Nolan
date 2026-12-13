import { GoogleGenAI, Modality, Type, type FunctionDeclaration, type LiveServerMessage } from "@google/genai";
import { NolanVisualState } from "../types";

export const NOLAN_LIVE_MODEL = "gemini-3.8-live";

export interface GeminiLiveToolHandlers {
  onDispatchNolanJob?: (intent: string, domain?: string, priority?: string, context?: string) => Promise<Record<string, unknown>>;
  onGetJobStatus?: (jobId: string) => Promise<Record<string, unknown>>;
  onTriggerProtocol?: (protocolId: string) => Promise<Record<string, unknown>>;
  onDispatchOrchestration?: (goal: string, context?: string) => Promise<Record<string, unknown>>;
  onInspectActivePage?: (query: string) => Promise<Record<string, unknown>>;
  onHighlightElements?: (ids: string[], note?: string) => Promise<Record<string, unknown>>;
  onResolveApproval?: (gateId: string, resolution: "APPROVED" | "DENIED", passkey?: string) => Promise<Record<string, unknown>>;
}

export interface GeminiLiveCallbacks {
  onStateChange?: (state: NolanVisualState) => void;
  onAudioOutput?: (pcm24kBytes: Uint8Array) => void;
  onInterrupted?: () => void;
  onTranscript?: (role: "USER" | "NOLAN", text: string) => void;
  onError?: (err: string) => void;
  onConnected?: (connected: boolean) => void;
  tools?: GeminiLiveToolHandlers;
}

export interface GeminiLiveConnectOptions {
  apiKey: string;
  isEphemeralToken?: boolean;
  systemInstruction?: string;
  /** Default false: prevents untrusted webpage DOM from prompt-injecting HITL self-approval. */
  allowModelVoiceApproval?: boolean;
  callbacks: GeminiLiveCallbacks;
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

function base64ToBytes(b64: string): Uint8Array {
  const binary = atob(b64);
  const out = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    out[i] = binary.charCodeAt(i);
  }
  return out;
}

/**
 * Full-Duplex Gemini 3.8 Live Client (@google/genai)
 * - Fast Path (<400ms): Direct audio conversation + native barge-in
 * - Deep Path: NON_BLOCKING `dispatch_orchestration` & `inspect_active_page` function calls
 * - Supports both BYOK GEMINI_API_KEY and single-use daemon ephemeral tokens (`v1alpha`)
 */
export class GeminiLiveClient {
  private session: Awaited<ReturnType<GoogleGenAI["live"]["connect"]>> | null = null;
  private callbacks: GeminiLiveCallbacks | null = null;
  private connected = false;

  get isConnected(): boolean {
    return this.connected;
  }

  async connect(opts: GeminiLiveConnectOptions): Promise<void> {
    this.callbacks = opts.callbacks;
    const ai = new GoogleGenAI({
      apiKey: opts.apiKey,
      ...(opts.isEphemeralToken ? { apiVersion: "v1alpha" } : {}),
    });

    const systemText =
      opts.systemInstruction ||
      "You are Nolan, an intelligent, composed AI holographic assistant with crisp British precision. " +
        "Keep spoken answers concise and immediately actionable. " +
        "For quick conversational Q&A, respond directly. " +
        "For multi-step coding, GitHub, calendar, or cross-tool background workflows, call dispatch_nolan_job so work runs asynchronously without blocking speech. " +
        "Use get_job_status to inspect background tasks and trigger_protocol for macro scenes. " +
        "When the user asks about the webpage they are viewing, call inspect_active_page. " +
        "If the user verbally says 'Confirm' or 'Deny' for a pending action, call resolve_approval immediately.";

    const declarations: FunctionDeclaration[] = [
      {
        name: "dispatch_nolan_job",
        description:
          "Dispatch a multi-step engineering, browser, research, or workspace task asynchronously to the N.O.L.A.N. daemon without blocking voice conversation.",
        parameters: {
          type: Type.OBJECT,
          properties: {
            intent: { type: Type.STRING, description: "Clear natural-language goal to execute." },
            domain: { type: Type.STRING, description: "dev, browser, intel, ops, media, or general." },
            priority: { type: Type.STRING, description: "normal or urgent." },
            context: { type: Type.STRING, description: "Optional current page or workspace context." },
          },
          required: ["intent"],
        },
      },
      {
        name: "get_job_status",
        description: "Query the live status and summary of an async N.O.L.A.N. background job.",
        parameters: {
          type: Type.OBJECT,
          properties: {
            job_id: { type: Type.STRING, description: "Job identifier returned by dispatch_nolan_job." },
          },
          required: ["job_id"],
        },
      },
      {
        name: "trigger_protocol",
        description: "Trigger a named macro protocol (e.g. MORNING_BOOT, DEEP_CODE, NIGHT_WIND_DOWN).",
        parameters: {
          type: Type.OBJECT,
          properties: {
            protocol_id: { type: Type.STRING },
          },
          required: ["protocol_id"],
        },
      },
      {
        name: "dispatch_orchestration",
        description:
          "Hand off a complex multi-step engineering, browser, research, or ops workflow to the Neon Orchestrator & Hydrogen worker fleet.",
        parameters: {
          type: Type.OBJECT,
          properties: {
            goal: { type: Type.STRING, description: "Clear statement of the multi-step goal." },
            context: { type: Type.STRING, description: "Optional current page or workspace context." },
          },
          required: ["goal"],
        },
      },
      {
        name: "inspect_active_page",
        description:
          "Capture the active Dia browser tab's pruned DOM and screenshot to analyze tables, pricing, code, or UI elements.",
        parameters: {
          type: Type.OBJECT,
          properties: {
            query: { type: Type.STRING, description: "What to inspect or extract on the active page." },
          },
          required: ["query"],
        },
      },
      {
        name: "highlight_page_elements",
        description: "Highlight specific data-nolan-id elements on the active Dia browser tab with amber bounding boxes.",
        parameters: {
          type: Type.OBJECT,
          properties: {
            ids: { type: Type.ARRAY, items: { type: Type.STRING } },
            note: { type: Type.STRING },
          },
          required: ["ids"],
        },
      },
      // Only expose resolve_approval when explicitly enabled (out-of-band UI confirmation is default to prevent DOM prompt-injection)
      ...(opts.allowModelVoiceApproval
        ? [
            {
              name: "resolve_approval",
              description: "Confirm or deny a paused Neon/Hydrogen HITL approval gate when explicitly authorized by spoken passkey.",
              parameters: {
                type: Type.OBJECT,
                properties: {
                  gateId: { type: Type.STRING },
                  resolution: { type: Type.STRING, description: "APPROVED or DENIED" },
                  passkey: { type: Type.STRING },
                },
                required: ["gateId", "resolution", "passkey"],
              },
            },
          ]
        : []),
    ];

    this.session = await ai.live.connect({
      model: NOLAN_LIVE_MODEL,
      config: {
        responseModalities: [Modality.AUDIO],
        inputAudioTranscription: {},
        outputAudioTranscription: {},
        systemInstruction: { parts: [{ text: systemText }] },
        tools: [{ functionDeclarations: declarations }],
      },
      callbacks: {
        onopen: () => {
          this.connected = true;
          this.callbacks?.onConnected?.(true);
          this.callbacks?.onStateChange?.("LISTENING");
        },
        onmessage: (msg: LiveServerMessage) => {
          void this.handleServerMessage(msg);
        },
        onerror: (err: ErrorEvent) => {
          this.callbacks?.onError?.(err.message || "Gemini Live WebSocket error");
        },
        onclose: () => {
          this.connected = false;
          this.callbacks?.onConnected?.(false);
          this.callbacks?.onStateChange?.("IDLE");
        },
      },
    });
  }

  /** Streams a 16kHz 16-bit LE PCM microphone chunk into the live session. */
  sendAudioChunk(pcm16kBuffer: ArrayBuffer): void {
    if (!this.session || !this.connected) return;
    const b64 = bytesToBase64(new Uint8Array(pcm16kBuffer));
    this.session.sendRealtimeInput({
      audio: { data: b64, mimeType: "audio/pcm;rate=16000" },
    });
  }

  /** Injects a typed text message or page-inspection context turn directly into the active session. */
  sendText(text: string): void {
    if (!this.session || !this.connected || !text.trim()) return;
    this.session.sendRealtimeInput({ text: text.trim() });
  }

  /** Injects a background job narration summary so Gemini Live speaks the outcome asynchronously. */
  injectJobNarration(jobId: string, status: string, narration: string): void {
    if (!this.session || !this.connected || !narration.trim()) return;
    this.session.sendRealtimeInput({
      text: `[SYSTEM BACKGROUND JOB UPDATE ${jobId} (${status}) — briefly narrate this outcome to the user]: ${narration.trim()}`,
    });
  }

  /** Streams a throttled differential screen frame (1 fps) when explicitly armed by user privacy toggle. */
  sendScreenFrame(base64Data: string, mimeType = "image/png"): void {
    if (!this.session || !this.connected || !base64Data) return;
    this.session.sendRealtimeInput({
      video: { data: base64Data, mimeType },
    });
  }

  /** Handles incoming Gemini Live messages: processes ALL parts + barge-in + async tool calls. */
  async handleServerMessage(msg: LiveServerMessage): Promise<void> {
    const content = msg.serverContent;
    if (content) {
      // 1. Native Barge-In: cut audio immediately and return orb to LISTENING
      if (content.interrupted) {
        this.callbacks?.onInterrupted?.();
        this.callbacks?.onStateChange?.("LISTENING");
      }

      // 2. Process ALL parts in modelTurn (never skip sibling parts)
      if (content.modelTurn?.parts) {
        let emittedAudio = false;
        for (const part of content.modelTurn.parts) {
          if (part.inlineData?.data) {
            emittedAudio = true;
            this.callbacks?.onAudioOutput?.(base64ToBytes(part.inlineData.data));
          }
          if (part.text) {
            this.callbacks?.onTranscript?.("NOLAN", part.text);
          }
        }
        if (emittedAudio) {
          this.callbacks?.onStateChange?.("SPEAKING");
        }
      }

      if (content.inputTranscription?.text) {
        this.callbacks?.onTranscript?.("USER", content.inputTranscription.text);
      }
      if (content.outputTranscription?.text) {
        this.callbacks?.onTranscript?.("NOLAN", content.outputTranscription.text);
      }
      if (content.turnComplete) {
        this.callbacks?.onStateChange?.("LISTENING");
      }
    }

    // 3. Non-blocking async function call handling
    if (msg.toolCall?.functionCalls && msg.toolCall.functionCalls.length > 0) {
      const tools = this.callbacks?.tools;
      for (const fc of msg.toolCall.functionCalls) {
        const name = fc.name || "";
        const args = (fc.args || {}) as Record<string, unknown>;
        void (async () => {
          let result: Record<string, unknown> = { ok: false, error: `No handler registered for ${name}` };
          try {
            if (name === "dispatch_nolan_job" && tools?.onDispatchNolanJob) {
              this.callbacks?.onStateChange?.("DISPATCHED_LOCAL");
              result = await tools.onDispatchNolanJob(
                String(args.intent || args.goal || ""),
                args.domain ? String(args.domain) : undefined,
                args.priority ? String(args.priority) : undefined,
                args.context ? String(args.context) : undefined
              );
            } else if (name === "get_job_status" && tools?.onGetJobStatus) {
              result = await tools.onGetJobStatus(String(args.job_id || ""));
            } else if (name === "trigger_protocol" && tools?.onTriggerProtocol) {
              this.callbacks?.onStateChange?.("THINKING");
              result = await tools.onTriggerProtocol(String(args.protocol_id || ""));
            } else if (name === "dispatch_orchestration" && tools?.onDispatchOrchestration) {
              this.callbacks?.onStateChange?.("THINKING");
              result = await tools.onDispatchOrchestration(String(args.goal || ""), args.context ? String(args.context) : undefined);
            } else if (name === "inspect_active_page" && tools?.onInspectActivePage) {
              this.callbacks?.onStateChange?.("INSPECTING_PAGE");
              result = await tools.onInspectActivePage(String(args.query || "Inspect this page"));
            } else if (name === "highlight_page_elements" && tools?.onHighlightElements) {
              const ids = Array.isArray(args.ids) ? args.ids.map(String) : [];
              result = await tools.onHighlightElements(ids, args.note ? String(args.note) : undefined);
            } else if (name === "resolve_approval" && tools?.onResolveApproval) {
              const resStr = String(args.resolution || "DENIED").toUpperCase() === "APPROVED" ? "APPROVED" : "DENIED";
              result = await tools.onResolveApproval(
                String(args.gateId || ""),
                resStr,
                args.passkey ? String(args.passkey) : undefined
              );
            }
          } catch (err) {
            result = { ok: false, error: String(err) };
          }
          if (this.session && this.connected) {
            this.session.sendToolResponse({
              functionResponses: [{ id: fc.id, name, response: result }],
            });
          }
        })();
      }
    }
  }

  disconnect(): void {
    this.connected = false;
    try {
      this.session?.close();
    } catch {
      // ignore close errors
    }
    this.session = null;
    this.callbacks?.onConnected?.(false);
    this.callbacks?.onStateChange?.("IDLE");
  }
}
