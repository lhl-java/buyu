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

function encode({w, h, pixels}) {
  const data = Buffer.alloc(12 + w * h * 3);
  data.write("BRG1");
  data.writeUInt32LE(w, 4);
  data.writeUInt32LE(h, 8);
  let p = 12;
  for (const c of [1, 0, 2]) {
    const line = new Int16Array(w);
    for (let y = 0; y < h; y++) {
      let left = 0, corner = 0;
      for (let x = 0; x < w; x++) {
        const i = (y * w + x) * 4;
        const value = pixels[i + c] - (c === 1 ? 0 : pixels[i + 1]);
        const up = line[x];
        const prediction = Math.min(Math.max(left, up), Math.max(Math.min(left, up), left + up - corner));
        data[p++] = value - prediction;
        corner = up;
        line[x] = left = value;
      }
    }
  }
  return data;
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
