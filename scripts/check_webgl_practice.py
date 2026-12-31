"""Test the actual small directory with neither a player nor a CDN mounted."""
import argparse
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from build_city_packs import ROOT, THEMES
from webgl_entry import MAX_BOOT, size


def check(folder, channel):
    if not (folder / "index.html").is_file() or (folder / "Build").exists():
        raise ValueError("Expected only the independent practice package")
    files = {"/" + p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    total = size(folder)
    if total > MAX_BOOT:
        raise ValueError(f"Practice package exceeds limit: {total}")

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_request(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(folder))) as server:
        base = f"http://127.0.0.1:{server.server_port}"
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel=channel)
                for width, height in [(1920, 1080), (1280, 800), (844, 390)]:
                    page = browser.new_page(viewport=dict(width=width, height=height), has_touch=True)
                    calls, errors = [], []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    # The two verified images are decoded from in-memory Blob URLs.
                    page.on("request", lambda r: None if r.url.startswith("blob:" + base + "/") else calls.append(r.url))
                    page.on("response", lambda r: r.ok or errors.append(str(r.status)))
                    page.goto(base)
                    page.locator("#practice[data-ready]").wait_for(timeout=20000)
                    if width == 1920:
                        page.screenshot(path=str(ROOT / "logs/practice-native.png"))
                    page.context.set_offline(True)
                    for count in range(1, 7):
                        target = page.locator("#aim")
                        target.tap()
                        if page.locator("#hits").inner_text() != f"{count} / 6":
                            raise RuntimeError("Touch streak failed")
                    for selector in ("#enter", "#range", "#advice"):
                        box = page.locator(selector).bounding_box()
                        if not box or any(box[axis] < -1 or box[axis] + box[length] > extent + 1
                                          for axis, length, extent in (("x", "width", width), ("y", "height", height))):
                            raise RuntimeError(f"{selector} outside {width}x{height}")
                    bad = [u for u in calls if not u.startswith(base + "/")
                           or urlsplit(u).path not in files | {"/"}]
                    if errors or bad or len(set(calls)) != len(calls):
                        raise RuntimeError((errors, bad, calls))
                    print(f"Offline practice {width}x{height} 6/6, {total:,} bytes, {len(calls)} requests")
                    page.close()

                page = browser.new_page()
                page.route("**/progress-fill.png", lambda route: route.fulfill(body=b"damaged"))
                page.goto(base)
                page.locator("#practice[data-failed]").wait_for(timeout=15000)
                if page.locator("#aim").is_visible() or page.evaluate("!!globalThis.buyuBootPng"):
                    raise RuntimeError("Damaged boot art was accepted")
                page.unroute("**/progress-fill.png")
                page.locator("#enter").click()
                page.locator("#practice[data-ready]").wait_for(timeout=15000)
                print("Corrupt bootstrap rejected, retry passed")
                page.close()

                # Simulate a deployed HTTPS origin. Serve the entry locally, with
                # no external requests or test certificates in the desktop profile.
                page = browser.new_page()
                origin = "https://buyu.invalid:8443"
                def local(route):
                    path = urlsplit(route.request.url).path
                    if route.request.url.startswith(origin + "/") and path in files | {"/"}:
                        route.fulfill(path=folder / (path[1:] or "index.html"))
                    else:
                        route.abort()
                page.route("**/*", local)
                page.goto(origin + "/?room=123456&server=unused&SERVER=unused#share")
                page.locator("#practice[data-ready]").wait_for(timeout=20000)
                actual = page.evaluate("Array.from(new URL(location.href).searchParams)")
                if actual != [["room", "123456"], ["server", origin]] or urlsplit(page.url).fragment != "share":
                    raise RuntimeError("HTTPS gateway or invitation URL mismatch")
                print("HTTPS gateway pinned to page origin, invitation retained")
                browser.close()
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", choices=THEMES, default="dao_q")
    parser.add_argument("--channel", default="chrome")
    args = parser.parse_args()
    check(ROOT / "dist" / ("practice-" + args.theme), args.channel)
