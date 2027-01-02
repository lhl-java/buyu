const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");
const {dependencies, finalizerSlots, nativeCleanup} = require("./webgl_finalizers.cjs");

test("keep untraced direct callees, stop at traced functions and terminate cycles", () => {
  const profile = Buffer.alloc(8 + 4 * 5);
  profile.writeUInt32LE(123, 8 + 4 * 3);
  const graph = [
    '"0" -> "1"; // call',
    '"1" -> "2"; // call',
    '"2" -> "0"; // call',
    '"2" -> "3"; // call',
    '"3" -> "4"; // call'
  ].join("\n");
  assert.deepEqual(dependencies([0, 3], profile, graph), [0, 1, 2]);
  assert.throws(() => dependencies([5], profile, graph), RangeError);
  assert.throws(() => dependencies([0], profile, ""), /call graph/);
});

test("retain explicit and implicit Dispose only on finalizable classes, including null rows", t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "buyu-methods-"));
  t.after(() => {
    fs.unlinkSync(path.join(dir, "Example_CodeGen.c"));
    fs.rmdirSync(dir);
  });
  fs.writeFileSync(path.join(dir, "Example_CodeGen.c"),
    'static Il2CppMethodPointer s_methodPointers[6] = { NULL, Test_Finalize_mABC, Test_Init_mDEF, ' +
    'Test_System_IDisposable_Dispose_mAAA, Test_Dispose_mBBB, Another_Dispose_mCCC, };\n' +
    'const Il2CppCodeGenModule g_Example_CodeGenModule = { "Example.dll", 6, s_methodPointers };');
  const memory = Buffer.alloc(256);
  memory.write("Example.dll\0", 16);
  memory.writeUInt32LE(16, 64);
  memory.writeUInt32LE(6, 68);
  memory.writeUInt32LE(128, 72);
  assert.throws(() => finalizerSlots(dir, memory), /Missing/);
  memory.writeUInt32LE(321, 132);
  memory.writeUInt32LE(432, 136);
  memory.writeUInt32LE(543, 140);
  memory.writeUInt32LE(654, 144);
  memory.writeUInt32LE(765, 148);
  assert.deepEqual([...finalizerSlots(dir, memory)], [321, 543, 654]);
  memory.copy(memory, 100, 64, 76);
  memory.writeUInt32LE(140, 108);
  assert.throws(() => finalizerSlots(dir, memory), /Ambiguous/);
});

test("native text cleanup must be present even when its call is indirect", () => {
  const memory = Buffer.alloc(200);
  memory.write("UnityEngine.TextGenerator::Internal_Destroy\0", 92);
  const types = new Set(["TextGenerator"]);
  // Signed LEB: 92, 130. The slot belongs to a native registration call.
  const wasm = Buffer.from([0x41, 0xdc, 0, 0x41, 0x82, 1, 0x10, 4]);
  assert.deepEqual([...nativeCleanup(wasm, memory, types)], [130]);
  assert.throws(() => nativeCleanup(wasm.subarray(0, 6), memory, types), /Missing native/);
});
