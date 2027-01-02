// Precompress only immutable harbor blocks with a measured transport saving.
// The uncompressed .bin and its SHA-256 remain the Unity content contract.
const fs = require("node:fs");
const path = require("node:path");
const z = require("node:zlib");
const {createHash} = require("node:crypto");

function compressHarbor(root) {
  const read = file => JSON.parse(fs.readFileSync(path.join(root, file), "utf8"));
  const {theme, blocks} = read("web-atlas.json");
  if (!/^[a-z_]+$/.test(theme)) throw Error("Unknown theme");
  const all = blocks.concat(read("pack_" + theme + "_city_main.json").blocks);
  let original = 0, transfer = 0;
  const compress = (bytes, quality) => z.brotliCompressSync(bytes, {params: {
    [z.constants.BROTLI_PARAM_QUALITY]: quality,
    [z.constants.BROTLI_PARAM_LGWIN]: 24,
    [z.constants.BROTLI_PARAM_SIZE_HINT]: bytes.length,
  }});
  for (const {sha256, size, portraitOnly} of all) {
    if (!/^[a-f0-9]{64}$/.test(sha256)) throw Error("Unexpected block name");
    const file = path.join(root, "blocks", sha256 + ".bin");
    const bytes = fs.readFileSync(file);
    if (bytes.length !== size || createHash("sha256").update(bytes).digest("hex") !== sha256) {
      throw Error("Harbor hash mismatch: " + sha256);
    }
    let cost = size;
    const sidecar = file + ".br";
    if (fs.existsSync(sidecar)) {
      const existing = fs.readFileSync(sidecar);
      if (existing.length >= size || !z.brotliDecompressSync(existing, {maxOutputLength: size}).equals(bytes)) {
        throw Error("Invalid Brotli variant: " + sha256);
      }
      cost = existing.length;
    } else if (compress(bytes, 4).length + 8192 < size) {
      const encoded = compress(bytes, 11);
      if (!z.brotliDecompressSync(encoded, {maxOutputLength: size}).equals(bytes)) {
        throw Error("Harbor decompression mismatch");
      }
      if (encoded.length < size) {
        fs.writeFileSync(sidecar, encoded, {flag: "wx"});
        cost = encoded.length;
      }
    }
    if (!portraitOnly) {
      original += size;
      transfer += cost;
    }
  }
  return {original, transfer, saving: original - transfer};
}

module.exports = {compressHarbor};
if (require.main === module) console.log("Landscape harbor bytes", compressHarbor(process.argv[2]));
