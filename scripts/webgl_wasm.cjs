// Unity's WebGL module owns one zero-initialized memory. Merge active segments and
// group byte deltas in pointer tables so Brotli sees contiguous low-entropy runs.
// Standard Wasm start code restores them before the browser exposes the instance.
const zlib = require("node:zlib");
// A 2 KiB window keeps adjacent tables with different record widths separate.
// The instantiation scratch space is the same size as one window.
const PAGE = 2048;

function leb(n, signed = false) {
  const bytes = [];
  do {
    const b = n & 127;
    n >>>= 7;
    if (n === 0 && (!signed || b < 64)) return [...bytes, b];
    bytes.push(b | 128);
  } while (true);
}

function reader(buffer) {
  let pos = 0;
  function number(signed = false) {
    let n = 0;
    for (let shift = 0; shift <= 28; shift += 7) {
      const b = buffer.readUInt8(pos++);
      n += (b & 127) * 2 ** shift;
      if (b < 128) return signed && (b & 64) ? -1 : n;
    }
    throw new Error("Invalid Wasm index");
  }
  function take(n) {
    if (pos + n > buffer.length) throw new Error("Invalid Wasm section");
    pos += n;
    return buffer.subarray(pos - n, pos);
  }
  return {number, take, left: () => buffer.length - pos};
}

function vector(data) {
  return Buffer.concat([Buffer.from(leb(data.length)), data]);
}

function appendPair(original, a, b) {
  const r = reader(original);
  const count = r.number();
  return Buffer.concat([Buffer.from(leb(count + 2)), r.take(r.left()), a, b]);
}

function filter(image, first) {
  const cost = x => zlib.brotliCompressSync(x, {params: {[zlib.constants.BROTLI_PARAM_QUALITY]: 4}}).length;
  const pages = [];
  for (let pos = 0; pos + PAGE <= image.length; pos += PAGE) {
    const raw = image.subarray(pos, pos + PAGE);
    let best = cost(raw) - PAGE / 35, width = 0, encoded;
    for (const stride of [1, 2, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 48, 56, 64, 80, 96, 128]) {
      const out = Buffer.alloc(PAGE);
      let k = 0;
      for (let col = 0; col < stride; col++) {
        let previous = 0;
        for (let i = col; i < PAGE; i += stride) {
          out[k++] = raw[i] - previous;
          previous = raw[i];
        }
      }
      const estimate = cost(out);
      if (estimate < best) {
        best = estimate;
        width = stride;
        encoded = out;
      }
    }
    if (width) {
      encoded.copy(raw);
      pages.push([first + pos, width]);
    }
  }
  return pages;
}

// Only append functions so existing call, table and export indices stay unchanged.
function initializers(pages, scratch, restoreIndex) {
  const get = i => [0x20, i], set = i => [0x21, i], tee = i => [0x22, i];
  const num = i => [0x41, ...leb(i, true)];
  const add = 0x6a, less = 0x49, loop = [0x03, 0x40], repeat = [0x0d, 0, 0x0b];
  // restore(base, stride), with local i32 variables src, col, index, sum.
  const restore = [
    1, 4, 0x7f,
    ...num(scratch), ...get(0), ...num(PAGE), 0xfc, 10, 0, 0, // memory.copy
    ...num(scratch), ...set(2),
    ...loop,
      ...get(3), ...set(4), ...num(0), ...set(5),
      ...loop,
        ...get(0), ...get(4), add,
        ...get(5), ...get(2), 0x2d, 0, 0, add, ...tee(5), // sum += load8_u(src)
        0x3a, 0, 0,                                      // store8(base + index, sum)
        ...get(2), ...num(1), add, ...set(2),
        ...get(4), ...get(1), add, ...tee(4), ...num(PAGE), less, ...repeat,
      ...get(3), ...num(1), add, ...tee(3), ...get(1), less, ...repeat,
    0x0b
  ];
  const start = [0]; // no locals
  for (const [offset, stride] of pages) start.push(...num(offset), ...num(stride), 0x10, ...leb(restoreIndex));
  start.push(...num(scratch), ...num(0), ...num(PAGE), 0xfc, 11, 0, 0x0b); // memory.fill
  return [vector(Buffer.from(restore)), vector(Buffer.from(start))];
}

function memory(module, imports) {
  const stubs = Object.create(null);
  for (const entry of imports) {
    const group = stubs[entry.module] ??= Object.create(null);
    group[entry.name] = () => { throw new Error("Unexpected Wasm initialization import"); };
  }
  return Buffer.from(new WebAssembly.Instance(module, stubs).exports.memory.buffer);
}

function packWasm(raw) {
  const original = new WebAssembly.Module(raw);
  const imports = WebAssembly.Module.imports(original);
  if (imports.some(x => x.kind !== "function") ||
      !WebAssembly.Module.exports(original).some(x => x.name === "memory" && x.kind === "memory")) return null;
  const input = reader(raw), header = input.take(8), sections = new Map();
  while (input.left()) {
    const tag = input.take(1)[0];
    if (!tag || tag === 8 || tag > 13) return null; // No custom sections, existing start, or unknown extensions.
    sections.set(tag, input.take(input.number()));
  }
  if (![1, 3, 5, 7, 10, 11, 12].every(k => sections.has(k))) return null;
  const mem = reader(sections.get(5));
  if (mem.number() !== 1 || mem.number() > 1) return null;
  const capacity = mem.number() * 65536;
  if (capacity > 128 * 1024 * 1024) return null;
  const init = reader(sections.get(11)), count = init.number();
  if (count < 2 || count !== reader(sections.get(12)).number()) return null;
  const segments = [];
  let first, last = 0;
  for (let i = 0; i < count; i++) {
    // Only ordered, disjoint, active, constant addresses in memory 0.
    if (init.number() !== 0 || init.take(1)[0] !== 0x41) return null;
    const address = init.number(true);
    if (address < last || init.take(1)[0] !== 0x0b) return null;
    first ??= address;
    const bytes = init.take(init.number());
    last = address + bytes.length;
    if (last > capacity - PAGE || last - first > 16 * 1024 * 1024) return null;
    segments.push({address, bytes});
  }
  if (init.left()) return null;
  const image = Buffer.alloc(last - first);
  for (const {address, bytes} of segments) bytes.copy(image, address - first);
  const pages = filter(image, first);
  if (!pages.length) return null;
  const types = sections.get(1), functions = sections.get(3);
  const typeIndex = reader(types).number();
  const index = imports.length + reader(functions).number();
  sections.set(1, appendPair(types, Buffer.from([0x60, 2, 0x7f, 0x7f, 0]), Buffer.from([0x60, 0, 0])));
  sections.set(3, appendPair(functions, Buffer.from(leb(typeIndex)), Buffer.from(leb(typeIndex + 1))));
  sections.set(10, appendPair(sections.get(10), ...initializers(pages, capacity - PAGE, index)));
  sections.set(12, Buffer.from([1]));
  sections.set(11, Buffer.concat([Buffer.from([1, 0, 0x41, ...leb(first, true), 0x0b]), vector(image)]));
  const output = [header];
  for (const [id, payload] of sections) {
    output.push(Buffer.from([id]), vector(payload));
    if (id === 7) output.push(Buffer.from([8]), vector(Buffer.from(leb(index + 1))));
  }
  const packed = Buffer.concat(output);
  // References to removed data indices, unsupported type layouts etc. force fallback.
  if (!WebAssembly.validate(packed)) return null;
  const after = new WebAssembly.Module(packed);
  if (!memory(original, imports).equals(memory(after, imports))) throw new Error("Wasm initial memory mismatch");
  return packed;
}

module.exports = {packWasm};
