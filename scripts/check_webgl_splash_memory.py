"""Measure the full player's splash in cold Chrome contexts before the first CDN response."""
import argparse
import functools
import importlib.util
import json
import statistics
import threading
import time

from playwright.sync_api import sync_playwright

from build_city_packs import CONFIG, ROOT, THEMES

# Sample on growth as well as at regular intervals. The JS heap can include
# external buffers. Never sum these counters or label them as GPU/process RAM.
PROBE = """(() => {
  const m = window.__splashMemory = {grows: [], peak: 0, wasm: 0};
  const sample = () => { m.peak = Math.max(m.peak, performance.memory.usedJSHeapSize); };
  const grow = WebAssembly.Memory.prototype.grow;
  WebAssembly.Memory.prototype.grow = function(...args) {
    const value = grow.apply(this, args);
    m.grows.push(this.buffer.byteLength);
    m.wasm = this.buffer.byteLength;
    sample();
    return value;
  };
  for (const key of ['instantiate', 'instantiateStreaming']) {
    const orig = WebAssembly[key];
    WebAssembly[key] = async function(...args) {
      const result = await orig.apply(this, args);
      const memory = (result.instance || result).exports.memory;
      if (memory) m.wasm = memory.buffer.byteLength;
      sample();
      return result;
    };
  }
  setInterval(sample, 20);
})()"""


# A separate cold context instruments the actual Emscripten import. Do not
# include its proxy or stack-capture overhead in the three heap samples.
SCRATCH = """(() => {
  const events = window.__decoderArrays = [];
  for (const name of ["Int8Array", "Uint8Array", "Uint8ClampedArray", "Int16Array",
                      "Uint16Array", "Int32Array", "Uint32Array", "Float32Array",
                      "Float64Array", "ArrayBuffer"]) {
    const Type = window[name];
    window[name] = new Proxy(Type, {
      construct(target, args, constructAs) {
        const result = Reflect.construct(target, args, constructAs);
        if (result.byteLength && !ArrayBuffer.isView(args[0]) && typeof args[0] === "object") return result;
        if (result.byteLength && new Error().stack.includes("_BuyuBootDecode"))
          events.push([name, result.byteLength]);
        return result;
      }
    });
  }
})()"""


def measure(browser, base, output, decoder=False):
    with browser.new_context(viewport={"width": 1280, "height": 720}, service_workers="block") as context:
        page = context.new_page()
        page.add_init_script(PROBE)
        if decoder:
            page.add_init_script(SCRATCH)
        requests, errors = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda msg: errors.append(msg.text[:240])
                if msg.type == "error" or "Exception:" in msg.text else None)
        # Hold the CDN response until the screenshot. Do not count atlas or lobby textures.
        page.route("**/StreamingAssets/BuyuArt/**", lambda route: requests.append(route))
        page.goto(base + "/?mute=1&server=http://127.0.0.1:1")
        deadline = time.monotonic() + 90
        while not requests and not errors and time.monotonic() < deadline:
            page.wait_for_timeout(100)
        page.wait_for_timeout(900)
        sample = page.evaluate("window.__splashMemory")
        if any("/BuyuArt/runtime/" in r.request.url for r in requests):
            raise RuntimeError("Unexpected feature download during splash")
        if errors or not requests or not sample["wasm"] or not sample["peak"]:
            raise RuntimeError(f"Cannot measure Unity splash: {errors or sample}")
        page.screenshot(path=str(output))
        if decoder:
            arrays = page.evaluate("window.__decoderArrays")
            total = sum(byte_count for _, byte_count in arrays)
            print("Unity decoder scratch", arrays, "bytes", total)
            if not arrays or total > 307948:
                raise RuntimeError("Missing or oversized Unity decoder scratch")
            return {"arrays": arrays, "bytes": total}
        return sample


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--theme", choices=THEMES, default=json.loads(CONFIG.read_text("utf-8"))["default_theme"])
    parser.add_argument("--on-demand", action="store_true", help="Measure the complete split player")
    parser.add_argument("--check-decoder", action="store_true",
                        help="Trace typed arrays in the compiled BRG decoder using a fourth context")
    args = parser.parse_args()
    variant = "split-" if args.on_demand else ""
    player = ROOT / "dist" / ("webgl-" + variant + args.theme)
    if not (player / "index.html").is_file() or not any((player / "Build").glob("*.wasm.br")):
        raise SystemExit("Build the complete Unity WebGL player first")
    out = ROOT / "logs" / ("splash-" + variant + args.theme)
    out.mkdir(exist_ok=True, parents=True)
    spec = importlib.util.spec_from_file_location("preview", ROOT / "scripts/serve-webgl-local.py")
    preview = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preview)

    class Quiet(preview.BuyuWebGLHandler):
        def log_request(self, code="-", size="-"):
            if code != 200:
                super().log_request(code, size)

    handler = functools.partial(Quiet, directory=str(player))
    with preview.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with pw.chromium.launch(channel="chrome", headless=True, args=[
                "--enable-unsafe-swiftshader", "--autoplay-policy=user-gesture-required",
                "--enable-precise-memory-info",
            ]) as browser:
                base = f"http://127.0.0.1:{server.server_port}"
                results = [measure(browser, base, out / f"splash-{n}.png") for n in range(3)]
                if args.check_decoder:
                    sample = measure(browser, base, out / "decoder.png", decoder=True)
                    (out / "decoder.json").write_text(json.dumps(sample, indent=2) + "\n", "utf-8")
        finally:
            server.shutdown()
    (out / "memory.json").write_text(json.dumps(results, indent=2) + "\n", "utf-8")
    for key in ("wasm", "peak"):
        values = [r[key] for r in results]
        print(key, values, "median bytes", statistics.median(values))


if __name__ == "__main__":
    main()
