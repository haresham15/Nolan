import { AudioBands } from "../types";

/**
 * Pure, testable FFT frequency-band bucketing function.
 * Samples an AnalyserNode's frequency bin array (fftSize = 256 -> 128 bins) into
 * three normalized perceptual bands (uBass 80-250 Hz, uMid 300-1800 Hz, uTreble 1.8-4 kHz)
 * directly into a mutable AudioBands object — ZERO heap allocations, ZERO React re-renders.
 */
export function computeAudioBandsFromSpectrum(
  bins: Uint8Array,
  sampleRate: number,
  out: AudioBands,
  smoothing: number = 0.25
): AudioBands {
  const binCount = bins.length;
  if (binCount === 0 || sampleRate <= 0) {
    out.bass *= 0.85;
    out.mid *= 0.85;
    out.treble *= 0.85;
    out.rms *= 0.85;
    out.transientPeak *= 0.9;
    return out;
  }

  const hzPerBin = sampleRate / (binCount * 2);
  const idx = (hz: number) => Math.max(0, Math.min(binCount - 1, Math.round(hz / hzPerBin)));

  const avgRange = (loHz: number, hiHz: number): number => {
    const a = idx(loHz);
    const b = Math.max(a, idx(hiHz));
    let sum = 0;
    for (let i = a; i <= b; i++) {
      sum += bins[i] / 255;
    }
    return sum / (b - a + 1);
  };

  const rawBass = avgRange(80, 250);
  const rawMid = avgRange(300, 1800);
  const rawTreble = avgRange(1800, 4000);
  const rawRms = rawBass * 0.4 + rawMid * 0.4 + rawTreble * 0.2;

  const alpha = 1 - smoothing;
  out.bass = out.bass * smoothing + rawBass * alpha;
  out.mid = out.mid * smoothing + rawMid * alpha;
  out.treble = out.treble * smoothing + rawTreble * alpha;
  out.rms = out.rms * smoothing + rawRms * alpha;

  const instantPeak = Math.max(rawBass, rawMid, rawTreble);
  out.transientPeak = instantPeak > out.transientPeak ? instantPeak : out.transientPeak * 0.92;
  return out;
}

/**
 * Downsamples arbitrary Float32 mono audio to 16-bit LE PCM @ 16kHz.
 * Exported as a pure utility for deterministic unit tests and fallback paths.
 */
export function downsampleToPcm16k(input: Float32Array, inputSampleRate: number): Int16Array {
  if (input.length === 0 || inputSampleRate <= 0) return new Int16Array(0);
  const ratio = inputSampleRate / 16000;
  const outLen = Math.max(1, Math.floor(input.length / ratio));
  const out = new Int16Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const pos = i * ratio;
    const i0 = Math.floor(pos);
    const i1 = Math.min(input.length - 1, i0 + 1);
    const frac = pos - i0;
    const s = input[i0] + (input[i1] - input[i0]) * frac;
    const c = s < -1 ? -1 : s > 1 ? 1 : s;
    out[i] = c < 0 ? c * 0x8000 : c * 0x7fff;
  }
  return out;
}

/**
 * Decodes raw 16-bit little-endian PCM bytes (from Gemini 3.8 Live 24kHz audio) to Float32Array [-1..1].
 */
export function pcm16BytesToFloat32(pcmBytes: Uint8Array): Float32Array {
  const sampleCount = Math.floor(pcmBytes.byteLength / 2);
  const out = new Float32Array(sampleCount);
  const view = new DataView(pcmBytes.buffer, pcmBytes.byteOffset, sampleCount * 2);
  for (let i = 0; i < sampleCount; i++) {
    out[i] = view.getInt16(i * 2, true) / 32768;
  }
  return out;
}

/**
 * Circular Float32 ring buffer mirror used by unit tests and ScriptProcessor fallback.
 */
export class Float32RingBuffer {
  private readonly buf: Float32Array;
  private readPos = 0;
  private writePos = 0;
  private count = 0;

  constructor(public readonly capacity: number = 24000 * 4) {
    this.buf = new Float32Array(capacity);
  }

  get bufferedSamples(): number {
    return this.count;
  }

  write(samples: Float32Array): void {
    for (let i = 0; i < samples.length; i++) {
      this.buf[this.writePos] = samples[i];
      this.writePos = (this.writePos + 1) % this.capacity;
      if (this.count < this.capacity) {
        this.count++;
      } else {
        this.readPos = (this.readPos + 1) % this.capacity;
      }
    }
  }

  readInto(target: Float32Array): number {
    let read = 0;
    for (let i = 0; i < target.length; i++) {
      if (this.count > 0) {
        target[i] = this.buf[this.readPos];
        this.readPos = (this.readPos + 1) % this.capacity;
        this.count--;
        read++;
      } else {
        target[i] = 0;
      }
    }
    return read;
  }

  flush(): void {
    this.readPos = 0;
    this.writePos = 0;
    this.count = 0;
  }
}
