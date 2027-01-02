// node --test scripts/check_webgl_metadata.cjs
const test = require("node:test");
const assert = require("node:assert/strict");
const zlib = require("node:zlib");
const vm = require("node:vm");
const {packData, metadata, restoreMetadata} = require("./webgl_metadata.cjs");

const name = "Il2CppData/Metadata/global-metadata.dat";
const hook = "m.FS_createDataFile(f,null,h,!0,!0,!0)";
const compress = bytes => zlib.brotliCompressSync(bytes, {params: {[zlib.constants.BROTLI_PARAM_QUALITY]: 5}});

function fixture() {
  const count = 16000;
  const start = 32 + name.length;
  const archive = Buffer.alloc(start + 548 + count * 8);
  archive.write("UnityWebData1.0\0");
  archive.writeUInt32LE(start, 16);
  archive.writeUInt32LE(start, 20);
  archive.writeUInt32LE(archive.length - start, 24);
  archive.writeUInt32LE(name.length, 28);
  archive.write(name, 32);
  const file = archive.subarray(start);
  file.writeUInt32LE(0xfab11baf);
  file.writeUInt32LE(113, 4);
  file.writeUInt32LE(548, 8);
  file.writeUInt32LE(count * 8, 12);
  file.writeUInt32LE(count, 16);
  for (let i = 0; i < count; i++) {
    file.writeUInt32LE(i, 548 + i * 8);
    file.writeUInt32LE(count - i, 552 + i * 8);
  }
  return archive;
}

test("the injected loader passes the exact original bytes to the file system", () => {
  const raw = fixture();
  const {out, loader} = packData(raw, hook, compress);
  const encoded = zlib.brotliDecompressSync(out);
  assert.ok(!encoded.equals(raw));
  let calls = 0;
  function FS_createDataFile(path, parent, bytes) {
    assert.equal(path, name);
    assert.deepEqual(Buffer.from(bytes), metadata(raw));
    calls++;
  }
  for (const data of [encoded, raw]) {
    vm.runInNewContext(loader, {f: name, h: metadata(data), m: {FS_createDataFile}});
    assert.deepEqual(data, raw);
  }
  assert.equal(calls, 2);
});

test("unknown loaders and metadata versions stay unfiltered", () => {
  const raw = fixture();
  for (const template of ["", hook + hook]) assert.equal(packData(raw, template, compress), null);
  metadata(raw).writeUInt32LE(114, 4);
  assert.equal(packData(raw, hook, compress), null);
});

test("reject malformed file bounds, table lengths and encoding tags", () => {
  const data = fixture();
  data.writeUInt32LE(data.length, 24);
  assert.throws(() => metadata(data), /Invalid UnityWebData/);
  for (const [offset, value] of [[8, 0], [12, 0xffffff], [16, 0xc0000001], [16, 0x80000000]]) {
    const file = metadata(fixture());
    file.writeUInt32LE(0x31555942);
    file.writeUInt32LE(0x80000000 + 16000, 16);
    file.writeUInt32LE(value, offset);
    assert.throws(() => restoreMetadata(file), /Invalid metadata/);
  }
});

test("UnityFS 9 expansion preserves LZ4 runs, aligned block offsets and following WebData entries", () => {
  const {expandArchive} = require("./webgl_archive.cjs");
  const fs = Buffer.alloc(144);
  fs.write("UnityFS\0");
  fs.writeUInt32BE(9, 8);
  fs.write("1\0b\0", 12);
  fs.writeBigUInt64BE(144n, 16);
  fs.writeUInt32BE(62, 24);
  fs.writeUInt32BE(60, 28);
  fs.writeUInt32BE(0x243, 32);
  fs.set([0xf0, 45], 48); // Literal-only directory
  const info = fs.subarray(50, 110);
  info.writeUInt32BE(2, 16);
  info.writeUInt32BE(26, 20);
  info.writeUInt32BE(11, 24);
  info.writeUInt16BE(3, 28);
  info.writeUInt32BE(1, 38);
  info.writeUInt32BE(1, 42);
  info.writeBigUInt64BE(16n, 48);
  fs.set([0x1f, 120, 1, 0, 1, 0x50, 1, 2, 3, 4, 5], 112);
  fs[128] = 42;
  const raw = Buffer.alloc(57 + fs.length + 1);
  raw.write("UnityWebData1.0\0");
  for (const [i, n] of [57, 57, 144, 12].entries()) raw.writeUInt32LE(n, 16 + 4 * i);
  raw.write("data.unity3d", 32);
  raw.writeUInt32LE(201, 44);
  raw.writeUInt32LE(1, 48);
  raw.writeUInt32LE(1, 52);
  raw[56] = 65;
  fs.copy(raw, 57);
  raw[201] = 99;
  const output = expandArchive(raw);
  const body = output.subarray(57);
  assert.equal(output.readUInt32LE(44), 217);
  assert.equal(body.readBigUInt64BE(16), 160n);
  assert.equal(body.readBigUInt64BE(48 + 48), 32n);
  assert.deepEqual(body.subarray(112, 133), Buffer.alloc(21, 120));
  assert.deepEqual([...body.subarray(133, 138)], [1, 2, 3, 4, 5]);
  assert.equal(body[144], 42);
  assert.equal(output[217], 99);
  assert.equal(expandArchive(output), null);
  raw[57 + 114] = 0;
  assert.throws(() => expandArchive(raw), /Invalid LZ4 match/);
});

// The injected code must leave every byte intact, including file padding, gaps and other resources.
test("UnityFS color streams round trip through the browser restorer", () => {
  const {encodeEngine, restoreEngine} = require("./webgl_engine.cjs");
  const fs = Buffer.alloc(1024 * 1024);
  fs.write("UnityFS\0");
  fs.writeUInt32BE(9, 8);
  const name = 128;
  fs.write("Default-Skybox-Cubemap", name);
  fs.writeUInt32LE(128, name + 28);
  fs.writeUInt32LE(128, name + 32);
  fs.writeUInt32LE(524280, name + 112);
  fs.fill(Buffer.from([0, 1, 5, 255, 3, 240, 127, 59]), name + 116);
  const packed = Buffer.from(fs);
  const plan = encodeEngine(packed);
  assert.equal(plan[0], name + 116);
  assert.equal(plan.length, 1);
  assert.ok(!packed.equals(fs));
  const restore = vm.runInNewContext("(" + restoreEngine.toString() + ")", {Math, Uint8Array});
  restore(new Uint8Array(packed.buffer, packed.byteOffset, packed.length), ...plan);
  assert.ok(packed.equals(fs));
  assert.throws(() => restoreEngine(Buffer.alloc(8), 24), /skybox/);
  assert.throws(() => restoreEngine(Buffer.alloc(8), -1), /skybox/);
  fs.writeUInt32BE(10, 8);
  assert.equal(encodeEngine(fs), null);
});

test("mixed metadata predictors require an exact per-column map", () => {
  const file = metadata(fixture());
  file.writeUInt32LE(0x31555942);
  file.writeUInt32LE(0xc0000000 + 16000, 16);
  for (const plan of [{}, {8: "110"}, {8: "11200000"}]) {
    assert.throws(() => restoreMetadata(file, plan), /Invalid metadata/);
  }
  const table = file.subarray(548);
  table.fill(0);
  table.fill(1, 0, 2 * 16000);
  restoreMetadata(file, {8: "10000000"});
  assert.equal(table[8], 2);
  assert.equal(table[9], 1);
  assert.equal(table[8 * 255], 0);
});

test("restore v113 name ordinals, repeats, backward offsets and signatures with the shipped loader", () => {
  const data = fixture(), file = metadata(data);
  file.fill(0, 8);
  file.writeUInt32LE(548, 8);
  const count = 1500, names = 548, methods = 8192;
  function table(i, offset, bytes, rows) {
    file.writeUInt32LE(offset, i);
    file.writeUInt32LE(bytes, i + 4);
    file.writeUInt32LE(rows, i + 8);
  }
  table(32, names, 5000, 1000);
  for (let k = 0; k < 1000; k++) file.write(String(1000 + k) + "\0", names + k * 5);
  table(80, methods, count * 20, count);
  for (let k = 0; k < count; k++) {
    file.writeUInt32LE(((37 * k) % 1000) * 5, methods + k * 20);
    file.writeUInt32LE((k % 700) * 17, methods + k * 20 + 16);
  }
  const {out, loader} = packData(data, hook, compress);
  assert.match(loader, /"refs":\[\[80,0\],\[80,16\]\]/);
  const h = metadata(zlib.brotliDecompressSync(out));
  vm.runInNewContext(loader, {f: name, h, m: {FS_createDataFile() {}}});
  assert.deepEqual(h, file);
  // A new layout with a non-name sentinel must keep that column verbatim.
  file.writeUInt32LE(0xffffffff, methods);
  const fallback = packData(data, hook, compress);
  assert.match(fallback.loader, /"refs":\[\[80,16\]\]/);
  const bytes = metadata(zlib.brotliDecompressSync(fallback.out));
  vm.runInNewContext(fallback.loader, {f: name, h: bytes, m: {FS_createDataFile() {}}});
  assert.deepEqual(bytes, file);
});

test("reference reconstruction refuses a dictionary slot before its first use", () => {
  const file = metadata(fixture());
  file.writeUInt32LE(0x31555942, 0);
  file.writeUInt32LE(1, 548);
  assert.throws(() => restoreMetadata(file, {refs: [[8, 0]]}), /Invalid reference code/);
});

test("separate and restore simple glyph runs without changing the fallback font or padding", () => {
  const {encodeEngine, restoreEngine} = require("./webgl_engine.cjs");
  const archive = Buffer.alloc(700000);
  archive.write("UnityFS\0");
  archive.writeUInt32BE(9, 8);
  archive.write("Default-Skybox-Cubemap", 128);
  archive.writeUInt32LE(128, 156);
  archive.writeUInt32LE(128, 160);
  archive.writeUInt32LE(524280, 240);
  archive.write("LXGWWenKaiLite-Medium", 540000 - 92);
  archive.writeUInt32LE(10000, 540000 - 4);
  const font = archive.subarray(540000);
  font.writeUInt32BE(65536);
  font.writeUInt16BE(3, 4);
  const tables = [["head", 64, 54], ["loca", 128, 1028], ["glyf", 1200, 5120]];
  tables.forEach(([tag, start, size], i) => {
    font.write(tag, 12 + 16*i);
    font.writeUInt32BE(start, 20 + 16*i);
    font.writeUInt32BE(size, 24 + 16*i);
  });
  font.writeUInt16BE(1, 114);
  for (let i = 0; i < 256; i++) {
    const p = 1200 + 20*i;
    font.writeUInt32BE(20*(i+1), 132 + 4*i);
    font.writeUInt16BE(1, p);
    font.writeUInt16BE(1, p+10);
    font.set([0x0f, 1, i, 5, 9, i], p+14);
  }
  const filtered = Buffer.from(archive);
  const plan = encodeEngine(filtered);
  assert.equal(plan.length, 2);
  assert.notDeepEqual(filtered.subarray(541200), archive.subarray(541200));
  restoreEngine(filtered, ...plan);
  assert.deepEqual(filtered, archive);
  assert.throws(() => restoreEngine(filtered, plan[0], [541200, 580000, 0, 0, 0]), /outline/);
  font.writeInt16BE(-1, 1200);
  assert.equal(encodeEngine(archive).length, 1);
});

test("the archive loop reuses one bounded scratch array for metadata and skybox", () => {
  const engine = Buffer.alloc(540000);
  engine.write("UnityFS\0");
  engine.writeUInt32BE(9, 8);
  engine.write("Default-Skybox-Cubemap", 128);
  engine.writeUInt32LE(128, 156);
  engine.writeUInt32LE(128, 160);
  engine.writeUInt32LE(524280, 240);
  engine.fill(32, 244);
  const data = metadata(fixture()), title = "data.unity3d";
  const head = Buffer.alloc(44 + name.length + title.length);
  head.write("UnityWebData1.0\0");
  head.writeUInt32LE(head.length, 16);
  let p = 20, offset = head.length;
  for (const [key, bytes] of [[title, engine], [name, data]]) {
    head.writeUInt32LE(offset, p);
    head.writeUInt32LE(bytes.length, p + 4);
    head.writeUInt32LE(key.length, p + 8);
    head.write(key, p + 12);
    p += 12 + key.length;
    offset += bytes.length;
  }
  const raw = Buffer.concat([head, engine, data]);
  const {out, loader} = packData(raw, hook, compress, true);
  const bytes = zlib.brotliDecompressSync(out);
  const files = [[title, bytes.subarray(head.length, head.length + engine.length)], [name, metadata(bytes)]];
  const lengths = [];
  class Traced extends Uint8Array {
    constructor(n) { super(n); lengths.push(this.length); }
  }
  vm.runInNewContext("for(const [f,h] of files){" + loader + "}", {
    Uint8Array: Traced, files, m: {FS_createDataFile() {}}
  });
  assert.deepEqual(bytes, raw);
  assert.deepEqual(lengths, [524280]);
});
