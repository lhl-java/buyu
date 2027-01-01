// Standard UnityFS storage is restored before Unity opens data.unity3d.
// Only the encoder needs Node. Include just restoreEngine in the player.
function restoreEngine(bytes, cube, start, runs) {
  if (cube >= 0) {
    const count = 131070;
    if (cube + 4 * count > bytes.length) throw Error("Invalid skybox offset");
    const copy = new Uint8Array(bytes.subarray(cube, cube + 4 * count));
    for (const channel of [1, 0, 2, 3]) {
      let last = 0;
      for (let i = 0; i < count; i++) {
        last += copy[count * channel + i];
        const pos = cube + 4 * i;
        bytes[pos + channel] = last + (channel === 0 || channel === 2 ? bytes[pos + 1] : 0);
      }
    }
  }
  if (start < 0) return;
  const size = 1920 * 1080;
  if (start + 3 * size > bytes.length || runs.length !== 24) throw Error("Invalid splash offsets");
  const copy = new Uint8Array(size);
  function magnitude(i) {
    const x = bytes[i];
    return Math.min(x, 256 - x);
  }
  for (let plane = 0; plane < 3; plane++) {
    const base = start + plane * size;
    copy.set(bytes.subarray(base, base + size));
    const next = runs.slice(plane * 8, plane * 8 + 8);
    for (let j = base; j < base + size; j++) {
      const v = (j > start ? magnitude(j - 1) : 0) + (j >= start + 1920 ? magnitude(j - 1920) : 0) +
        (j > start + 1921 ? magnitude(j - 1921) + magnitude(j - 1919) : 0);
      const bin = Math.min(7, 31 - Math.clz32(1 + v));
      bytes[j] = copy[next[bin]++];
    }
    for (let bin = 0; bin < 8; bin++) {
      if (next[bin] !== (bin === 7 ? size : runs[plane * 8 + bin + 1])) throw Error("Invalid splash stream");
    }
  }
}

function encodeEngine(bytes) {
  if (!bytes || bytes.toString("ascii", 0, 8) !== "UnityFS\0" || bytes.readUInt32BE(8) !== 9) return null;
  let cube = -1, start = -1;
  const runs = [];
  // Exact 128x128 RGBA cubemap with six full mip chains in this player revision.
  const name = bytes.indexOf("Default-Skybox-Cubemap");
  const count = 131070;
  if (name >= 0 && name + 116 + 4 * count <= bytes.length &&
      bytes.readUInt32LE(name + 28) === 128 && bytes.readUInt32LE(name + 32) === 128 &&
      bytes.readUInt32LE(name + 112) === count * 4) {
    cube = name + 116;
    const raw = Buffer.from(bytes.subarray(cube, cube + 4 * count));
    for (let c = 0; c < 4; c++) {
      let last = 0;
      for (let i = 0; i < count; i++) {
        const value = raw[4 * i + c] - (c === 0 || c === 2 ? raw[4 * i + 1] : 0);
        bytes[cube + count * c + i] = value - last;
        last = value;
      }
    }
  }
  const size = 1920 * 1080;
  const marker = Buffer.from("425247318007000038040000", "hex");
  const at = bytes.indexOf(marker);
  if (at >= 0 && at + 12 + size * 3 <= bytes.length) {
    start = at + 12;
    const bins = Buffer.alloc(size);
    const scratch = Buffer.alloc(size);
    function magnitude(i) {
      const v = bytes[i];
      return Math.min(v, 256 - v);
    }
    // Encode backwards so every lookup sees the original neighboring samples.
    for (let plane = 2; plane >= 0; plane--) {
      const base = start + plane * size;
      const histogram = Array(8).fill(0);
      for (let j = base; j < base + size; j++) {
        const v = (j > start ? magnitude(j - 1) : 0) + (j >= start + 1920 ? magnitude(j - 1920) : 0) +
          (j > start + 1921 ? magnitude(j - 1921) + magnitude(j - 1919) : 0);
        const bin = Math.min(7, 31 - Math.clz32(1 + v));
        bins[j - base] = bin;
        histogram[bin]++;
      }
      let sum = 0;
      const offsets = histogram.map(n => { const pos = sum; sum += n; return pos; });
      runs.unshift(...offsets);
      for (let j = 0; j < size; j++) scratch[offsets[bins[j]]++] = bytes[base + j];
      scratch.copy(bytes, base);
    }
  }
  return cube < 0 && start < 0 ? null : [cube, start, runs];
}

module.exports = {encodeEngine, restoreEngine};
