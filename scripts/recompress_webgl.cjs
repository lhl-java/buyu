// Optimize the complete player. Pick only verified streams that reduce total transfer.
const fs = require("node:fs");
const path = require("node:path");
const zlib = require("node:zlib");
const crypto = require("node:crypto");
const {packData} = require("./webgl_metadata.cjs");
const {expandArchive} = require("./webgl_archive.cjs");
const {packWasm} = require("./webgl_wasm.cjs");

// An unchanged IL2CPP executable can take minutes to compress. A previous
// response is reusable only if it decodes to the entire current byte stream.
function previousStream(file, raw, limit) {
  if (!process.argv[3]) return null;
  const previous = path.join(process.argv[3], path.basename(file));
  try {
    const stat = fs.lstatSync(previous);
    if (!stat.isFile() || stat.size >= limit) return null;
    const bytes = fs.readFileSync(previous);
    if (zlib.brotliDecompressSync(bytes, {maxOutputLength: raw.length}).equals(raw)) {
      console.log("Reusing verified Brotli stream", path.basename(file));
      return bytes;
    }
  } catch (err) {
    if (err.code !== "ENOENT") console.warn("Skipping unusable previous stream", path.basename(file));
  }
  return null;
}

function options(raw) {
  return {
    params: {
      [zlib.constants.BROTLI_PARAM_QUALITY]: 11,
      [zlib.constants.BROTLI_PARAM_LGWIN]: 24,
      [zlib.constants.BROTLI_PARAM_SIZE_HINT]: raw.length
    }
  };
}

const compress = raw => zlib.brotliCompressSync(raw, options(raw));
const compressAsync = require("node:util").promisify(zlib.brotliCompress);

async function repack(file, magic) {
  const original = fs.readFileSync(file);
  const raw = zlib.brotliDecompressSync(original);
  if (!raw.subarray(0, magic.length).equals(Buffer.from(magic))) {
    throw new Error("Unexpected Unity payload in " + file);
  }
  // Start the independent baseline compression before running the metadata filter.
  const baseline = previousStream(file, raw, original.length) || compressAsync(raw, options(raw));
  let result;
  let patched;
  const script = file.replace(/\.(wasm|data)\.br$/, ".loader.js");
  const loader = fs.readFileSync(script, "utf8");
  if (file.endsWith(".wasm.br")) {
    const marker = "wasmFileSize:" + raw.length;
    const packed = loader.split(marker).length === 2 && packWasm(raw);
    const candidate = packed && (previousStream(file, packed, original.length) ||
      compressAsync(packed, options(packed)));
    result = await baseline;
    if (candidate) {
      const bytes = await candidate;
      const source = loader.replace(marker, "wasmFileSize:" + packed.length);
      const saved = Math.min(original.length, result.length) - bytes.length -
        (Buffer.byteLength(source) - Buffer.byteLength(loader));
      if (saved > 0) {
        if (!zlib.brotliDecompressSync(bytes).equals(packed)) throw new Error("Wasm byte comparison failed");
        console.log("Wasm initial memory repack net saving:", saved);
        patched = {script, source};
        result = bytes;
      }
    }
  } else {
    const expanded = expandArchive(raw);
    const filtered = packData(raw, loader, compress);
    const archive = expanded && packData(expanded, loader, compress);
    const engine = expanded && packData(expanded, loader, compress, true);
    result = await baseline;
    for (const candidate of [filtered, archive, engine]) {
      if (!candidate) continue;
      const overhead = Buffer.byteLength(candidate.loader) - Buffer.byteLength(loader);
      const saved = patched ? result.length + Buffer.byteLength(patched.source) -
        candidate.out.length - Buffer.byteLength(candidate.loader) :
        Math.min(original.length, result.length) - candidate.out.length - overhead;
      if (saved > 0) {
        console.log(candidate === engine ? "Engine and splash filters net saving:" :
                    candidate === archive ? "UnityFS additional saving:" :
                    "IL2CPP metadata net saving including loader:", saved);
        patched = {script, source: candidate.loader};
        result = candidate.out;
      }
    }
  }
  if (result.length < original.length) {
    const tmp = file + ".part";
    fs.writeFileSync(tmp, result, { flag: "wx" });
    try {
      if (!fs.readFileSync(tmp).equals(result)) throw new Error("Brotli write failed");
      if (patched) {
        // The selected filter verified the restored bytes or initial memory.
        // Only a complete staging directory is copied to local test output.
        fs.writeFileSync(patched.script, patched.source);
      } else if (!zlib.brotliDecompressSync(result).equals(raw)) {
        throw new Error("Brotli byte comparison failed for " + file);
      }
      fs.renameSync(tmp, file);
    } finally {
      if (fs.existsSync(tmp)) fs.unlinkSync(tmp);
    }
  }
  const digest = crypto.createHash("sha256").update(raw).digest("hex");
  console.log(path.basename(file), original.length, "->", fs.statSync(file).size, "Unity input SHA-256", digest);
}

async function main() {
  const folder = process.argv[2];
  for (const [suffix, magic] of [[".wasm.br", "\0asm\x01\0\0\0"], [".data.br", "UnityWebData1.0\0"]]) {
    const matches = fs.readdirSync(folder).filter(name => name.endsWith(suffix));
    if (matches.length !== 1) throw new Error("Expected exactly one " + suffix);
    await repack(path.join(folder, matches[0]), magic);
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
