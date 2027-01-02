const test = require("node:test");
const assert = require("node:assert/strict");
const {installFeatureModule} = require("./webgl_split.cjs");
const done = () => new Promise(resolve => setImmediate(resolve));

function harness() {
  const responses = [], events = new Map(), store = new Map(), requests = [];
  const host = {
    reloads: 0, writes: 0, warns: 0, setTimeout, clearTimeout,
    sessionStorage: {getItem: k => store.get(k), setItem: (k, v) => store.set(k, v), removeItem: k => store.delete(k)},
    location: {reload: () => host.reloads++},
    addEventListener: (k, f) => events.set(k, f),
    removeEventListener: (k, f) => events.delete(k),
    fetch(url, options) {
      requests.push({url, options});
      return new Promise(resolve => responses.push(resolve));
    },
    unityShowBanner() { host.warns++; }
  };
  const start = () => installFeatureModule({}, "module.wasm.br", "sha256-mock", () => host.writes++, host);
  function serve(status = 200) {
    const wasm = Buffer.from([0, 97, 115, 109, 1, 0, 0, 0]);
    responses.shift()(new Response(wasm, {status, headers: {"Content-Type": "application/wasm"}}));
  }
  return {host, events, store, requests, start, serve};
}

test("waits for demand, coalesces downloads, retries and attaches only once", async () => {
  const {host, requests, start, serve} = harness();
  await start();
  const state = host.buyuFeatureState;
  assert.equal(state(0), -1);
  assert.equal(requests.length, 0);
  assert.equal(state(1), 0);
  assert.equal(state(1), 0);
  assert.equal(requests.length, 1);
  assert.equal(requests[0].options.integrity, "sha256-mock");
  serve(503);
  await done();
  assert.equal(state(0), -1);
  assert.equal(host.writes, 0);
  assert.equal(host.warns, 1);
  state(1);
  serve();
  for (let i = 0; i < 100 && !host.writes; i++) await new Promise(r => setTimeout(r, 5));
  assert.equal(state(0), 1);
  assert.equal(state(1), 1);
  assert.equal(host.writes, 1);
  assert.equal(requests.length, 2);
});

test("a missed path can synchronously require both modules on a single reload", async () => {
  const {host, events, store, start, serve} = harness();
  await start();
  const error = events.get("error");
  error({error: new Error("unrelated")});
  assert.equal(host.reloads, 0);
  error({error: new WebAssembly.RuntimeError("unreachable")});
  error({error: new WebAssembly.RuntimeError("unreachable")});
  assert.equal(host.reloads, 1);
  assert.equal(events.size, 0);
  delete host.buyuFeatureState;
  const ready = start();
  assert.equal(host.buyuFeatureState(0), 0);
  serve();
  await ready;
  assert.equal(host.buyuFeatureState(0), 1);
  assert.equal(store.size, 0);
  assert.equal(events.size, 0);
});
