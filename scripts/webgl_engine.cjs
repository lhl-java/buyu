// Standard UnityFS storage is restored before Unity opens data.unity3d.
// Only the encoder needs Node. Only the restoration code ships.
function restoreEngine(bytes, cube, font, scratch) {
  const count = 131070;
  if (!Number.isInteger(cube) || cube < 0 || cube + 4 * count > bytes.length) throw Error("Invalid skybox offset");
  const copy = scratch || new Uint8Array(4 * count);
  copy.set(bytes.subarray(cube, cube + 4 * count));
  for (const channel of [1, 0, 2, 3]) {
    let last = 0;
    for (let i = 0; i < count; i++) {
      last += copy[count * channel + i];
      const pos = cube + 4 * i;
      bytes[pos + channel] = last + (channel === 0 || channel === 2 ? bytes[pos + 1] : 0);
    }
  }
  if (font) {
    const [start, heads, flags, x, y] = font;
    const n = heads + flags + x + y;
    if (!font.every(v => Number.isInteger(v) && v >= 0) || n > 4 * count ||
        start + n > bytes.length) throw Error("Invalid outline streams");
    copy.set(bytes.subarray(start, start + n));
    const view = new DataView(copy.buffer);
    let h = 0, p = heads, a = p + flags, b = a + x, out = start;
    while (h < heads) {
      const ins = h + 10 + 2 * view.getInt16(h);
      if (ins < h + 12 || ins + 2 > heads) throw Error("Invalid contour header");
      let left = view.getUint16(ins - 2) + 1;
      const end = ins + 2 + view.getUint16(ins);
      const first = p, ax = a, by = b;
      while (left > 0 && p < heads + flags) {
        const f = copy[p++], run = (f & 8) ? copy[p++] + 1 : 1;
        a += run * ((f & 2) ? 1 : (f & 16) ? 0 : 2);
        b += run * ((f & 4) ? 1 : (f & 32) ? 0 : 2);
        left -= run;
      }
      if (left !== 0 || end > heads || p > heads + flags || a > n - y || b > n)
        throw Error("Invalid outline lengths");
      // Copy short runs without constructing four view objects per glyph.
      for (let i = h; i < end; i++) bytes[out++] = copy[i];
      for (let i = first; i < p; i++) bytes[out++] = copy[i];
      for (let i = ax; i < a; i++) bytes[out++] = copy[i];
      for (let i = by; i < b; i++) bytes[out++] = copy[i];
      h = end;
    }
    if (out !== start + n) throw Error("Truncated outlines");
  }
}

// The subset font keeps both the full outlines and their original ordering.
// Group contour headers, flag runs and coordinate streams for outer Brotli.
// This transform is only for simple, unpadded glyphs in a long loca table.
function groupOutlines(bytes) {
  const name = bytes.indexOf("LXGWWenKaiLite-Medium");
  const font = name + 92;
  if (name < 0 || font + 12 > bytes.length || bytes.readUInt32BE(font) !== 65536) return;
  const end = font + bytes.readUInt32LE(font - 4);
  const limit = font + 12 + 16 * bytes.readUInt16BE(font + 4);
  if (limit > end || end > bytes.length) return;
  const tables = new Map();
  for (let i = font + 12; i < limit; i += 16) {
    const start = font + bytes.readUInt32BE(i + 8), size = bytes.readUInt32BE(i + 12);
    if (start < limit || start + size > end) return;
    tables.set(bytes.toString("ascii", i, i + 4), bytes.subarray(start, start + size));
  }
  const g = tables.get("glyf"), loca = tables.get("loca"), head = tables.get("head");
  if (!g || !loca || !head || head.length < 52 || head.readUInt16BE(50) !== 1 ||
      g.length < 4096 || g.length > 524280 || loca.length < 8 || loca.length % 4 || loca.readUInt32BE(0) !== 0) return;
  const streams = [[], [], [], []];
  let start = 0;
  for (let i = 4; i < loca.length; i += 4) {
    const stop = loca.readUInt32BE(i);
    if (start === stop) continue;
    if (stop > g.length || stop < start + 14) return;
    const contours = g.readInt16BE(start);
    const ins = start + 10 + 2 * contours;
    if (contours <= 0 || ins + 2 > stop) return;
    const points = g.readUInt16BE(ins - 2) + 1;
    const flags = ins + 2 + g.readUInt16BE(ins);
    let p = flags, x = 0, y = 0;
    for (let left = points; left > 0;) {
      if (p >= stop) return;
      const f = g[p++];
      const n = (f & 8) ? 1 + g[p++] : 1;
      if (p > stop || n > left) return;
      x += n * ((f & 2) ? 1 : (f & 16) ? 0 : 2);
      y += n * ((f & 4) ? 1 : (f & 32) ? 0 : 2);
      left -= n;
    }
    if (p + x + y !== stop) return;
    streams[0].push(g.subarray(start, flags));
    streams[1].push(g.subarray(flags, p));
    streams[2].push(g.subarray(p, p + x));
    streams[3].push(g.subarray(p + x, stop));
    start = stop;
  }
  if (start !== g.length) return;
  const parts = streams.map(v => Buffer.concat(v));
  Buffer.concat(parts).copy(g);
  return [g.byteOffset - bytes.byteOffset, ...parts.map(v => v.length)];
}

function encodeEngine(bytes) {
  if (!bytes || bytes.toString("ascii", 0, 8) !== "UnityFS\0" || bytes.readUInt32BE(8) !== 9) return null;
  // Exact 128x128 RGBA cubemap with six full mip chains in this player revision.
  const name = bytes.indexOf("Default-Skybox-Cubemap");
  const count = 131070;
  if (name >= 0 && name + 116 + 4 * count <= bytes.length &&
      bytes.readUInt32LE(name + 28) === 128 && bytes.readUInt32LE(name + 32) === 128 &&
      bytes.readUInt32LE(name + 112) === count * 4) {
    const cube = name + 116;
    const raw = Buffer.from(bytes.subarray(cube, cube + 4 * count));
    for (let c = 0; c < 4; c++) {
      let last = 0;
      for (let i = 0; i < count; i++) {
        const value = raw[4 * i + c] - (c === 0 || c === 2 ? raw[4 * i + 1] : 0);
        bytes[cube + count * c + i] = value - last;
        last = value;
      }
    }
    const font = groupOutlines(bytes);
    return font ? [cube, font] : [cube];
  }
  return null;
}

module.exports = {encodeEngine, restoreEngine};
