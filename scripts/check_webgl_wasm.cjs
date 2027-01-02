// node --test scripts/check_webgl_wasm.cjs
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {packWasm} = require("./webgl_wasm.cjs");

function integer(n) {
  return n < 128 ? [n] : [(n & 127) | 128, ...integer(n >>> 7)];
}

function fixture({importMemory = false, passive = false, overlap = false, start = false, scratch = false} = {}) {
  const bytes = [0, 97, 115, 109, 1, 0, 0, 0];
  function section(tag, data) {
    bytes.push(tag, ...integer(data.length), ...data);
  }
  section(1, [1, 0x60, 0, 0]); // () -> ()
  if (importMemory) section(2, [1, 1, 109, 1, 97, 2, 0, 1]);
  section(3, [1, 0]);
  if (!importMemory) section(5, [1, 0, 1]);
  section(7, [1, 6, ...Buffer.from("memory"), 2, 0]);
  if (start) section(8, [0]);
  section(12, [2]);
  section(10, [1, 2, 0, 0x0b]);
  const page = Buffer.alloc(8192);
  for (let i = 0; i < page.length; i += 4) page.writeUInt32LE(i * 31, i);
  const offset = overlap ? 1024 : scratch ? 65000 : 17000;
  section(11, [2, 0, 0x41, ...integer(1024), 0x0b, ...integer(page.length), ...page,
    ...(passive ? [1] : [0, 0x41, ...integer(offset), 0x0b]), 3, 17, 42, 255]);
  return Buffer.from(bytes);
}

test("start restores exact bytes, gaps and scratch on every instantiation", () => {
  const original = fixture();
  const packed = packWasm(original);
  assert.ok(packed && WebAssembly.validate(packed));
  const instantiate = module => Buffer.from(new WebAssembly.Instance(module).exports.memory.buffer);
  const expected = instantiate(new WebAssembly.Module(original));
  const module = new WebAssembly.Module(packed);
  for (let i = 0; i < 2; i++) assert.deepEqual(instantiate(module), expected);
  assert.equal(packWasm(packed), null);
});

for (const option of ["importMemory", "passive", "overlap", "start", "scratch"]) {
  test("leave incompatible memory layout untouched: " + option, () => {
    const input = fixture({[option]: true});
    assert.ok(WebAssembly.validate(input));
    assert.equal(packWasm(input), null);
  });
}

test("restore differently spaced records and an unaligned final partial window", () => {
  const input = fixture();
  const page = input.indexOf(Buffer.from([0, 0, 0, 0, 124, 0, 0, 0]));
  assert.ok(page > 0);
  for (let i = 0; i < 8192; i++) {
    const stride = [20, 12, 48, 128][i >>> 11];
    input[page + i] = ((i % stride) * 113 + Math.floor(i / stride)) & 255;
  }
  const packed = packWasm(input);
  assert.ok(packed && WebAssembly.validate(packed));
  const init = bytes => Buffer.from(new WebAssembly.Instance(new WebAssembly.Module(bytes)).exports.memory.buffer);
  assert.deepEqual(init(packed), init(input));
});
