/**
 * Generates real, valid RGBA PNG icon files (16x16, 48x48, 128x128) depicting Nolan's
 * amber-gold holographic neural sphere with zero external npm dependencies, and copies
 * AudioWorklet processors into public/worklets/.
 */
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const extRoot = path.resolve(__dirname, "..");
const outIcons = path.join(extRoot, "public", "icons");
const outWorklets = path.join(extRoot, "public", "worklets");
const srcWorklets = path.resolve(extRoot, "..", "..", "packages", "nolan-orb", "public", "worklets");

fs.mkdirSync(outIcons, { recursive: true });
fs.mkdirSync(outWorklets, { recursive: true });

// Copy worklets for extension-origin AudioWorklet.addModule()
for (const file of ["capture-processor.js", "playback-processor.js"]) {
  const src = path.join(srcWorklets, file);
  if (fs.existsSync(src)) {
    fs.copyFileSync(src, path.join(outWorklets, file));
  }
}

// CRC32 table for valid PNG chunks
const crcTable = new Uint32Array(256);
for (let n = 0; n < 256; n++) {
  let c = n;
  for (let k = 0; k < 8; k++) {
    c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
  }
  crcTable[n] = c >>> 0;
}

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    c = crcTable[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function pngChunk(type, data) {
  const typeBuf = Buffer.from(type, "ascii");
  const lenBuf = Buffer.alloc(4);
  lenBuf.writeUInt32BE(data.length, 0);
  const crcBuf = Buffer.alloc(4);
  crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
  return Buffer.concat([lenBuf, typeBuf, data, crcBuf]);
}

function generateOrbPng(size) {
  const stride = size * 4 + 1;
  const raw = Buffer.alloc(stride * size);
  const cx = (size - 1) / 2;
  const cy = (size - 1) / 2;
  const maxR = size * 0.46;

  for (let y = 0; y < size; y++) {
    raw[y * stride] = 0; // PNG filter type 0
    for (let x = 0; x < size; x++) {
      const dx = (x - cx) / maxR;
      const dy = (y - cy) / maxR;
      const d = Math.sqrt(dx * dx + dy * dy);
      const off = y * stride + 1 + x * 4;

      if (d > 1.05) {
        raw[off] = 0;
        raw[off + 1] = 0;
        raw[off + 2] = 0;
        raw[off + 3] = 0;
        continue;
      }

      // Dark carbon backing + incandescent amber core + outer orbital ring
      const core = Math.max(0, 1 - d * 1.45);
      const ring = Math.exp(-Math.pow((d - 0.78) * 9.5, 2));
      const bgAlpha = d <= 1.0 ? 255 : Math.round(Math.max(0, 1 - (d - 1.0) * 20) * 255);

      const r = Math.min(255, Math.round(18 + core * 237 + ring * 235));
      const g = Math.min(255, Math.round(20 + core * 205 + ring * 145));
      const b = Math.min(255, Math.round(28 + core * 140 + ring * 18));

      raw[off] = r;
      raw[off + 1] = g;
      raw[off + 2] = b;
      raw[off + 3] = bgAlpha;
    }
  }

  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;

  const idat = zlib.deflateSync(raw, { level: 9 });
  return Buffer.concat([
    sig,
    pngChunk("IHDR", ihdr),
    pngChunk("IDAT", idat),
    pngChunk("IEND", Buffer.alloc(0)),
  ]);
}

for (const size of [16, 48, 128]) {
  fs.writeFileSync(path.join(outIcons, `icon-${size}.png`), generateOrbPng(size));
}
console.log("Generated Nolan MV3 PNG icons (16, 48, 128) and copied AudioWorklets.");
