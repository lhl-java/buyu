"""Two isolated Chrome journeys for measuring a possible Wasm split. No production hooks."""
import base64
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path


def experiment(args, player, cdn, run):
    tool, source = (path.resolve(strict=True) for path in args.split_probe)
    with tempfile.TemporaryDirectory(prefix="buyu-split-") as tmp:
        root = Path(tmp)
        copy = root / "player"
        shutil.copytree(player, copy)

        def stage(name):
            subprocess.run(["node", Path(__file__).with_suffix(".cjs"), root, source, name], check=True)

        def binaryen(*options):
            subprocess.run([tool, "original.wasm", "--all-features", *options], cwd=root,
                           env=dict(os.environ, BINARYEN_CORES="2"), check=True)

        stage("prepare")
        binaryen("--instrument", "-o", "instrumented.wasm")
        stage("profile")
        run(args, copy, cdn, root)
        if not (root / "lobby.profile").is_file():
            raise RuntimeError("Missing lobby profile")
        binaryen("--profile=lobby.profile", "-o1", "primary.wasm", "-o2", "secondary.wasm")
        stage("split")
        run(args, copy, cdn, root)
        print("Single-route split probe passed. No release artifact or size approval.")


def install(page, root):
    # Chrome instantiates both variants using the actual Unity loader. Missing a
    # profiled path must fail the journey instead of silently fetching early.
    page.add_init_script("""(() => {
        for (const key of ["instantiate", "instantiateStreaming"]) {
            const original = WebAssembly[key];
            WebAssembly[key] = async function(...args) {
                if (args[1]?.env) {
                    args[1]["placeholder.deferred"] = new Proxy({}, {get: (_, id) => () => {
                        const message = "Unexpected deferred function before lobby " + id;
                        console.error(message);
                        throw Error(message);
                    }});
                }
                const result = await original.apply(this, args);
                const exports = (result.instance || result).exports;
                if (exports.memory) window.__unityProbe = exports;
                return result;
            };
        }
    })()""")
    profile = not (root / "secondary.wasm").exists()

    # Profile both the synchronous button press and the suspended player
    # frames while its feature module is still pending.
    gated = (root / "measure-actions").exists()
    if gated:
        page.add_init_script("""globalThis.buyuFeatureState = begin => {
            if (begin) globalThis.__buyuHeld = true;
            return globalThis.__buyuResume ? 1 : 0;
        }""")

    def checkpoint(label):
        if not profile:
            if label == "lobby":
                length = page.evaluate("""async () => {
                    const response = await fetch("Build/secondary.wasm.br");
                    if (!response.ok) throw Error("Missing secondary WASM");
                    const data = await response.arrayBuffer();
                    await WebAssembly.instantiate(data, {primary: window.__unityProbe});
                    return data.byteLength;
                }""")
                if length != (root / "secondary.wasm").stat().st_size:
                    raise RuntimeError("Secondary module mismatch")
                print("Secondary module instantiated after lobby", flush=True)
            return

        encoded = page.evaluate("""() => {
            const e = window.__unityProbe;
            const size = e.__write_profile(0, 0);
            if (size < 12 || size > 4 * 1024 * 1024) throw Error("Unexpected profile size");
            const p = e.malloc(size);
            if (!p) throw Error("Profile allocation failed");
            try {
                e.__write_profile(p, size);
                let bytes = "";
                for (let i = 0; i < size; i += 8192) {
                    const part = new Uint8Array(e.memory.buffer, p + i, Math.min(size - i, 8192));
                    bytes += String.fromCharCode(...part);
                }
                return btoa(bytes);
            } finally {
                e.free(p);
            }
        }""")
        data = base64.b64decode(encoded, validate=True)
        # Binaryen profiles start with an eight-byte module fingerprint.
        stamps = [v for (v,) in struct.iter_unpack("<I", data[8:])]
        print(f"Profile {label}: {len(stamps) - stamps.count(0)}/{len(stamps)} functions", flush=True)
        (root / (label + ".profile")).write_bytes(data)
        if gated and label == "action":
            page.evaluate("globalThis.__buyuResume = true")

    return checkpoint
