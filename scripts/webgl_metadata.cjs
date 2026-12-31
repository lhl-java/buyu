// Unity 7 metadata v113 uses a directory of (offset, size, row count) triples.
// Transpose fixed-width rows before Brotli to group similar indices and flags.
// The loader restores the original file in place before IL2CPP sees it.
const zlib = require("node:zlib");

function metadata(data) {
  if (data.toString("ascii", 0, 16) !== "UnityWebData1.0\0") return null;
  const end = data.readUInt32LE(16);
  if (end > data.length) throw new Error("Invalid UnityWebData header");
  for (let i = 20; i < end;) {
    const offset = data.readUInt32LE(i);
    const size = data.readUInt32LE(i + 4);
    const length = data.readUInt32LE(i + 8);
    i += 12;
    if (i + length > end || offset < end || offset + size > data.length) {
      throw new Error("Invalid UnityWebData entry");
    }
    if (data.toString("utf8", i, i + length) === "Il2CppData/Metadata/global-metadata.dat") {
      return data.subarray(offset, offset + size);
    }
    i += length;
  }
  return null;
}

// Self-contained. This exact function is injected into the staged Unity loader
// and used during the build for byte comparison. Accept unfiltered data too.
function restoreMetadata(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const read = i => view.getUint32(i, true);
  if (read(0) !== 0x31555942) return;
  if (read(4) !== 113 || read(8) !== 548) throw Error("Invalid metadata directory");
  let end = 548;
  let scratch = new Uint8Array(0);
  for (let i = 8; i < 548; i += 12) {
    const tag = read(i + 8);
    const mode = tag >>> 30;
    if (!mode) continue;
    const start = read(i), size = read(i + 4), count = tag & 0x3fffffff;
    const width = size / count;
    if (mode > 2 || start < end || size > 1048576 || start + size > bytes.length ||
        !Number.isInteger(width) || width < 2 || width > 128) throw Error("Invalid metadata table");
    end = start + size;
    if (scratch.length < size) scratch = new Uint8Array(size);
    scratch.set(bytes.subarray(start, end));
    let pos = 0;
    for (let col = 0; col < width; col++) {
      let value = 0;
      for (let j = start + col; j < end; j += width) {
        value = (mode === 2 ? value : 0) + scratch[pos++];
        bytes[j] = value;
      }
    }
    view.setUint32(i + 8, count, true);
  }
  view.setUint32(0, 0xfab11baf, true);
}

function estimate(bytes) {
  return zlib.brotliCompressSync(bytes, {params: {[zlib.constants.BROTLI_PARAM_QUALITY]: 5}}).length;
}

function encodeMetadata(bytes) {
  if (!bytes || bytes.length < 548 || bytes.readUInt32LE(0) !== 0xfab11baf ||
      bytes.readUInt32LE(4) !== 113 || bytes.readUInt32LE(8) !== 548) return false;
  let changed = false;
  for (let i = 8; i < 548; i += 12) {
    const start = bytes.readUInt32LE(i), size = bytes.readUInt32LE(i + 4);
    const count = bytes.readUInt32LE(i + 8), width = size / count;
    if (count < 64 || !Number.isInteger(width) || width < 2 || width > 128 || size > 1048576) continue;
    if (start < 548 || start + size > bytes.length) throw new Error("Invalid IL2CPP table");
    const table = bytes.subarray(start, start + size);
    const plain = Buffer.alloc(size), delta = Buffer.alloc(size);
    let pos = 0;
    for (let col = 0; col < width; col++) {
      let prev = 0;
      for (let j = col; j < size; j += width) {
        plain[pos] = table[j];
        delta[pos++] = table[j] - prev;
        prev = table[j];
      }
    }
    const a = estimate(plain), b = estimate(delta);
    if (Math.min(a, b) >= estimate(table)) continue;
    (a <= b ? plain : delta).copy(table);
    bytes.writeUInt32LE(count + (a <= b ? 0x40000000 : 0x80000000), i + 8);
    changed = true;
  }
  if (changed) bytes.writeUInt32LE(0x31555942, 0); // BYU1
  return changed;
}

function packData(raw, loader, compress) {
  const hook = "m.FS_createDataFile(f,null,h,!0,!0,!0)";
  if (loader.split(hook).length !== 2 || loader.includes("function restoreMetadata(")) return null;
  const filtered = Buffer.from(raw);
  if (!encodeMetadata(metadata(filtered))) return null;
  const out = compress(filtered);
  const test = zlib.brotliDecompressSync(out, {maxOutputLength: raw.length});
  const file = metadata(test);
  restoreMetadata(new Uint8Array(file.buffer, file.byteOffset, file.byteLength));
  if (!raw.equals(test)) throw new Error("Metadata byte comparison failed");
  const restore = 'if(f==="Il2CppData/Metadata/global-metadata.dat")(' + restoreMetadata.toString() + ')(h);';
  return {out, loader: loader.replace(hook, () => restore + hook)};
}

module.exports = {packData, metadata, restoreMetadata};
