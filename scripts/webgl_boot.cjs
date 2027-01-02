// Only the disposable, full WebGL project uses this encoding. No resampling,
// palette reduction, gamma conversion, or change to the source art.
const fs = require("node:fs");
const vm = require("node:vm");
const zlib = require("node:zlib");

function opaquePixels(png) {
  if (!png.subarray(0, 8).equals(Buffer.from("89504e470d0a1a0a", "hex"))) return null;
  const w = png.readUInt32BE(16), h = png.readUInt32BE(20);
  if (w !== 1920 || h !== 1080 || !png.subarray(24, 29).equals(Buffer.from([8, 6, 0, 0, 0]))) return null;
  const data = [];
  for (let pos = 8; pos < png.length;) {
    const len = png.readUInt32BE(pos), tag = png.toString("ascii", pos + 4, pos + 8);
    if (pos + 12 + len > png.length) throw Error("Truncated splash PNG");
    if (tag === "IDAT") data.push(png.subarray(pos + 8, pos + 8 + len));
    else if (tag !== "IHDR" && tag !== "IEND") return null;
    pos += len + 12;
  }
  const length = (4 * w + 1) * h;
  const raw = zlib.inflateSync(Buffer.concat(data), {maxOutputLength: length});
  if (raw.length !== length) throw Error("Unexpected splash dimensions");
  const pixels = Buffer.alloc(w * h * 4);
  for (let y = 0, p = 0, i = 0; y < h; y++) {
    const filter = raw[p++];
    if (filter > 4) throw Error("Unknown PNG filter");
    for (let x = 0; x < 4 * w; x++, p++, i++) {
      const a = x >= 4 ? pixels[i - 4] : 0;
      const b = y ? pixels[i - w * 4] : 0;
      const c = x >= 4 && y ? pixels[i - w * 4 - 4] : 0;
      let prediction = 0;
      if (filter === 1) prediction = a;
      if (filter === 2) prediction = b;
      if (filter === 3) prediction = (a + b) >> 1;
      if (filter === 4) {
        const da = Math.abs(b - c), db = Math.abs(a - c), dc = Math.abs(a + b - c * 2);
        prediction = da <= db && da <= dc ? a : db <= dc ? b : c;
      }
      pixels[i] = prediction + raw[p];
      if ((x & 3) === 3 && pixels[i] !== 255) return null;
    }
  }
  return {w, h, pixels};
}

// BRG3 is one byte-normalized rANS stream, decoded directly into the texture.
// There are 10 activity bins for G, and 20 each for R-G and B-G (split by
// whether the green prediction missed). Tables have 4096 slots each.
function encode({w, h, pixels}) {
  const length = w * h * 3;
  const symbols = new Uint16Array(length);
  const freq = new Uint32Array(50 * 256);
  // Keep only two history rows per channel, as in the WebGL decoder.
  const stride = w + 4;
  const values = new Int16Array(9 * stride);
  const errors = new Uint8Array(values.length);
  const green = new Int8Array(w);
  for (let y = 0; y < h; y++) {
    for (let c = 0; c < 3; c++) {
      const base = c * 3 * stride + 2;
      let pos = base + (y % 3) * stride;
      let top = base + ((y + 2) % 3) * stride;
      let older = base + ((y + 1) % 3) * stride;
      for (let x = 0, i = y * w; x < w; x++, i++, pos++, top++, older++) {
        const a = values[pos - 1], b = values[top], u = values[top - 1];
        const med = Math.min(Math.max(a, b), Math.max(Math.min(a, b), a + b - u));
        // Fixed 12-tap predictors fitted to the approved opaque splash. Each
        // channel's spatial coefficients sum to 64. Chroma also uses the
        // signed green residual. Keep integer arithmetic in sync with BuyuBoot.
        const r = values[top + 1], l = values[pos - 2], t = values[older];
        const ul = values[top - 2], lu = values[older - 1], ru = values[older + 1];
        const rr = values[top + 2], corner = values[older - 2];
        const sum = c === 0
          ? 30*med + 61*a + 42*b - 65*u + 3*r - 30*l - 31*t + 24*ul + 35*lu + ru + 2*rr - 8*corner
          : c === 1
            ? 15*med + 69*a + 31*b - 48*u + 18*r - 23*l - 13*t + 7*ul + 14*lu - 9*ru + 3*corner - 6*green[x]
            : 16*med + 63*a + 30*b - 40*u + 17*r - 20*l - 15*t + 3*ul + 14*lu - 8*ru + rr + 3*corner - 11*green[x];
        const pred = (sum + 32) >> 6;
        const value = pixels[i * 4 + [1, 0, 2][c]] - (c ? pixels[i * 4 + 1] : 0);
        const error = ((value - pred) << 24) >> 24;
        const z = 3 * (errors[pos - 1] + errors[top]) + errors[top - 1] + errors[top + 1] +
          errors[pos - 2] + errors[older] + errors[top + 2] + errors[older - 1] +
          (c ? 2 * Math.abs(green[x]) : 0);
        const group = c ? c * 2 - (green[x] === 0 ? 1 : 0) : 0;
        const bin = group * 10 + Math.min(9, 31 - Math.clz32(z + 1));
        const symbol = (bin << 8) | ((c && green[x] < 0 ? -error : error) & 255);
        symbols[3 * i + c] = symbol;
        freq[symbol]++;
        values[pos] = value;
        errors[pos] = Math.abs(error);
        if (!c) green[x] = error;
      }
    }
  }
  const header = Buffer.alloc(12 + 2 * freq.length + 4);
  header.write("BRG3");
  header.writeUInt32LE(w, 4);
  header.writeUInt32LE(h, 8);
  const starts = new Uint16Array(freq.length);
  for (let base = 0; base < freq.length; base += 256) {
    let total = 0, used = 0, peak = base;
    for (let i = base; i < base + 256; i++) {
      total += freq[i];
      if (freq[i] > freq[peak]) peak = i;
    }
    for (let i = base; i < base + 256; i++) {
      if (freq[i]) used += (freq[i] = Math.max(1, Math.round(freq[i] * 4096 / total)));
    }
    // Spread any rounding error across occupied symbols. Never lose a rare event.
    if (used < 4096) freq[peak] += 4096 - used;
    while (used > 4096) {
      for (let i = base; i < base + 256 && used > 4096; i++) {
        if (freq[i] > 1) { freq[i]--; used--; }
      }
    }
    let off = 0;
    for (let i = base; i < base + 256; i++) {
      starts[i] = off;
      header.writeUInt16LE(freq[i], 12 + i * 2);
      off += freq[i];
    }
  }
  // Encode backwards over consumed symbols. The state stays below 2^31
  // and even a frequency of one emits at most two bytes per symbol.
  const stream = Buffer.from(symbols.buffer);
  let state = 1 << 23, p = stream.length;
  for (let i = symbols.length - 1; i >= 0; i--) {
    const sym = symbols[i], f = freq[sym];
    while (state >= f * 524288) {
      stream[--p] = state & 255;
      state >>>= 8;
    }
    state = Math.floor(state / f) * 4096 + state % f + starts[sym];
  }
  header.writeUInt32LE(state, header.length - 4);
  return Buffer.concat([header, stream.subarray(p)]);
}

// Run the exact plug-in against a simulated heap before the player can be published.
function verify(input, staged, plugin) {
  if (staged.equals(input)) return;
  const source = opaquePixels(input);
  if (!source || !encode(source).equals(staged)) throw Error("Unexpected WebGL splash");
  const {w, h, pixels} = source;
  const heap = new Uint8Array(staged.length + w * h * 3), lib = {};
  heap.set(staged);
  vm.runInNewContext(plugin, {HEAPU8: heap, mergeInto: Object.assign, LibraryManager: {library: lib}, Math});
  if (!lib.BuyuBootDecode(0, staged.length, staged.length, w, h)) throw Error("Invalid splash payload");
  for (let y = 0; y < h; y++) {
    let p = staged.length + (h - y - 1) * w * 3;
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4;
      for (let c = 0; c < 3; c++) if (pixels[i + c] !== heap[p++]) throw Error("Splash RGB mismatch");
    }
  }
  console.log("WebGL splash pixel comparison passed", w * h, "opaque pixels");
}

if (require.main === module) {
  const [mode, source, destination, plugin] = process.argv.slice(2);
  const input = fs.readFileSync(source);
  const original = mode === "encode" && opaquePixels(input);
  const staged = original ? encode(original) : fs.readFileSync(destination);
  verify(input, staged, fs.readFileSync(plugin, "utf8"));
  if (original) fs.writeFileSync(destination, staged);
}
module.exports = {opaquePixels, encode, verify};
