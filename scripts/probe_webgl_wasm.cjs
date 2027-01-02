// Stage only a disposable player copy. Never use these results as a release size.
const fs = require("node:fs");
const path = require("node:path");
const zlib = require("node:zlib");
const {packWasm} = require("./webgl_wasm.cjs");

const [dir, source, phase] = process.argv.slice(2);
const file = name => path.join(dir, name);
const build = file("player/Build");
const names = fs.readdirSync(build).filter(name => name.endsWith(".wasm.br"));
if (names.length !== 1) throw Error("Expected one complete player");
const wasm = path.join(build, names[0]);
const loader = wasm.replace(/\.wasm\.br$/, ".loader.js");
const raw = name => fs.readFileSync(file(name));
const compressed = (bytes, quality = 11) => zlib.brotliCompressSync(bytes, {params: {
  [zlib.constants.BROTLI_PARAM_QUALITY]: quality,
  [zlib.constants.BROTLI_PARAM_LGWIN]: 24,
  [zlib.constants.BROTLI_PARAM_SIZE_HINT]: bytes.length,
}});

function install(bytes, quality) {
  const script = fs.readFileSync(loader, "utf8");
  if (script.match(/wasmFileSize:\d+/g)?.length !== 1) throw Error("Unknown loader");
  const data = compressed(bytes, quality);
  fs.writeFileSync(wasm, data);
  fs.writeFileSync(loader, script.replace(/wasmFileSize:\d+/, "wasmFileSize:" + bytes.length));
  return data.length;
}

if (phase === "prepare") {
  const bytes = fs.readFileSync(source);
  const original = source.endsWith(".br") ? zlib.brotliDecompressSync(bytes) : bytes;
  const current = zlib.brotliDecompressSync(fs.readFileSync(wasm));
  if (!current.equals(original) && !packWasm(original)?.equals(current)) {
    throw Error("Unity input and measured full player do not match");
  }
  fs.writeFileSync(file("original.wasm"), original, {flag: "wx"});
} else if (phase === "profile") {
  install(raw("instrumented.wasm"), 3);
} else if (phase === "split") {
  const main = raw("primary.wasm");
  const primary = install(packWasm(main) || main, 11);
  const secondary = compressed(raw("secondary.wasm"));
  fs.writeFileSync(path.join(build, "secondary.wasm.br"), secondary, {flag: "wx"});
  console.log("Experimental Brotli WASM bytes", {primary, secondary: secondary.length,
    combined: primary + secondary.length});
} else {
  throw Error("Invalid test stage");
}
