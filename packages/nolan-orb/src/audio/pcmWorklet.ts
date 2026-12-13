import { AudioBands } from "../types";
import { computeAudioBandsFromSpectrum, pcm16BytesToFloat32 } from "./fftBridge";

export interface PcmAudioEngineOptions {
  captureWorkletUrl?: string;
  playbackWorkletUrl?: string;
  onPcm16kChunk?: (chunk: ArrayBuffer) => void;
}

/**
 * Manages full-duplex Web Audio pipelines:
 * - Capture: Mic -> AnalyserNode (fftSize=256) + AudioWorkletNode (16kHz PCM16)
 * - Playback: 24kHz Ring-Buffer AudioWorkletNode -> AnalyserNode (fftSize=256) -> destination
 * Exposes zero-allocation `sampleBands(out, mode)` for R3F useFrame() at 60-120 FPS.
 */
export class NolanAudioEngine {
  private captureCtx: AudioContext | null = null;
  private playbackCtx: AudioContext | null = null;
  private micStream: MediaStream | null = null;
  private captureNode: AudioWorkletNode | null = null;
  private playbackNode: AudioWorkletNode | null = null;
  private micAnalyser: AnalyserNode | null = null;
  private playAnalyser: AnalyserNode | null = null;
  private micSpectrum = new Uint8Array(128);
  private playSpectrum = new Uint8Array(128);
  private readonly options: PcmAudioEngineOptions;

  constructor(options: PcmAudioEngineOptions = {}) {
    this.options = options;
  }

  async start(): Promise<void> {
    if (this.captureCtx || this.playbackCtx) return;

    const captureUrl = this.options.captureWorkletUrl || "/worklets/capture-processor.js";
    const playbackUrl = this.options.playbackWorkletUrl || "/worklets/playback-processor.js";

    try {
      // 1. Acquire microphone FIRST so permission denial never leaks AudioContexts
      this.micStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });

      // 2. Playback context locked to 24kHz (native Gemini 3.8 Live audio output rate)
      this.playbackCtx = new AudioContext({ sampleRate: 24000 });
      await this.playbackCtx.audioWorklet.addModule(playbackUrl);
      this.playbackNode = new AudioWorkletNode(this.playbackCtx, "nolan-playback-processor");
      this.playAnalyser = this.playbackCtx.createAnalyser();
      this.playAnalyser.fftSize = 256;
      this.playAnalyser.smoothingTimeConstant = 0.65;
      this.playSpectrum = new Uint8Array(this.playAnalyser.frequencyBinCount);

      this.playbackNode.connect(this.playAnalyser);
      this.playAnalyser.connect(this.playbackCtx.destination);

      // 3. Capture context with echo cancellation + noise suppression for clean barge-in
      this.captureCtx = new AudioContext();
      await this.captureCtx.audioWorklet.addModule(captureUrl);
      const source = this.captureCtx.createMediaStreamSource(this.micStream);

      this.micAnalyser = this.captureCtx.createAnalyser();
      this.micAnalyser.fftSize = 256;
      this.micAnalyser.smoothingTimeConstant = 0.65;
      this.micSpectrum = new Uint8Array(this.micAnalyser.frequencyBinCount);

      this.captureNode = new AudioWorkletNode(this.captureCtx, "nolan-capture-processor");
      this.captureNode.port.onmessage = (ev: MessageEvent) => {
        if (ev.data instanceof ArrayBuffer && this.options.onPcm16kChunk) {
          this.options.onPcm16kChunk(ev.data);
        }
      };

      source.connect(this.micAnalyser);
      source.connect(this.captureNode);
    } catch (err) {
      await this.stop();
      throw err;
    }
  }

  /** Enqueues 24kHz PCM16 audio received from Gemini 3.8 Live into the ring-buffer worklet. */
  enqueuePcm24k(pcmBytes: Uint8Array): void {
    if (!this.playbackNode || pcmBytes.byteLength === 0) return;
    if (this.playbackCtx && this.playbackCtx.state === "suspended") {
      void this.playbackCtx.resume();
    }
    const floats = pcm16BytesToFloat32(pcmBytes);
    this.playbackNode.port.postMessage({ type: "PCM", samples: floats }, [floats.buffer]);
  }

  /** Instant native barge-in flush (<3ms silence). */
  flushPlayback(): void {
    if (!this.playbackNode) return;
    this.playbackNode.port.postMessage({ type: "FLUSH" });
  }

  /** Zero-allocation FFT band sampler invoked inside R3F useFrame(). */
  sampleBands(out: AudioBands, prefer: "playback" | "mic" = "playback"): AudioBands {
    const analyser = prefer === "playback" ? this.playAnalyser : this.micAnalyser;
    const ctx = prefer === "playback" ? this.playbackCtx : this.captureCtx;
    const spectrum = prefer === "playback" ? this.playSpectrum : this.micSpectrum;

    if (!analyser || !ctx) {
      out.bass *= 0.88;
      out.mid *= 0.88;
      out.treble *= 0.88;
      out.rms *= 0.88;
      out.transientPeak *= 0.92;
      return out;
    }

    analyser.getByteFrequencyData(spectrum);
    return computeAudioBandsFromSpectrum(spectrum, ctx.sampleRate, out);
  }

  async stop(): Promise<void> {
    this.flushPlayback();
    this.captureNode?.disconnect();
    this.playbackNode?.disconnect();
    this.micAnalyser?.disconnect();
    this.playAnalyser?.disconnect();
    this.micStream?.getTracks().forEach((t) => t.stop());
    if (this.captureCtx) await this.captureCtx.close().catch(() => {});
    if (this.playbackCtx) await this.playbackCtx.close().catch(() => {});
    this.captureCtx = null;
    this.playbackCtx = null;
    this.micStream = null;
    this.captureNode = null;
    this.playbackNode = null;
    this.micAnalyser = null;
    this.playAnalyser = null;
  }
}
