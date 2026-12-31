// Repack the complete Unity streams. The decoded executable and data must be identical.
const fs = require("node:fs");
const path = require("node:path");
const zlib = require("node:zlib");
const crypto = require("node:crypto");

function repack(file, magic) {
  const original = fs.readFileSync(file);
  const raw = zlib.brotliDecompressSync(original);
  if (!raw.subarray(0, magic.length).equals(Buffer.from(magic))) {
    throw new Error("Unexpected Unity payload in " + file);
  }
  const result = zlib.brotliCompressSync(raw, {
    params: {
      [zlib.constants.BROTLI_PARAM_QUALITY]: 11,
      [zlib.constants.BROTLI_PARAM_LGWIN]: 24,
      [zlib.constants.BROTLI_PARAM_SIZE_HINT]: raw.length
    }
  });
  if (result.length < original.length) {
    const tmp = file + ".part";
    fs.writeFileSync(tmp, result, { flag: "wx" });
    try {
      if (!zlib.brotliDecompressSync(fs.readFileSync(tmp)).equals(raw)) {
        throw new Error("Brotli byte comparison failed for " + file);
      }
      fs.renameSync(tmp, file);
    } finally {
      if (fs.existsSync(tmp)) fs.unlinkSync(tmp);
    }
  }
  const digest = crypto.createHash("sha256").update(raw).digest("hex");
  console.log(path.basename(file), original.length, "->", fs.statSync(file).size, "raw SHA-256", digest);
}

const folder = process.argv[2];
for (const [suffix, magic] of [[".wasm.br", "\0asm\x01\0\0\0"], [".data.br", "UnityWebData1.0\0"]]) {
  const matches = fs.readdirSync(folder).filter(name => name.endsWith(suffix));
  if (matches.length !== 1) throw new Error("Expected exactly one " + suffix);
  repack(path.join(folder, matches[0]), magic);
}
