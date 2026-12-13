/**
 * AudioWorkletProcessor: Zero-Pop 24kHz Circular Ring-Buffer Playback + <3ms Barge-In FLUSH
 * Receives Float32Array chunks decoded from Gemini 3.8 Live 24kHz PCM16 output and plays them
 * contiguously without scheduling cracks. Instantaneously silences on `{ type: "FLUSH" }`.
 */
class NolanPlaybackProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.capacity = 24000 * 6; // 6 seconds ring buffer @ 24kHz
    this.ring = new Float32Array(this.capacity);
    this.readPos = 0;
    this.writePos = 0;
    this.buffered = 0;

    this.port.onmessage = (event) => {
      const msg = event.data;
      if (msg && msg.type === "FLUSH") {
        this.readPos = 0;
        this.writePos = 0;
        this.buffered = 0;
        return;
      }
      if (msg && msg.type === "PCM" && msg.samples instanceof Float32Array) {
        const src = msg.samples;
        for (let i = 0; i < src.length; i++) {
          this.ring[this.writePos] = src[i];
          this.writePos = (this.writePos + 1) % this.capacity;
          if (this.buffered < this.capacity) {
            this.buffered++;
          } else {
            this.readPos = (this.readPos + 1) % this.capacity;
          }
        }
      }
    };
  }

  process(_inputs, outputs) {
    const out = outputs[0]?.[0];
    if (!out) return true;

    for (let i = 0; i < out.length; i++) {
      if (this.buffered > 0) {
        out[i] = this.ring[this.readPos];
        this.readPos = (this.readPos + 1) % this.capacity;
        this.buffered--;
      } else {
        out[i] = 0.0;
      }
    }
    return true;
  }
}

registerProcessor("nolan-playback-processor", NolanPlaybackProcessor);
