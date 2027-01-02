// node --test scripts/check_webgl_boot_codec.cjs
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {opaquePixels, encode, verify} = require("./webgl_boot.cjs");
const root = path.join(__dirname, "..");
const source = fs.readFileSync(path.join(root,
  "buyu-image/buyu-image/assets/ui/ui-fidelity-v4/loading-shell-empty.png"));
const plugin = fs.readFileSync(path.join(root, "buyu-client/Assets/Plugins/WebGL/BuyuBoot.jslib"), "utf8");

test("compare every RGB channel against the opaque original in Unity's bottom-up order", () => {
  const original = opaquePixels(source);
  assert.ok(original);
  const encoded = encode(original);
  assert.equal(encoded.toString("ascii", 0, 4), "BRG3");
  verify(source, encoded, plugin);
  encoded[encoded.length - 1] ^= 1;
  assert.throws(() => verify(source, encoded, plugin), /Unexpected WebGL splash/);
});

test("keep alternative PNG layouts in the ordinary Unity image decoder", () => {
  const progress = fs.readFileSync(path.join(root, "buyu-image/buyu-image/assets/ui/hud/progress-fill.png"));
  assert.equal(opaquePixels(progress), null);
  verify(progress, progress, plugin);
  const changed = Buffer.from(source);
  changed[25] = 3;
  assert.equal(opaquePixels(changed), null);
  assert.throws(() => opaquePixels(source.subarray(0, 128)), /Truncated/);
});

test("reject truncated streams, invalid frequency tables and unsafe heap ranges", () => {
  const encoded = encode(opaquePixels(source));
  const src = 16, size = encoded.length, dst = src + size + 16;
  const heap = Buffer.alloc(dst + 1920 * 1080 * 3 + 16, 0xa5);
  heap.set(encoded, src);
  const lib = {};
  let scratch = 0;
  const context = {HEAPU8: heap, mergeInto: Object.assign, LibraryManager: {library: lib}, Math};
  for (const Type of [Uint8Array, Uint16Array, Uint32Array, Int8Array, Int16Array, Int32Array]) {
    context[Type.name] = class extends Type {
      constructor(length) {
        super(length);
        scratch += this.byteLength;
      }
    };
  }
  require("node:vm").runInNewContext(plugin, context);
  assert.equal(lib.BuyuBootDecode(src, size, dst, 1920, 1080), 1);
  // Symbols, ranges, three rows each of sample and prediction history.
  assert.ok(scratch > 0 && scratch <= 307948, "decoder scratch bytes: " + scratch);
  const decode = (start, length, out, width = 1920) => lib.BuyuBootDecode(start, length, out, width, 1080);
  assert.equal(decode(src, size, dst, 1919), 0);
  assert.equal(decode(src, 25615, dst), 0);
  assert.equal(decode(src, size, src + size - 1), 0);
  assert.equal(decode(src, size, dst + 17), 0);
  assert.equal(decode(src, size - 1, dst), 0);
  assert.deepEqual(heap.subarray(src, src + size), encoded);
  assert.ok(heap.subarray(dst - 16, dst).every(b => b === 0xa5));
  assert.ok(heap.subarray(-16).every(b => b === 0xa5));
  heap[src + 3] = 52;
  assert.equal(decode(src, size, dst), 0);
  heap[src + 3] = encoded[3];
  heap.writeUInt16LE(65535, src + 12);
  assert.equal(decode(src, size, dst), 0);
});
