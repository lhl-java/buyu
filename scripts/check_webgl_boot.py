"""Smoke test the served, compressed Unity player in a disposable Chromium profile."""
import argparse
import json
import time
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8088")
    parser.add_argument("--server", default="http://127.0.0.1:8081")
    parser.add_argument("--channel", default="chrome")
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    logs = Path(__file__).resolve().parents[1] / "logs"
    logs.mkdir(exist_ok=True)
    errors, packages, console = [], [], []
    logged_in = False

    def observe(response):
        nonlocal logged_in
        path = urlsplit(response.url).path
        if response.status >= 400:
            errors.append(f"{response.status} {path}")
        if "/BuyuArt/" in path:
            packages.append(path.split("/BuyuArt/", 1)[1])
        if path.endswith("/login") and response.ok and response.request.method == "POST":
            logged_in = response.json().get("code") == 0

    base = args.base.rstrip("/")
    art = base + "/StreamingAssets/BuyuArt/"
    with urlopen(art + "theme_catalog.json", timeout=10) as reply:
        theme = json.load(reply)["default_theme"]
    main_pack = "pack_" + theme + "_city_main.json"
    with urlopen(art + main_pack, timeout=10) as reply:
        blocks = {"blocks/" + b["sha256"] + ".bin" for b in json.load(reply)["blocks"]}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, headless=True,
                                     args=["--enable-unsafe-swiftshader", "--autoplay-policy=user-gesture-required"])
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.on("console", lambda m: console.append(m.text))
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("dialog", lambda d: (errors.append(d.message), d.dismiss()))
            page.on("response", observe)
            page.on("requestfailed", lambda r: errors.append(f"{r.failure} {urlsplit(r.url).path}"))
            page.goto(base + "/?mute=1&server=" + quote(args.server, safe=""), timeout=90000)
            end = time.monotonic() + args.timeout
            while time.monotonic() < end and not logged_in and not errors:
                page.wait_for_timeout(500)
            page.wait_for_timeout(1500)
            page.screenshot(path=str(logs / "webgl-start.png"))
        finally:
            browser.close()
            (logs / "webgl-browser.log").write_text("\n".join(console + errors + packages), encoding="utf-8")
    expected = blocks | {main_pack, "theme_catalog.json", "city_pack_catalog.json"}
    print(f"login={logged_in}, packages={len(packages)}, missing={len(expected-set(packages))}, "
          f"unexpected={len(set(packages)-expected)}, errors={len(errors)}")
    if not logged_in or errors or set(packages) != expected or len(packages) != len(expected):
        raise SystemExit("Boot check failed. Inspect logs/webgl-browser.log")


if __name__ == "__main__":
    main()
