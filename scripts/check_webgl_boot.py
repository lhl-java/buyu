"""Smoke test the served, compressed Unity player in a disposable Chromium profile."""
import argparse
import json
import time
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

SEA_X = {"shallow": 330, "coral": 748, "deep": 1170, "palace": 1590}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8088")
    parser.add_argument("--server", default="http://127.0.0.1:8081")
    parser.add_argument("--channel", default="chrome")
    parser.add_argument("--timeout", type=int, default=180)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sea", choices=SEA_X, help="Enter this sea from the landscape lobby")
    mode.add_argument("--coral", dest="sea", action="store_const", const="coral")
    args = parser.parse_args()
    logs = Path(__file__).resolve().parents[1] / "logs"
    if args.sea and args.sea != "coral":
        logs /= args.sea
    logs.mkdir(exist_ok=True)
    errors, packages, console = [], [], []
    logged_in = False
    login_seconds = None
    block_bytes = 0
    frames = 0

    def on_frame(_):
        nonlocal frames
        frames += 1

    def observe(response):
        nonlocal logged_in, login_seconds, block_bytes
        path = urlsplit(response.url).path
        if response.status >= 400:
            errors.append(f"{response.status} {path}")
        if "/BuyuArt/" in path:
            packages.append(path.split("/BuyuArt/", 1)[1])
            if path.endswith(".bin"):
                block_bytes += int(response.headers.get("content-length", 0))
        if path.endswith(".br") and response.headers.get("content-encoding") != "br":
            errors.append("missing Brotli header " + path)
        if path.endswith(".wasm.br") and not response.headers.get("content-type", "").startswith("application/wasm"):
            errors.append("wrong WebAssembly MIME " + path)
        if path.endswith("/login") and response.ok and response.request.method == "POST":
            logged_in = response.json().get("code") == 0
            if logged_in and login_seconds is None:
                login_seconds = round(time.monotonic() - started, 3)

    base = args.base.rstrip("/")
    art = base + "/StreamingAssets/BuyuArt/"
    with urlopen(art + "theme_catalog.json", timeout=10) as reply:
        config = json.load(reply)
        theme = config["default_theme"]
        if args.sea and config["orientation"] == "portrait":
            raise SystemExit("--sea needs the landscape lobby")
    main_pack = "pack_" + theme + "_city_main.json"
    with urlopen(art + main_pack, timeout=10) as reply:
        blocks = {"blocks/" + b["sha256"] + ".bin": b["size"] for b in json.load(reply)["blocks"]}
    expected = set(blocks) | {main_pack, "theme_catalog.json", "city_pack_catalog.json"}

    def check_packages(stage):
        summary = (f"{stage}: login_s={login_seconds}, packages={len(packages)}, block_bytes={block_bytes}, "
                   f"missing={len(expected-set(packages))}, unexpected={len(set(packages)-expected)}, "
                   f"errors={len(errors)}, ws_frames={frames}")
        print(summary, flush=True)
        console.append(summary)
        if (not logged_in or errors or set(packages) != expected or len(packages) != len(expected)
                or block_bytes != sum(blocks.values())):
            raise SystemExit(f"{stage} failed. Inspect {logs.name}/webgl-browser.log")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, headless=True,
                                     args=["--enable-unsafe-swiftshader", "--autoplay-policy=user-gesture-required"])
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            def record(message):
                console.append(message.text)
                if message.type == "error" or "Exception:" in message.text:
                    errors.append(message.text)

            page.on("console", record)
            page.on("websocket", lambda ws: ws.on("framereceived", on_frame))
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("dialog", lambda d: (errors.append(d.message), d.dismiss()))
            page.on("response", observe)
            page.on("requestfailed", lambda r: errors.append(f"{r.failure} {urlsplit(r.url).path}"))
            started = time.monotonic()
            page.goto(base + "/?mute=1&server=" + quote(args.server, safe=""), timeout=90000)
            end = time.monotonic() + args.timeout
            while time.monotonic() < end and not logged_in and not errors:
                page.wait_for_timeout(500)
            page.wait_for_timeout(1500)
            for width, height in [(1024, 640), (1600, 720), (1280, 720)]:
                page.set_viewport_size({"width": width, "height": height})
                page.wait_for_timeout(350)
                for selector in ("canvas", "#unity-footer"):
                    box = page.locator(selector).first.bounding_box()
                    if (not box or min(box["x"], box["y"]) < -1 or
                            box["x"] + box["width"] > width + 1 or box["y"] + box["height"] > height + 1):
                        errors.append(f"{selector} outside {width}x{height}: {box}")
            page.screenshot(path=str(logs / "webgl-start.png"))
            check_packages("boot")
            if args.sea:
                canvas = page.locator("canvas").first.bounding_box()

                def click(x, y):
                    page.mouse.click(canvas["x"] + canvas["width"] * x / 1920,
                                     canvas["y"] + canvas["height"] * y / 1080, delay=180)

                def wait_until(ready):
                    deadline = time.monotonic() + args.timeout
                    while not ready() and not errors and time.monotonic() < deadline:
                        page.wait_for_timeout(250)
                    page.wait_for_timeout(1200)

                click(930, 745)
                page.wait_for_timeout(2400)
                page.screenshot(path=str(logs / "webgl-lobby.png"))
                check_packages("lobby")
                manifest = f"pack_{theme}_city_{args.sea}.json"
                click(SEA_X[args.sea], 734)
                wait_until(lambda: manifest in packages)
                page.screenshot(path=str(logs / "webgl-prompt.png"))
                expected.add(manifest)
                check_packages("before confirmation")
                with urlopen(art + manifest, timeout=10) as reply:
                    blocks.update({"blocks/" + b["sha256"] + ".bin": b["size"] for b in json.load(reply)["blocks"]})
                    expected.update(blocks)
                before = frames
                click(1098, 716)
                wait_until(lambda: frames - before >= 3 and expected.issubset(packages))
                page.screenshot(path=str(logs / "webgl-table.png"))
                check_packages(args.sea)
                if frames - before < 3:
                    raise SystemExit("Missing multiplayer WebSocket frames")
        finally:
            browser.close()
            (logs / "webgl-browser.log").write_text("\n".join(console + errors + packages), encoding="utf-8")


if __name__ == "__main__":
    main()
