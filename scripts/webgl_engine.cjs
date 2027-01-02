// Standard UnityFS storage is restored before Unity opens data.unity3d.
// Only the encoder needs Node. Only the restoration code ships.
function restoreEngine(bytes, cube) {
  const count = 131070;
  if (!Number.isInteger(cube) || cube < 0 || cube + 4 * count > bytes.length) throw Error("Invalid skybox offset");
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
    return [cube];
  }
  return null;
}

module.exports = {encodeEngine, restoreEngine};
