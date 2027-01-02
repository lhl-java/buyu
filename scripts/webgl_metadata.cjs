// Unity 7 metadata v113 uses a directory of (offset, size, row count) triples.
// Transpose fixed-width rows before Brotli to group similar indices and flags.
// The loader restores the original file in place before IL2CPP sees it.
const zlib = require("node:zlib");

const {encodeEngine, restoreEngine} = require("./webgl_engine.cjs");

function metadata(data) {
  return entry(data, "Il2CppData/Metadata/global-metadata.dat");
}

function entry(data, name) {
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
    if (data.toString("utf8", i, i + length) === name) {
      return data.subarray(offset, offset + size);
    }
    i += length;
  }
  return null;
}

// Self-contained. This exact function is injected into the staged Unity loader
// and used during the build for byte comparison. Accept unfiltered data too.
function restoreMetadata(bytes, columns = {}, scratch = new Uint8Array(0)) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const read = i => view.getUint32(i, true);
  if (read(0) !== 0x31555942) return;
  if (read(4) !== 113 || read(8) !== 548) throw Error("Invalid metadata directory");
  let end = 548;
  for (let i = 8; i < 548; i += 12) {
    const tag = read(i + 8);
    const mode = tag >>> 30;
    if (!mode) continue;
    const start = read(i), size = read(i + 4), count = tag & 0x3fffffff;
    const width = size / count;
    const selection = columns[i];
    if ((mode === 3 && (typeof selection !== "string" || selection.length !== width || /[^01]/.test(selection))) ||
        start < end || size > 1048576 || start + size > bytes.length ||
        !Number.isInteger(width) || width < 2 || width > 128) throw Error("Invalid metadata table");
    end = start + size;
    if (scratch.length < size) scratch = new Uint8Array(size);
    scratch.set(bytes.subarray(start, end));
    let pos = 0;
    for (let col = 0; col < width; col++) {
      const predict = mode === 2 || (mode === 3 && selection[col] === "1");
      let value = 0;
      for (let j = start + col; j < end; j += width) {
        value = (predict ? value : 0) + scratch[pos++];
        bytes[j] = value;
      }
    }
    view.setUint32(i + 8, count, true);
  }
  if (columns.refs) {
    // Reuse the transpose buffer for both dictionaries.
    const dict = new Uint32Array(scratch.length >= 262144 ? scratch.buffer : new ArrayBuffer(262144), 0, 65536);
    for (const [i, col] of columns.refs) {
      const start = read(i), size = read(i + 4), width = size / read(i + 8);
      if (start < 548 || start + size > bytes.length || !Number.isInteger(width) ||
          col < 0 || col + 4 > width || width > 128) throw Error("Invalid reference column");
      let next = 0, last = 0;
      for (let p = start + col; p < start + size; p += width) {
        const code = read(p);
        if ((code & 1) ? (code >>> 1) >= next : next >= 65536) throw Error("Invalid reference code");
        if (!(code & 1)) dict[next++] = last += code >> 1;
        view.setUint32(p, code & 1 ? dict[code >>> 1] : last, true);
      }
    }
    const base = read(32), size = read(36);
    let count = 1;
    dict[0] = 0;
    if (base < 548 || base + size > bytes.length) throw Error("Invalid name pool");
    for (let j = 1; j < size; j++) {
      if (!bytes[base + j - 1]) dict[count++] = j;
    }
    for (const [i, col] of columns.refs) {
      if (i === 80 && col === 16) continue;
      const start = read(i), size = read(i + 4), width = size / read(i + 8);
      for (let p = start + col; p < start + size; p += width) {
        const id = read(p);
        if (id >= count || id >= 65536) throw Error("Invalid name ordinal");
        view.setUint32(p, dict[id], true);
      }
    }
  }
  view.setUint32(0, 0xfab11baf, true);
}

function estimate(bytes) {
  return zlib.brotliCompressSync(bytes, {params: {[zlib.constants.BROTLI_PARAM_QUALITY]: 5}}).length;
}

// In v113 these columns point to names and method signatures. New
// references cluster in allocation order. Store a signed difference
// on first use and a dictionary index for every repeat.
function encodeReferences(bytes, columns) {
  const read = i => bytes.readUInt32LE(i);
  const base = read(32), size = read(36);
  if (base < 548 || size < 64 || base + size > bytes.length) return;
  const names = new Map([[0, 0]]);
  for (let k = 1; k < size; k++) {
    if (!bytes[base + k - 1]) names.set(k, names.size);
    if (names.size > 65536) return;
  }
  const plan = [];
  for (const [i, width, offset, signature] of [
    [56, 12, 0], [80, 20, 0], [80, 20, 16, true], [152, 6, 0],
    [164, 14, 2], [248, 57, 0], [248, 57, 4],
  ]) {
    const start = read(i), length = read(i + 4), count = read(i + 8);
    if (start < base + size || start + length > bytes.length || count < 512 ||
        length !== count * width || length > 1048576) continue;
    const seen = new Map(), encoded = Buffer.alloc(count * 4);
    let last = 0;
    for (let j = 0; j < count; j++) {
      const word = read(start + j * width + offset);
      const id = signature ? word : names.get(word);
      if (id === undefined || id > 0x3fffffff || seen.size >= 65536) break;
      if (seen.has(id)) encoded.writeUInt32LE(2 * seen.get(id) + 1, j * 4);
      else {
        encoded.writeInt32LE(2 * (id - last), j * 4);
        seen.set(id, seen.size);
        last = id;
      }
      if (j + 1 === count) {
        for (let r = 0; r < count; r++) {
          bytes.writeUInt32LE(encoded.readUInt32LE(r * 4), start + r * width + offset);
        }
        plan.push([i, offset]);
      }
    }
  }
  if (plan.length) columns.refs = plan;
}

function encodeMetadata(bytes, columns) {
  if (!bytes || bytes.length < 548 || bytes.readUInt32LE(0) !== 0xfab11baf ||
      bytes.readUInt32LE(4) !== 113 || bytes.readUInt32LE(8) !== 548) return false;
  encodeReferences(bytes, columns);
  let changed = !!columns.refs;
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
    const original = estimate(table);
    let choice = a <= b ? 1 : 2;
    let encoded = a <= b ? plain : delta;
    if (size >= 4096) {
      // IDs and offsets benefit from delta coding. Flags and enum fields often do not.
      const mixed = Buffer.alloc(size);
      let flags = "";
      for (let start = 0; start < size; start += count) {
        const x = plain.subarray(start, start + count), y = delta.subarray(start, start + count);
        const predict = estimate(y) < estimate(x);
        flags += predict ? "1" : "0";
        (predict ? y : x).copy(mixed, start);
      }
      if (estimate(mixed) + flags.length + 16 < Math.min(original, a, b)) {
        choice = 3;
        columns[i] = flags;
        encoded = mixed;
      }
    }
    if (choice !== 3 && Math.min(a, b) >= original) continue;
    encoded.copy(table);
    bytes.writeUInt32LE(count + choice * 0x40000000, i + 8);
    changed = true;
  }
  if (changed) bytes.writeUInt32LE(0x31555942, 0); // BYU1
  return changed;
}

function packData(raw, loader, compress, filterEngine = false) {
  const hook = "m.FS_createDataFile(f,null,h,!0,!0,!0)";
  if (loader.split(hook).length !== 2 || loader.includes("function restoreMetadata(")) return null;
  const filtered = Buffer.from(raw);
  const columns = {};
  if (!encodeMetadata(metadata(filtered), columns)) return null;
  const plan = filterEngine && encodeEngine(entry(filtered, "data.unity3d"));
  const out = compress(filtered);
  const test = zlib.brotliDecompressSync(out, {maxOutputLength: raw.length});
  const file = metadata(test);
  restoreMetadata(new Uint8Array(file.buffer, file.byteOffset, file.byteLength), columns);
  if (plan) restoreEngine(entry(test, "data.unity3d"), ...plan);
  if (!raw.equals(test)) throw new Error("Metadata byte comparison failed");
  // Unity's file loop is synchronous. Function-scoped scratch is shared
  // between iterations and becomes unreachable when this archive is mounted.
  const packed = metadata(filtered);
  let size = Math.max(plan ? 524280 : 0, columns.refs ? 262144 : 0);
  for (let i = 8; i < 548; i += 12) {
    if (packed.readUInt32LE(i + 8) >>> 30) size = Math.max(size, packed.readUInt32LE(i + 4));
  }
  let restore = 'var buyuScratch=buyuScratch||new Uint8Array(' + size + ');';
  restore += 'if(f==="Il2CppData/Metadata/global-metadata.dat")(' + restoreMetadata.toString() +
    ')(h,' + JSON.stringify(columns) + ',buyuScratch);';
  if (plan) restore += 'if(f==="data.unity3d")(' + restoreEngine.toString() +
    ')(h,' + plan[0] + ',' + JSON.stringify(plan[1] || null) + ',buyuScratch);';
  return {out, loader: loader.replace(hook, () => restore + hook)};
}

module.exports = {packData, metadata, restoreMetadata};
