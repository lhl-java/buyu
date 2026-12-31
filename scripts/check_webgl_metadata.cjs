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
