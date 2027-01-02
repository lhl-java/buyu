// Unity can schedule finalizers at any point, including before the first
// button press. A browser trace alone cannot establish their reachability.
const fs = require("node:fs");
const path = require("node:path");
const {execFileSync} = require("node:child_process");

function inspect(file) {
  const module = new WebAssembly.Module(fs.readFileSync(file));
  const imports = WebAssembly.Module.imports(module);
  const stubs = Object.create(null);
  for (const item of imports) {
    if (item.kind !== "function") throw Error("Unexpected Unity import");
    (stubs[item.module] ??= Object.create(null))[item.name] = () => { throw Error("Unexpected start"); };
  }
  const exports = new WebAssembly.Instance(module, stubs).exports;
  return {memory: Buffer.from(exports.memory.buffer), table: exports.__indirect_function_table,
    imported: imports.length};
}

// Resolve the generated Il2CppCodeGenModule in this exact build, never by
// saved function IDs. Its first three wasm32 fields are name, count, pointers.
function finalizerSlots(folder, memory, cleanupTypes = new Set()) {
  const slots = new Set();
  for (const file of fs.readdirSync(folder).filter(f => f.endsWith("_CodeGen.c"))) {
    const source = fs.readFileSync(path.join(folder, file), "utf8");
    const list = /s_methodPointers\[(\d+)\]\s*=\s*\{([^}]*)\}/.exec(source);
    if (!list || !list[2].includes("_Finalize_m")) continue;
    const names = list[2].split(",").map(s => s.trim()).filter(Boolean);
    const name = /CodeGenModule\s*=\s*\{\s*"([^"]+)"/.exec(source)?.[1];
    if (!name || names.length !== Number(list[1])) throw Error("Unknown IL2CPP method list " + file);
    const key = Buffer.alloc(8), text = name + "\0", pointers = new Set();
    key.writeUInt32LE(names.length, 4);
    for (let p = memory.indexOf(text); p >= 0; p = memory.indexOf(text, p + 1)) {
      key.writeUInt32LE(p);
      for (let i = memory.indexOf(key); i >= 0; i = memory.indexOf(key, i + 1)) {
        if (i % 4 === 0) pointers.add(memory.readUInt32LE(i + 8));
      }
    }
    if (pointers.size !== 1) throw Error("Ambiguous code registration for " + name);
    const [base] = pointers;
    // TextGenerator.Finalize uses an interface call, absent from the
    // static direct-call graph. Include disposal slots of finalizable types.
    const types = new Set(names.filter(m => m.includes("_Finalize_m"))
      .map(m => m.split("_Finalize_m")[0]));
    for (const type of types) cleanupTypes.add(type);
    names.forEach((method, i) => {
      const match = /^(.+?)_(?:Finalize|System_IDisposable_Dispose|Dispose|Internal_Destroy)_m/.exec(method);
      if (match && types.has(match[1])) slots.add(memory.readUInt32LE(base + 4 * i));
    });
  }
  if (!slots.size || slots.has(0)) throw Error("Missing IL2CPP finalizer registrations");
  return slots;
}


// IL2CPP resolves native internal calls by name. Recover this toolchain's
// RegisterInternalCalls rows: i32.const name, i32.const table slot, call.
// The managed IDisposable target alone cannot free the native text generator.
function nativeCleanup(wasm, memory, types) {
  const slots = new Set();
  const strings = memory.toString("latin1");
  const pattern = /\0UnityEngine\.(?:\w+\.)*(\w+)::\w*(?:Destroy|Release|Cleanup|Dispose)\w*(?=\0)/g;
  let text = false;
  for (const match of strings.matchAll(pattern)) {
    if (!types.has(match[1])) continue;
    const name = match[0].slice(1);
    const key = [0x41];
    let address = match.index + 1;
    while (address >= 64) {
      key.push((address & 127) | 128);
      address >>>= 7;
    }
    const prefix = Buffer.from([...key, address, 0x41]);
    for (let i = wasm.indexOf(prefix); i >= 0; i = wasm.indexOf(prefix, i + 1)) {
      let slot = 0, shift = 0, p = i + prefix.length;
      while (p < wasm.length && shift < 28) {
        const b = wasm[p++];
        slot |= (b & 127) << shift;
        if (!(b & 128)) {
          if (!(b & 64) && wasm[p] === 0x10 && slot > 0) {
            slots.add(slot);
            if (name === "UnityEngine.TextGenerator::Internal_Destroy") text = true;
          }
          break;
        }
        shift += 7;
      }
    }
  }
  if (types.has("TextGenerator") && !text) throw Error("Missing native TextGenerator cleanup");
  return slots;
}

function dependencies(roots, profile, graph) {
  const edges = new Map();
  for (const [, from, to] of graph.matchAll(/"(\d+)" -> "(\d+)"; \/\/ call/g)) {
    if (!edges.has(+from)) edges.set(+from, []);
    edges.get(+from).push(+to);
  }
  if (!edges.size) throw Error("No Binaryen call graph");
  const keep = new Set(), todo = [...roots];
  while (todo.length) {
    const id = todo.pop();
    // The first eight bytes identify the original executable. Entries are
    // indexed by defined function, excluding imports. Stop at traced code.
    if (keep.has(id) || profile.readUInt32LE(8 + 4 * id)) continue;
    keep.add(id);
    for (const next of edges.get(id) || []) todo.push(next);
  }
  return [...keep].sort((a, b) => a - b);
}

function split(tool, folder) {
  const {memory, table, imported} = inspect("original.wasm");
  const types = new Set();
  const slots = finalizerSlots(folder, memory, types);
  const native = nativeCleanup(fs.readFileSync("original.wasm"), memory, types);
  for (const slot of native) slots.add(slot);
  console.log("Native cleanup entries:", native.size);
  const opt = path.join(path.dirname(tool), "wasm-opt" + path.extname(tool));
  const report = flag => execFileSync(opt, ["original.wasm", "--all-features", flag], {
    encoding: "utf8", windowsHide: true, maxBuffer: 96 * 1024 * 1024
  });
  const names = report("--print-function-map").trim().split(/\r?\n/);
  const profile = fs.readFileSync("front.profile");
  if (names.length - imported !== (profile.length - 8) / 4 ||
      names.slice(imported).some((row, i) => row !== (imported + i) + ":" + i))
    throw Error("Expected an unnamed Unity module matching the profile");
  const roots = [...slots].map(slot => {
    const index = Number(table.get(slot)?.name);
    if (!Number.isInteger(index) || index < imported || index >= names.length)
      throw Error("Unknown finalizer table entry " + slot);
    return index - imported;
  });
  const keep = dependencies(roots, profile, report("--print-call-graph"));
  const flags = [];
  if (keep.length) {
    fs.writeFileSync("finalizers.txt", keep.join("\n") + "\n");
    flags.push("--keep-funcs=@finalizers.txt");
  }
  execFileSync(tool, ["original.wasm", "--all-features", "--no-placeholders", "--profile=front.profile",
    ...flags, "-o1", "primary.wasm", "-o2", "secondary.wasm"], {stdio: "inherit", windowsHide: true});
  const primary = inspect("primary.wasm");
  for (const slot of slots) {
    if (!primary.table.get(slot)) throw Error("Deferred IL2CPP finalizer at " + slot);
  }
  console.log("Verified finalizer and disposal slots:", slots.size, "additional functions:", keep.length);
}

module.exports = {dependencies, finalizerSlots, nativeCleanup};
if (require.main === module) split(process.argv[2], process.argv[3]);
