const fs = require("node:fs");
const path = require("node:path");
const zlib = require("node:zlib");
const crypto = require("node:crypto");

// Serialized into the staged Emscripten framework. Keep each module pair
// local to one instance, including when Chrome hosts multiple players.
async function installFeatureModule(primary, url, integrity, invalidate, host) {
  if (host.buyuFeatureState) throw Error("Duplicate Unity feature loader");
  let state = -1;
  let pending;
  const key = "buyu-restore-" + integrity;
  const storage = () => host.sessionStorage;
  const detach = () => {
    host.removeEventListener("error", onFault);
    host.removeEventListener("unhandledrejection", onFault);
  };
  // A path missed during profiling can trap on a missing indirect target.
  // Recover once with both matching modules before any Unity code runs.
  function onFault(event) {
    const error = event.error || event.reason;
    if (state === 1 || !(error instanceof WebAssembly.RuntimeError)) return;
    try {
      if (storage().getItem(key)) return;
      storage().setItem(key, "1");
      detach();
      host.location.reload();
    } catch {
      // Never loop if storage has been blocked by the browser.
    }
  }
  function load() {
    if (pending) return pending;
    state = 0;
    pending = (async () => {
      const controller = new AbortController();
      const timeout = host.setTimeout(() => controller.abort(), 45000);
      try {
        const response = await host.fetch(url, {
          integrity, signal: controller.signal, credentials: "same-origin"
        });
        if (!response.ok) throw Error("HTTP " + response.status);
        // Integrity covers the decompressed module. Prepare it in full before
        // attaching it to the imported memory and indirect function table.
        const module = await WebAssembly.compileStreaming(response);
        await WebAssembly.instantiate(module, {primary});
        invalidate();
        state = 1;
        detach();
        try { storage().removeItem(key); } catch {}
      } finally {
        host.clearTimeout(timeout);
      }
    })().catch(error => {
      state = -1;
      pending = null;
      throw error;
    });
    return pending;
  }
  host.buyuFeatureState = begin => {
    if (begin && state < 0) {
      load().catch(error => {
        console.warn("Buyu optional module unavailable", error);
        if (host.unityShowBanner) host.unityShowBanner("功能加载失败，请检查网络后重新点击", "warning");
      });
    }
    return state;
  };
  let recovery = false;
  try { recovery = storage().getItem(key) === "1"; } catch {}
  if (recovery) await load();
  else {
    host.addEventListener("error", onFault);
    host.addEventListener("unhandledrejection", onFault);
  }
}

function stageSplit(dir, cdn) {
  const read = name => fs.readFileSync(path.join(dir, name));
  const build = path.join(dir, "player", "Build");
  function locate(end) {
    const names = fs.readdirSync(build).filter(name => name.endsWith(end));
    if (names.length !== 1) throw Error("Expected one " + end);
    return path.join(build, names[0]);
  }
  const primary = read("primary.wasm"), secondary = read("secondary.wasm");
  const original = new WebAssembly.Module(read("original.wasm"));
  const first = new WebAssembly.Module(primary), second = new WebAssembly.Module(secondary);
  const imports = m => WebAssembly.Module.imports(m);
  const exports = m => WebAssembly.Module.exports(m);
  const entries = new Set(exports(first).map(i => i.kind + ":" + i.name));
  if (JSON.stringify(imports(original)) !== JSON.stringify(imports(first)) ||
      exports(original).some(i => !entries.has(i.kind + ":" + i.name)) ||
      !imports(second).length || imports(second).some(i =>
        i.module !== "primary" || !entries.has(i.kind + ":" + i.name))) {
    throw Error("Unexpected Binaryen module interface");
  }
  const digest = crypto.createHash("sha256").update(secondary).digest();
  const name = digest.toString("hex") + ".wasm.br";
  const url = "StreamingAssets/BuyuArt/runtime/" + name;
  const integrity = "sha256-" + digest.toString("base64");
  const runtime = path.join(cdn, "runtime");
  const loader = locate(".loader.js");
  const framework = locate(".framework.js.br");
  const wasm = locate(".wasm.br");
  const decode = file => zlib.brotliDecompressSync(fs.readFileSync(file));
  function replace(text, before, after) {
    if (text.split(before).length !== 2) throw Error("Unknown Unity runtime: " + before);
    return text.replace(before, () => after);
  }
  const input = decode(framework).toString("utf8");
  if (!input.includes("var wasmTableMirror=[]") || !input.includes("BuyuFeatureState")) {
    throw Error("Expected the staged Unity feature gate");
  }
  const marker = "var exports=receiveInstantiationResult(result)";
  const script = replace(input, marker, "await (" + installFeatureModule.toString() +
    ")(result.instance.exports," + JSON.stringify(url) + "," + JSON.stringify(integrity) +
    ",()=>{wasmTableMirror.length=0},globalThis);" + marker);
  const source = replace(fs.readFileSync(loader, "utf8"), "wasmFileSize:" + decode(wasm).length,
    "wasmFileSize:" + primary.length);
  function writeBr(file, data, quality) {
    const bytes = zlib.brotliCompressSync(data, {params: {
      [zlib.constants.BROTLI_PARAM_QUALITY]: quality,
      [zlib.constants.BROTLI_PARAM_LGWIN]: 24,
      [zlib.constants.BROTLI_PARAM_SIZE_HINT]: data.length,
    }});
    fs.writeFileSync(file, bytes);
    if (!decode(file).equals(data)) throw Error("Brotli mismatch");
    return bytes.length;
  }
  fs.mkdirSync(runtime, {recursive: true});
  const size = writeBr(path.join(runtime, name), secondary, 11);
  writeBr(framework, Buffer.from(script), 11);
  // The usual complete-player optimizer will repack this module and the data.
  writeBr(wasm, primary, 3);
  fs.writeFileSync(loader, source);
  console.log("Deferred code, compressed bytes", size, name);
}

module.exports = {installFeatureModule};
if (require.main === module) stageSplit(process.argv[2], process.argv[3]);
