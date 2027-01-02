"""Run cold browser journeys against an isolated Go server and loopback CDN."""
import argparse
import functools
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from build_city_packs import CONFIG, ROOT, THEMES
from check_webgl_boot import SEA_X
from verify_city_packs import verify


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=THEMES, default=json.loads(CONFIG.read_text("utf-8"))["default_theme"])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sea", choices=(*SEA_X, "all"), default="all")
    mode.add_argument("--parallel", action="store_true", help="Keep one independent Chrome per sea live through firing")
    mode.add_argument("--route", choices=("codex", "shop", "panels", "orientation", "workshop", "blitz", "duel"))
    mode.add_argument("--proxy", type=Path, help="Check the Nginx or Caddy template with a local executable and openssl")
    parser.add_argument("--source", type=Path, default=ROOT, help="Workspace containing the corresponding art sources")
    parser.add_argument("--split-probe", type=Path, nargs=2, metavar=("WASM_SPLIT", "UNITY_WASM"),
                        help="Experiment in a disposable copy using Unity's wasm-split and its original .wasm[.br]")
    parser.add_argument("--on-demand", action="store_true", help="Check the optional split player")
    parser.add_argument("--retry-code", action="store_true", help="Simulate a damaged module before a valid retry")
    args = parser.parse_args()
    if args.retry_code and (not args.on_demand or args.sea == "all" or args.route or args.parallel or args.proxy):
        parser.error("--retry-code needs --on-demand and one direct --sea")
    if args.on_demand and args.split_probe:
        parser.error("The profiling probe needs the unsplit player")
    if args.split_probe and (args.sea == "all" or args.parallel or args.route or args.proxy):
        parser.error("--split-probe needs a single direct --sea")
    variant = "split-" if args.on_demand else ""
    player = ROOT / "dist" / ("webgl-" + variant + args.theme)
    cdn = ROOT / "dist" / ("cdn-" + variant + args.theme) / "BuyuArt"
    if not (player / "index.html").is_file() or not (cdn / "package-bootstrap.json").is_file():
        raise SystemExit("Build the matching WebGL player and local CDN first")
    boot = json.loads((cdn / "package-bootstrap.json").read_text("utf-8"))
    if boot["cdn_base_url"] or boot["default_theme"] != args.theme or boot["orientation"] == "portrait":
        raise SystemExit("Use a local CDN build with the matching theme and a landscape lobby")
    if args.split_probe:
        from probe_webgl_wasm import experiment
        return experiment(args, player, cdn, run)
    run(args, player, cdn)


def run(args, player, cdn, probe=None):
    spec = importlib.util.spec_from_file_location("preview", ROOT / "scripts/serve-webgl-local.py")
    preview = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preview)
    preview.CDN_ART_DIR = cdn
    class QuietPreview(preview.BuyuWebGLHandler):
        def log_request(self, code="-", size="-"):
            if code != 200:
                super().log_request(code, size)

    handler = functools.partial(QuietPreview, directory=str(player))
    server = ROOT / "buyu-fishing-server"
    target = server / "internal/server/buyu_webgl_local_test.go"
    if target.exists():
        raise SystemExit("Integration test path already exists in the server checkout")
    env = dict(os.environ, GAME_AUTH_MODE="sandbox", GAME_PAY_MODE="sandbox", BUYU_ENABLE_LOCAL_OLLAMA="0",
               BUYU_TEST_ROUTE=args.route or "direct")
    env.pop("BUYU_TEST_TLS_PROXY", None)
    env.pop("BUYU_TEST_BARRIER", None)
    if args.proxy:
        env["BUYU_TEST_TLS_PROXY"] = str(args.proxy.resolve(strict=True))
        env["BUYU_TEST_THEME"] = ("split-" if args.on_demand else "") + args.theme
    providers = json.loads((server / "config/free_llm_providers.json").read_text("utf-8"))
    for provider in providers["providers"]:
        env.pop(provider.get("api_key_env", ""), None)
    class PreviewServer(preview.ThreadingHTTPServer):
        # Four independent browser profiles open several HTTP/1.1 sockets each.
        request_queue_size = 128

    with PreviewServer(("127.0.0.1", 0), handler) as httpd, tempfile.TemporaryDirectory() as tmp:
        base = f"http://127.0.0.1:{httpd.server_port}"
        env["BUYU_TEST_BASE"] = base
        overlay = Path(tmp) / "overlay.json"
        overlay.write_text(json.dumps({"Replace": {str(target): str(ROOT / "scripts/webgl_local_test.go")}}),
                           encoding="utf-8")
        worker = threading.Thread(target=httpd.serve_forever, daemon=True)
        worker.start()
        try:
            verify(base + "/StreamingAssets/BuyuArt", args.source)
            env["BUYU_TEST_FIXTURE"] = tmp
            ready = Path(tmp) / "ready.json"
            command = ["go", "test", "-overlay=" + str(overlay), "-timeout=900s", "-count=1",
                       "-v", "-run=^TestBuyuWebGLBrowser$", "./internal/server"]
            with subprocess.Popen(command, env=env, cwd=server) as fixture:
                try:
                    deadline = time.monotonic() + 120
                    while not ready.is_file():
                        if fixture.poll() is not None or time.monotonic() > deadline:
                            raise SystemExit("Local battle server did not start")
                        time.sleep(0.1)
                    endpoints = json.loads(ready.read_text("utf-8"))
                    env["BUYU_TEST_DUEL"] = endpoints.get("duel", "")

                    def journey(sea):
                        subprocess.run([sys.executable, "-B", "scripts/check_webgl_boot.py",
                                        "--sea", sea, "--base", base, "--server", "http://" + endpoints["http"],
                                        "--timeout", "100", "--route", env["BUYU_TEST_ROUTE"],
                                        *(["--probe-dir", str(probe)] if probe else []),
                                        *(["--on-demand"] if args.on_demand else []),
                                        *(["--retry-code"] if args.retry_code else [])],
                                       env=env, cwd=ROOT, check=True, timeout=420)

                    if args.proxy:
                        subprocess.run([sys.executable, "-B", "scripts/check_webgl_proxy.py",
                                        env["BUYU_TEST_TLS_PROXY"], endpoints["http"], endpoints["ws"],
                                        endpoints["public"]], env=env, cwd=ROOT, check=True, timeout=420)
                    elif args.parallel:
                        env["BUYU_TEST_BARRIER"] = tmp
                        with ThreadPoolExecutor(max_workers=len(SEA_X)) as pool:
                            list(pool.map(journey, SEA_X))
                    else:
                        seas = SEA_X if args.sea == "all" else (args.sea,)
                        for sea in ("coral",) if args.route else seas:
                            journey(sea)
                finally:
                    (Path(tmp) / "done").touch()
                if fixture.wait() != 0:
                    raise SystemExit("Local battle server failed")
        finally:
            httpd.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
