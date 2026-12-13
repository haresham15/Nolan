import { describe, expect, it, vi } from "vitest";
import {
  computeAudioBandsFromSpectrum,
  downsampleToPcm16k,
  Float32RingBuffer,
  pcm16BytesToFloat32,
} from "../src/audio/fftBridge";
import { GeminiLiveClient } from "../src/audio/geminiLiveClient";
import { createEmptyAudioBands } from "../src/types";

describe("Nolan Audio Pipeline & FFT Shader Bridge", () => {
  it("downsamples 48kHz audio cleanly to 16kHz 16-bit LE PCM", () => {
    const samples48k = new Float32Array(4800); // 100ms @ 48kHz
    for (let i = 0; i < samples48k.length; i++) {
      samples48k[i] = Math.sin((2 * Math.PI * 440 * i) / 48000) * 0.5;
    }
    const pcm16k = downsampleToPcm16k(samples48k, 48000);
    expect(pcm16k.length).toBe(1600); // 100ms @ 16kHz
    expect(pcm16k.some((v) => v > 1000)).toBe(true);
    expect(pcm16k.some((v) => v < -1000)).toBe(true);
  });

  it("maintains contiguous playback in Float32RingBuffer and flushes instantaneously for barge-in", () => {
    const ring = new Float32RingBuffer(1024);
    const chunkA = new Float32Array([0.1, 0.2, 0.3, 0.4]);
    const chunkB = new Float32Array([0.5, 0.6]);
    ring.write(chunkA);
    ring.write(chunkB);
    expect(ring.bufferedSamples).toBe(6);

    const out = new Float32Array(4);
    expect(ring.readInto(out)).toBe(4);
    expect(Array.from(out).map((n) => Number(n.toFixed(1)))).toEqual([0.1, 0.2, 0.3, 0.4]);
    expect(ring.bufferedSamples).toBe(2);

    // Instant barge-in flush
    ring.flush();
    expect(ring.bufferedSamples).toBe(0);
    const silenced = new Float32Array(4);
    expect(ring.readInto(silenced)).toBe(0);
    expect(Array.from(silenced)).toEqual([0, 0, 0, 0]);
  });

  it("converts 24kHz PCM16 bytes to normalized Float32 samples", () => {
    const buf = new ArrayBuffer(4);
    const view = new DataView(buf);
    view.setInt16(0, 16384, true);
    view.setInt16(2, -16384, true);
    const floats = pcm16BytesToFloat32(new Uint8Array(buf));
    expect(floats[0]).toBeCloseTo(0.5, 3);
    expect(floats[1]).toBeCloseTo(-0.5, 3);
  });

  it("buckets bass (80-250Hz), mid (300-1800Hz), and treble (1.8-4kHz) without allocating", () => {
    const bins = new Uint8Array(128);
    // At 24kHz with 128 bins, hzPerBin = 24000 / 256 = 93.75 Hz -> bin 2 = 187.5 Hz (bass)
    bins[2] = 255;
    const out = createEmptyAudioBands();
    const res = computeAudioBandsFromSpectrum(bins, 24000, out, 0);
    expect(res).toBe(out);
    expect(out.bass).toBeGreaterThan(0.3);
    expect(out.treble).toBe(0);
    expect(out.transientPeak).toBeGreaterThan(0.3);
  });

  it("handles GeminiLiveClient barge-in interruption and async dispatch_orchestration tool call", async () => {
    const client = new GeminiLiveClient();
    const onInterrupted = vi.fn();
    const onStateChange = vi.fn();
    const onDispatch = vi.fn(async () => ({ success: true }));

    // Inject callbacks for unit testing server message dispatch without live WSS
    (client as unknown as { callbacks: unknown }).callbacks = {
      onInterrupted,
      onStateChange,
      tools: { onDispatchOrchestration: onDispatch },
    };

    await client.handleServerMessage({
      serverContent: { interrupted: true },
      toolCall: {
        functionCalls: [
          { id: "fc-1", name: "dispatch_orchestration", args: { goal: "Inspect repo & open issues" } },
        ],
      },
    } as never);

    // Allow microtask queue to settle for async tool call
    await new Promise((r) => setTimeout(r, 10));

    expect(onInterrupted).toHaveBeenCalledTimes(1);
    expect(onStateChange).toHaveBeenCalledWith("LISTENING");
    expect(onDispatch).toHaveBeenCalledWith("Inspect repo & open issues", undefined);
  });
});
