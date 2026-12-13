/**
 * AudioWorkletProcessor: Zero-Copy 16kHz 16-bit LE Mono PCM Capture
 * Downsamples browser hardware sampleRate (44.1/48kHz) -> 16000 Hz and transfers
 * 40ms PCM16 ArrayBuffers directly to the main thread for Gemini 3.8 Live WSS streaming.
 */
class NolanCaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.targetRate = 16000;
    this.ratio = sampleRate / this.targetRate;
    this.phase = 0;
    this.frameTarget = 640; // 40ms @ 16kHz = 640 int16 samples (1280 bytes)
    this.outBuffer = new Int16Array(this.frameTarget);
    this.outIndex = 0;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0] || input[0].length === 0) return true;
    const channel = input[0];
    const len = channel.length;

    while (this.phase < len) {
      const idx = Math.floor(this.phase);
      const frac = this.phase - idx;
      const s0 = channel[idx];
      const s1 = idx + 1 < len ? channel[idx + 1] : s0;
      const sample = s0 + (s1 - s0) * frac;
      const clamped = sample < -1 ? -1 : sample > 1 ? 1 : sample;
      this.outBuffer[this.outIndex++] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;

      if (this.outIndex >= this.frameTarget) {
        const transfer = this.outBuffer.buffer;
        this.port.postMessage(transfer, [transfer]);
        this.outBuffer = new Int16Array(this.frameTarget);
        this.outIndex = 0;
      }
      this.phase += this.ratio;
    }
    this.phase -= len;
    return true;
  }
}

registerProcessor("nolan-capture-processor", NolanCaptureProcessor);
