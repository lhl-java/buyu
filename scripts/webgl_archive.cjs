// Flatten the UnityFS 9 inner compression before the outer Brotli pass.
// The WebGL player reads standard raw UnityFS blocks without a JS decoder.
const align = n => Math.ceil(n / 16) * 16;

function unpack(src, length, mode) {
  if (!mode && src.length === length) return src;
  if (mode !== 2 && mode !== 3) throw new Error("Invalid UnityFS block compression");
  const dst = Buffer.alloc(length);
  let i = 0, out = 0;
  function size(n) {
    if (n === 15) {
      let extra;
      do {
        extra = src.readUInt8(i++);
        n += extra;
      } while (extra === 255);
    }
    return n;
  }
  while (i < src.length) {
    const token = src[i++];
    const literals = size(token >> 4);
    if (i + literals > src.length || out + literals > length) throw new Error("Invalid LZ4 literal");
    src.copy(dst, out, i, i + literals);
    i += literals;
    out += literals;
    if (i === src.length) break;
    const distance = src.readUInt16LE(i);
    i += 2;
    const match = size(token & 15) + 4;
    if (!distance || distance > out || out + match > length) throw new Error("Invalid LZ4 match");
    // Overlap is intentional for runs shorter than the match.
    for (let end = out + match; out < end; out++) dst[out] = dst[out - distance];
  }
  if (out !== length) throw new Error("Truncated UnityFS block");
  return dst;
}

function expand(fs) {
  if (fs.toString("ascii", 0, 8) !== "UnityFS\0" || fs.readUInt32BE(8) !== 9) return null;
  const version = fs.indexOf(0, 12);
  const header = fs.indexOf(0, version + 1) + 1;
  if (version < 12 || header <= version || header + 20 > fs.length ||
      fs.readUInt32BE(header + 16) !== 0x243) return null;
  if (fs.readBigUInt64BE(header) !== BigInt(fs.length)) throw new Error("Invalid UnityFS size");
  const packed = fs.readUInt32BE(header + 8), size = fs.readUInt32BE(header + 12);
  if (size > 1048576) return null;
  const start = align(header + 20);
  const info = unpack(fs.subarray(start, start + packed), size, 3);
  const count = info.readUInt32BE(16);
  // This Unity revision uses an 18-byte record, ending with a relative data offset.
  if (20 + count * 18 + 4 > size) return null;
  const parts = [Buffer.from(fs.subarray(0, start)), info, Buffer.alloc(align(size) - size)];
  let from = align(start + packed), total = start + align(size);
  for (let index = 0; index < count; index++) {
    const row = 20 + 18 * index;
    const raw = info.readUInt32BE(row), bytes = info.readUInt32BE(row + 4);
    const mode = info.readUInt16BE(row + 8);
    if (![0, 2, 3].includes(mode) || total + raw > 64 * 1024 * 1024) return null;
    if (from + bytes > fs.length) throw new Error("Truncated UnityFS block");
    if (info.readBigUInt64BE(row + 10) !== BigInt(from - align(start + packed))) return null;
    info.writeBigUInt64BE(BigInt(total - start - align(size)), row + 10);
    parts.push(unpack(fs.subarray(from, from + bytes), raw, mode), Buffer.alloc(align(raw) - raw));
    from = align(from + bytes);
    total += align(raw);
    info.writeUInt32BE(raw, row + 4);
    info.writeUInt16BE(0, row + 8);
  }
  if (from !== fs.length) return null;
  parts[0].writeBigUInt64BE(BigInt(total), header);
  parts[0].writeUInt32BE(size, header + 8);
  parts[0].writeUInt32BE(0x240, header + 16);
  return Buffer.concat(parts);
}

function expandArchive(data) {
  if (data.toString("ascii", 0, 16) !== "UnityWebData1.0\0") return null;
  const end = data.readUInt32LE(16);
  if (end > data.length) return null;
  const header = Buffer.from(data.subarray(0, end));
  const files = [header];
  let offset = end, next = end, changed = false;
  for (let row = 20; row < end;) {
    const size = header.readUInt32LE(row + 4), name = header.readUInt32LE(row + 8);
    if (header.readUInt32LE(row) !== offset || offset + size > data.length || row + 12 + name > end) return null;
    let file = data.subarray(offset, offset + size);
    if (header.toString("utf8", row + 12, row + 12 + name) === "data.unity3d") {
      file = expand(file);
      if (!file) return null;
      changed = true;
    }
    header.writeUInt32LE(next, row);
    header.writeUInt32LE(file.length, row + 4);
    files.push(file);
    offset += size;
    next += file.length;
    row += 12 + name;
  }
  return changed && offset === data.length ? Buffer.concat(files) : null;
}

module.exports = {expandArchive};
