// Unity estimates decoded Brotli length at twice Content-Length. When it
// guesses low, it holds a partial buffer plus chunks while allocating a second
// full-size array. Only the data archive has a known exact unpacked length.
const fs = require("node:fs");
const path = require("node:path");
const {brotliDecompressSync} = require("node:zlib");

function reserveData(build) {
  const entries = fs.readdirSync(build);
  const find = suffix => {
    const names = entries.filter(x => x.endsWith(suffix));
    if (names.length !== 1) throw Error("Expected exactly one " + suffix);
    return path.join(build, names[0]);
  };
  const file = find(".loader.js");
  const loader = fs.readFileSync(file, "utf8");
  const archive = brotliDecompressSync(fs.readFileSync(find(".data.br")));
  if (!archive.subarray(0, 16).equals(Buffer.from("UnityWebData1.0\0")) || archive.length > 536870912) {
    throw Error("Unrecognized Unity Web data");
  }
  const marker = 'l=function(e,t){if(!t)return 0;var t=e.headers.get("Content-Encoding")';
  if (loader.split(marker).length !== 2 || !loader.includes("m.readBodyWithProgress=function(a,i,s)") ||
      !loader.includes("e=x(m.dataUrl)")) throw Error("Unknown Unity response reader");
  // Preserve Unity's fallback for redirected / cached / unrelated responses
  // and let its original short/long body checks handle unexpected sizes.
  const reserve = 'l=e&&a.url===new URL(m.dataUrl,document.baseURI).href?' + archive.length + ':';
  fs.writeFileSync(file, loader.replace(marker, reserve + marker.substring(2)));
  console.log("Reserved Unity archive bytes", archive.length);
}

if (require.main === module) reserveData(process.argv[2]);
module.exports = {reserveData};
