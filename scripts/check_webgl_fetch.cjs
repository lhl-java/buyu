// Run the exact Unity plug-in with a simulated Emscripten heap. Chrome checks the compiled version.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const next = () => new Promise(resolve => setImmediate(resolve));
const plugin = path.join(__dirname, "../buyu-client/Assets/Plugins/WebGL/BuyuFetch.jslib");
const lib = {};
const runtime = {
  LibraryManager: {library: lib}, mergeInto: Object.assign, UTF8ToString: ptr => ["", "/api", "session", "/art"][ptr],
  AbortController, Uint8Array, HEAPU8: new Uint8Array(16), setTimeout, clearTimeout
};
vm.runInNewContext(fs.readFileSync(plugin, "utf8"), runtime);
runtime.BuyuFetch = lib.$BuyuFetch;

async function test() {
  let incoming, signal;
  runtime.fetch = async (url, options) => {
    signal = options.signal;
    if (url === "/api") {
      assert.equal(options.method, "POST");
      assert.equal(options.headers.Authorization, "Bearer session");
      assert.equal(options.headers["Content-Type"], "application/json");
      await next();
      assert.deepEqual(Array.from(options.body), [123, 125]);
      return new Response(null, {status: 204});
    }
    assert.equal(url, "/art");
    assert.deepEqual(Object.keys(options.headers), []);
    return new Response(new ReadableStream({start(c) { incoming = c; }}));
  };
  runtime.HEAPU8.set([123, 125], 8);
  const api = lib.BuyuFetchStart(1, 8, 2, 2, 1);
  runtime.HEAPU8.fill(0);
  const cdn = lib.BuyuFetchStart(3, 0, -1, 0, 1);
  incoming.enqueue(Uint8Array.of(5, 0));
  await next();
  assert.equal(lib.BuyuFetchPoll(api), 204);
  assert.equal(lib.BuyuFetchSize(api), 0);
  lib.BuyuFetchRelease(api);
  assert.equal(lib.BuyuFetchPoll(cdn), 0);
  assert.equal(lib.BuyuFetchSize(cdn), 2);
  incoming.enqueue(Uint8Array.of(255, 42));
  incoming.close();
  await next();
  assert.equal(lib.BuyuFetchPoll(cdn), 200);
  runtime.HEAPU8 = new Uint8Array(32);
  lib.BuyuFetchCopy(cdn, 24);
  assert.deepEqual(Array.from(runtime.HEAPU8.slice(24, 28)), [5, 0, 255, 42]);
  lib.BuyuFetchRelease(cdn);

  for (const expected of [404, -1, -2, 0]) {
    runtime.fetch = async (url, options) => {
      signal = options.signal;
      if (expected > 0) return new Response(null, {status: expected});
      if (expected === -1) throw new Error("offline");
      return new Promise((resolve, reject) => signal.addEventListener("abort", () => reject(signal.reason)));
    };
    const id = lib.BuyuFetchStart(3, 0, -1, 0, expected === -2 ? 0 : 1);
    if (expected === -2) await new Promise(resolve => setTimeout(resolve, 15));
    await next();
    assert.equal(lib.BuyuFetchPoll(id), expected);
    lib.BuyuFetchRelease(id);
    if (expected === -2 || expected === 0) assert.ok(signal.aborted);
  }
  assert.deepEqual(Object.keys(runtime.BuyuFetch.requests), []);
  console.log("Fetch transport passed including concurrent API and CDN, heap growth, abort, timeout and failures");
}
test().catch(error => { console.error(error); process.exitCode = 1; });
