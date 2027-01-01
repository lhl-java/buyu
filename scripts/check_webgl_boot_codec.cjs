// node --test scripts/check_webgl_boot_codec.cjs
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {opaquePixels, encode, verify} = require("./webgl_boot.cjs");
const root = path.join(__dirname, "..");
const source = fs.readFileSync(path.join(root,
  "buyu-image/buyu-image/assets/ui/ui-fidelity-v4/loading-shell-empty.png"));
const plugin = fs.readFileSync(path.join(root, "buyu-client/Assets/Plugins/WebGL/BuyuBoot.jslib"), "utf8");

test("compare every RGB channel against the opaque original in Unity's bottom-up order", () => {
  const original = opaquePixels(source);
  assert.ok(original);
  const encoded = encode(original);
  verify(source, encoded, plugin);
  encoded[encoded.length - 1] ^= 1;
  assert.throws(() => verify(source, encoded, plugin), /Unexpected WebGL splash/);
});

test("keep alternative PNG layouts in the ordinary Unity image decoder", () => {
  const progress = fs.readFileSync(path.join(root, "buyu-image/buyu-image/assets/ui/hud/progress-fill.png"));
  assert.equal(opaquePixels(progress), null);
  verify(progress, progress, plugin);
  const changed = Buffer.from(source);
  changed[25] = 3;
  assert.equal(opaquePixels(changed), null);
  assert.throws(() => opaquePixels(source.subarray(0, 128)), /Truncated/);
});
