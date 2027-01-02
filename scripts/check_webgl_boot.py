"""Smoke test the served, compressed Unity player in a disposable Chromium profile."""
import argparse
import json
import os
import time
import zlib
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from playwright.sync_api import sync_playwright
from webgl_entry import MAX_BOOT
from verify_city_packs import verify_web_atlas

SEA_X = {"shallow": 330, "coral": 748, "deep": 1170, "palace": 1590}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8088")
    parser.add_argument("--server", default="http://127.0.0.1:8081")
    parser.add_argument("--channel", default="chrome")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--route", choices=("direct", "codex", "shop", "panels", "orientation", "workshop", "blitz", "duel"), default="direct")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sea", choices=SEA_X, help="Enter this sea from the landscape lobby")
    mode.add_argument("--coral", dest="sea", action="store_const", const="coral")
    parser.add_argument("--probe-dir", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--on-demand", action="store_true")
    parser.add_argument("--retry-code", action="store_true")
    args = parser.parse_args()
    logs = Path(__file__).resolve().parents[1] / "logs"
    if args.on_demand:
        logs /= "wasm-retry" if args.retry_code else "wasm-demand"
    if args.probe_dir:
        logs /= "wasm-split" if (args.probe_dir / "secondary.wasm").exists() else "wasm-profile"
    barrier = os.environ.get("BUYU_TEST_BARRIER")
    if barrier:
        if not args.sea or args.route != "direct":
            parser.error("Parallel journeys require a direct sea entry")
        logs = logs / "parallel" / args.sea
    elif args.route != "direct":
        if args.sea != "coral":
            parser.error("Use --sea coral for a named test route")
        logs /= args.route
    elif args.sea and args.sea != "coral":
        logs /= args.sea
    logs.mkdir(parents=True, exist_ok=True)
    errors, packages, console = [], [], []
    logged_in = False
    login_seconds = None
    block_bytes = 0
    block_wire = 0
    frames = 0
    actions = []
    orientations = []
    requests = []
    player_files = {}
    entry_bytes = 0
    entering_player = False
    share = os.environ.get("BUYU_TEST_DUEL", "") if args.route == "duel" else ""
    join_room = None
    clock_start = None
    opening_balance = None

    login_player = None
    shots_sent = shots_confirmed = 0

    def on_frame(raw, sent=False):
        nonlocal frames, shots_sent, shots_confirmed
        if not sent:
            frames += 1
        # One Muduo envelope per binary WS message. Inspect only shot traffic,
        # never log or persist the connection ticket.
        kind = b"fishing.FishingFireRequest\0" if sent else b"fishing.FishingFireBroadcast\0"
        if not isinstance(raw, bytes) or raw[8:8 + len(kind)] != kind:
            return
        if (int.from_bytes(raw[:4], "big") != len(raw) - 4 or int.from_bytes(raw[4:8], "big") != len(kind)
                or int.from_bytes(raw[-4:], "big") != zlib.adler32(raw[4:-4])):
            errors.append("bad firing envelope")
            return
        if sent:
            shots_sent += 1
            return
        if not shots_sent or not login_player:
            return
        # Go encodes room, optional seat, player and bullet as leading varints.
        # Match the logged-in player so an AI seat cannot satisfy this check.
        payload = iter(raw[8 + len(kind):-4])
        fields = {}
        for tag in payload:
            if tag not in (8, 16, 24, 32):
                break
            value = 0
            for shift in range(0, 70, 7):
                part = next(payload, None)
                if part is None:
                    errors.append("truncated firing broadcast")
                    return
                value |= (part & 127) << shift
                if part < 128:
                    break
            fields[tag >> 3] = value
        if fields.get(3) == login_player and fields.get(4):
            shots_confirmed += 1

    module_path = "/StreamingAssets/BuyuArt/runtime/"
    def runtime_requests():
        return [item for item in requests if item.startswith(module_path)]

    def observe(response):
        nonlocal logged_in, login_seconds, block_bytes, block_wire, login_player
        nonlocal share, join_room, clock_start, opening_balance, entry_bytes
        path = urlsplit(response.url).path
        if not entering_player and response.url.startswith(base + "/"):
            entry_bytes += int(response.headers.get("content-length", 0))
        if response.status >= 400:
            errors.append(f"{response.status} {path}")
        if path.startswith(module_path) and args.on_demand:
            if not path.endswith(".wasm.br"):
                errors.append("Unexpected runtime path " + path)
        elif "/BuyuArt/" in path:
            packages.append(path.split("/BuyuArt/", 1)[1])
            if path.endswith(".bin"):
                wire = int(response.headers.get("content-length", 0))
                block_wire += wire
                if response.headers.get("content-encoding") == "br":
                    import hashlib
                    decoded = response.body()
                    if not path.endswith("/" + hashlib.sha256(decoded).hexdigest() + ".bin") or wire <= 0:
                        errors.append("corrupt compressed block " + path)
                    block_bytes += len(decoded)
                else:
                    block_bytes += wire
        if args.retry_code and path.startswith(module_path) and len(runtime_requests()) == 1:
            return
        if path.endswith(".br") and response.headers.get("content-encoding") != "br":
            errors.append("missing Brotli header " + path)
        if "/Build/" in path:
            if path in player_files:
                errors.append("duplicate player request " + path)
            player_files[path] = int(response.headers.get("content-length", 0))
        if path.endswith(".wasm.br") and not response.headers.get("content-type", "").startswith("application/wasm"):
            errors.append("wrong WebAssembly MIME " + path)
        if path.endswith("/login") and response.ok and response.request.method == "POST":
            profile = response.json()
            logged_in = profile.get("code") == 0
            if logged_in and join_room is None:
                login_player = int(profile.get("player_id") or (profile.get("profile") or {}).get("player_id") or 0)
                opening_balance = (profile.get("profile") or {}).get("coins")
            if logged_in and login_seconds is None:
                login_seconds = round(time.monotonic() - started, 3)
        if (args.route == "orientation" and path.endswith("/api/player/tutorial")
                and response.request.method == "POST"):
            requested = (response.request.post_data_json or {}).get("orientation")
            if requested:
                body = response.json()
                if body.get("code") != 0 or (body.get("profile") or {}).get("preferred_orientation") != requested:
                    errors.append("server did not persist " + requested)
                orientations.append(requested)
        if response.request.method != "POST" or args.route in ("direct", "codex", "shop", "panels", "orientation"):
            return
        action = path.rsplit("/", 1)[-1]
        if action not in ("save", "preview-code", "join-code", "start", "settle"):
            return
        actions.append(action)
        data = response.json()
        if data.get("code") != 0:
            errors.append(f"{action} rejected")
            return
        if action == "save":
            share = data.get("template_code", "")
            if not share.startswith("WK") or len(share) != 6:
                errors.append("missing workshop code")
        if action in ("preview-code", "join-code"):
            # Unity may stream the upload so Chromium exposes no request body.
            # Also check the server's workshop receipt and duel challenger below.
            submitted = response.request.post_data_json
            if submitted is not None and submitted.get("share_code") != share:
                errors.append("wrong share code")
            if action == "join-code" and args.route == "workshop" and share not in data.get("message", ""):
                errors.append("joined a different workshop")
            kind = "seed_duel" if args.route == "duel" else "workshop"
            if data.get("share_kind") != kind or data.get("sea_zone") != 2:
                errors.append("wrong share destination")
        if action in ("start", "join-code"):
            join_room = data.get("room_id")
            clock_start = time.monotonic()
            if not join_room or data.get("duration_sec") != (0 if args.route == "workshop" else 90):
                errors.append("missing assignment or wrong match duration")
        if action == "settle":
            code = data.get("duel_code", "")
            result = data.get("result", {})
            if (result.get("room_id") != join_room or not code.startswith("PK") or len(code) != 6
                    or code == share or code != result.get("duel_code") or result.get("challenger_name") != "出题人"):
                errors.append("challenge continuation is not bound to the played room")
            if clock_start is None or time.monotonic() - clock_start < 89:
                errors.append("premature settlement")
            score = result.get("final_score")
            target = result.get("target_score")
            credit = result.get("leisure_reward_coins")
            balance = (data.get("profile") or {}).get("coins")
            # The fixture issues a challenge from a zero-catch, minimum-score seat.
            if (target != 100 or not isinstance(score, int) or score < 100 or
                    result.get("beat_challenger") != (score > target) or
                    credit != (2600 if score > target else 1800) or
                    opening_balance is None or balance != opening_balance + credit):
                errors.append("duel score or wallet credit mismatch")
            print(f"duel score={score}, target={target}, credit={credit}, wallet={opening_balance}->{balance}",
                  flush=True)

    base = args.base.rstrip("/")
    art = base + "/StreamingAssets/BuyuArt/"
    with urlopen(art + "theme_catalog.json", timeout=10) as reply:
        config = json.load(reply)
        theme = config["default_theme"]
        if args.sea and config["orientation"] == "portrait":
            raise SystemExit("--sea needs the landscape lobby")
    main_pack = "pack_" + theme + "_city_main.json"
    with urlopen(art + main_pack, timeout=10) as reply:
        main_blocks = json.load(reply)["blocks"]
        blocks = {"blocks/" + b["sha256"] + ".bin": b["size"] for b in main_blocks
                  if config["orientation"] == "portrait" or not b.get("portraitOnly")}
        portrait_blocks = {"blocks/" + b["sha256"] + ".bin": b["size"] for b in main_blocks
                           if b.get("portraitOnly")}
    if args.route == "orientation" and (config["orientation"] != "both" or not portrait_blocks):
        raise SystemExit("--route orientation needs the dual-orientation player and deferred portrait UI")
    atlas = verify_web_atlas(art, theme)
    if set(blocks) & set(atlas):
        raise ValueError("atlas overlaps a PNG block")
    blocks.update(atlas)
    expected = set(blocks) | {main_pack, "theme_catalog.json", "city_pack_catalog.json"}

    def check_packages(stage):
        summary = (f"{stage}: login_s={login_seconds}, packages={len(packages)}, block_bytes={block_bytes}, "
                   f"missing={len(expected-set(packages))}, unexpected={len(set(packages)-expected)}, "
                   f"errors={len(errors)}, ws_frames={frames}, art_wire={block_wire}")
        print(summary, flush=True)
        console.append(summary)
        if args.on_demand:
            modules = runtime_requests()
            count = 0 if stage in ("boot", "lobby") else (2 if args.retry_code else 1)
            if len(modules) != count or len(set(modules)) > 1:
                raise SystemExit(f"{stage}: expected {count} deferred requests, got {modules}")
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
                if args.retry_code and "integrity" in message.text.lower() and "/BuyuArt/runtime/" in message.text:
                    return
                if message.type == "error" or any(marker in message.text for marker in (
                        "Exception:", "GL_OUT_OF_MEMORY", "GL_CONTEXT_LOST_KHR", "CONTEXT_LOST_WEBGL")):
                    errors.append(message.text)

            page.on("console", record)
            def watch_socket(ws):
                ws.on("framereceived", on_frame)
                ws.on("framesent", lambda data: on_frame(data, sent=True))

            page.on("websocket", watch_socket)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("dialog", lambda d: (errors.append(d.message), d.dismiss()))
            page.on("response", observe)
            page.on("request", lambda r: requests.append(urlsplit(r.url).path))
            def failed_request(request):
                path = urlsplit(request.url).path
                if args.retry_code and path.startswith(module_path) and len(runtime_requests()) == 1:
                    return
                errors.append(f"{request.failure} {path}")

            page.on("requestfailed", failed_request)
            if args.retry_code:
                def damage_once(route):
                    # Send a valid WebAssembly response with a mismatched integrity hash.
                    if len(runtime_requests()) == 1:
                        route.fulfill(status=200, body=b"\0asm\1\0\0\0", content_type="application/wasm")
                    else:
                        route.continue_()
                page.route("**/BuyuArt/runtime/*.wasm.br", damage_once)
            def synchronize(stage):
                if not barrier:
                    return
                root = Path(barrier)
                (root / f"{stage}-{args.sea}").touch(exist_ok=False)
                deadline = time.monotonic() + args.timeout
                while not all((root / f"{stage}-{sea}").exists() for sea in SEA_X):
                    if errors or time.monotonic() >= deadline:
                        raise SystemExit(f"{args.sea} failed waiting for all browsers at {stage}")
                    page.wait_for_timeout(150)
                if stage == "start":
                    return
                renderer = page.locator("canvas").first.evaluate("""canvas => {
                    const gl = canvas.getContext('webgl2')
                    if (!gl || gl.isContextLost()) return null
                    const info = gl.getExtension('WEBGL_debug_renderer_info')
                    return gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER)
                }""")
                if not renderer:
                    raise SystemExit(f"{args.sea} lost WebGL at {stage}")
                print(f"parallel {stage} {args.sea} {renderer}", flush=True)

            synchronize("start")
            started = time.monotonic()
            if args.probe_dir:
                from probe_webgl_wasm import install
                checkpoint = install(page, args.probe_dir)
            page.goto(base + "/?mute=1&server=" + quote(args.server, safe=""), timeout=90000)
            practice = page.locator("#practice")
            has_practice = practice.count() > 0
            if has_practice:
                page.locator("#practice[data-ready]").wait_for(timeout=30000)
                ready_seconds = time.monotonic() - started
                page.screenshot(path=str(logs / "webgl-practice.png"))
                page.locator("#aim").click()
                page.mouse.click(100, 300)
                if page.locator("#hits").inner_text() != "0 / 6":
                    errors.append("miss did not end the streak")
                for n in range(1, 7):
                    page.locator("#aim").click()
                    if page.locator("#hits").inner_text() != f"{n} / 6":
                        errors.append("missing hit")
                if (logged_in or frames or errors or packages or player_files or
                        any(p.startswith(("/Build/", "/api/", "/StreamingAssets/")) for p in requests)):
                    raise SystemExit("Unexpected traffic before player consent " + str(errors))
                if not 0 < entry_bytes <= MAX_BOOT:
                    raise SystemExit(f"Invalid pre-consent transfer size {entry_bytes}")
                print(f"Practice 6/6 ready_s={ready_seconds:.3f}, observed {entry_bytes:,} bytes, "
                      "no player, art package, account or room activity", flush=True)
                entering_player = True
                started = time.monotonic()
                page.locator("#enter").click()
                practice.wait_for(state="detached", timeout=90000)
            end = time.monotonic() + args.timeout
            while time.monotonic() < end and not logged_in and not errors:
                page.wait_for_timeout(500)
            page.wait_for_timeout(1500)
            if not any(f"[Buyu] WebGL atlas {theme} icons=" in line for line in console):
                errors.append("Unity did not register both SpriteAtlas V2 assets")
            if len(player_files) != 4 or not all(player_files.values()):
                errors.append("incomplete Unity payload")
            if has_practice:
                if (not page.evaluate("globalThis.buyuBootPng?.every(x => x === null)") or
                        any(requests.count("/" + p) != 1 for p in ("loading-shell-empty.png", "progress-fill.png"))):
                    errors.append("Unity did not reuse both entry PNGs")
                print(f"Unity payload after consent {sum(player_files.values()):,} bytes", flush=True)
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
            if args.probe_dir:
                checkpoint("boot")
            if args.sea:
                canvas = page.locator("canvas").first.bounding_box()

                holding = bool(args.probe_dir and (args.probe_dir / "measure-actions").exists())
                armed = False

                def click(x, y):
                    nonlocal armed
                    page.mouse.click(canvas["x"] + canvas["width"] * x / 1920,
                                     canvas["y"] + canvas["height"] * y / 1080, delay=180)

                    if armed:
                        armed = False
                        if holding:
                            page.wait_for_function("globalThis.__buyuHeld === true", timeout=8000)
                            page.wait_for_timeout(600)
                            checkpoint("action")
                        if args.retry_code:
                            page.wait_for_function("globalThis.buyuFeatureState(0) === -1", timeout=8000)
                            page.wait_for_timeout(500)
                            if len(runtime_requests()) != 1 or set(packages) != expected:
                                raise SystemExit("Bad secondary activated or fetched other resources")
                            click(x, y)
                        if args.on_demand:
                            page.wait_for_function("globalThis.buyuFeatureState(0) === 1", timeout=60000)

                def wait_until(ready):
                    deadline = time.monotonic() + args.timeout
                    while not ready() and not errors and time.monotonic() < deadline:
                        page.wait_for_timeout(250)
                    page.wait_for_timeout(1200)

                if holding or (args.on_demand and (barrier or args.retry_code)):
                    # Focus handlers are indirect calls from Emscripten. Exercise
                    # these before the first feature, including loss of an active
                    # pointer. The lobby check must still see no deferred requests.
                    page.mouse.move(canvas["x"] + 40, canvas["y"] + 80)
                    page.mouse.down()
                    page.wait_for_timeout(240)
                    page.evaluate("window.dispatchEvent(new Event('blur'))")
                    page.wait_for_timeout(450)
                    page.mouse.up()
                    page.evaluate("window.dispatchEvent(new Event('focus'))")
                    page.wait_for_timeout(450)
                    page.keyboard.press("ArrowRight")
                    page.wait_for_timeout(350)
                    if errors or runtime_requests():
                        raise SystemExit("Unity focus recovery failed before the first feature")
                click(930, 745)
                page.wait_for_timeout(2400)
                page.screenshot(path=str(logs / "webgl-lobby.png"))
                check_packages("lobby")
                synchronize("lobby")
                armed = holding or args.on_demand
                if args.probe_dir:
                    checkpoint("lobby")
                panels = {
                    "codex": [("codex", 644, 950)],
                    "shop": [("shop", 1271, 950)],
                    "orientation": [("settings", 1856, 55)],
                    "panels": [("rooms", 1668, 55), ("signin", 1117, 950), ("friends", 1432, 950),
                               ("ranking", 1590, 950),
                               ("bag", 803, 950), ("settings", 1856, 55)],
                }
                shared = set()
                portraits, welcome = set(), set()
                for key, x, y in panels.get(args.route, []):
                    # First cancel the prompt. Reopening must reuse the pinned manifest.
                    feature = f"pack_feature_{key}.json"
                    click(x, y)
                    wait_until(lambda: feature in packages)
                    expected.add(feature)
                    check_packages(f"{key} before confirmation")
                    click(820, 716)
                    page.wait_for_timeout(800)
                    check_packages(f"{key} cancelled")
                    click(x, y)
                    page.wait_for_timeout(800)
                    with urlopen(art + feature, timeout=10) as reply:
                        payload = {"blocks/" + b["sha256"] + ".bin": b["size"] for b in json.load(reply)["blocks"]}
                    overlap = set(payload) & set(blocks)
                    reuse = {"friends": welcome, "ranking": portraits}.get(key, set())
                    if not payload or overlap != reuse:
                        raise SystemExit(f"{key} payload missing or loaded before confirmation")
                    if key == "signin":
                        welcome = set(payload)
                    if key == "friends":
                        portraits = set(payload) - welcome
                        if len(portraits) != 14:
                            raise SystemExit("Missing selectable portraits")
                    if key in ("codex", "shop", "rooms"):
                        shared.update(payload)
                    blocks.update(payload)
                    expected.update(payload)
                    click(1098, 716)
                    wait_until(lambda: expected.issubset(packages))
                    page.screenshot(path=str(logs / f"webgl-{key}.png"))
                    check_packages(f"{key} mounted")
                    if args.route == "orientation":
                        def check_orientation(stage, portrait, saved):
                            box = page.locator("canvas").first.bounding_box()
                            ratio = 9 / 16 if portrait else 16 / 9
                            page.screenshot(path=str(logs / f"webgl-{stage}.png"))
                            if (not box or abs(box["width"] - box["height"] * ratio) > 2
                                    or min(box["x"], box["y"]) < -1
                                    or box["x"] + box["width"] > 1281 or box["y"] + box["height"] > 721):
                                raise SystemExit(f"{stage} wrong canvas: {box}")
                            if orientations != saved:
                                raise SystemExit(f"{stage} unexpected preference writes: {orientations}")
                            check_packages(stage)

                        # Cancel once. The landscape settings panel must remain usable.
                        click(1506, 366)
                        page.wait_for_timeout(1000)
                        check_orientation("portrait-prompt", False, [])
                        click(820, 716)
                        page.wait_for_timeout(1000)
                        check_orientation("portrait-cancelled", False, [])
                        click(1506, 366)
                        page.wait_for_timeout(1000)
                        check_orientation("portrait-retry", False, [])
                        blocks.update(portrait_blocks)
                        expected.update(portrait_blocks)
                        click(1098, 716)
                        wait_until(lambda: expected.issubset(packages) and orientations)
                        check_orientation("portrait-mounted", True, ["portrait"])
                        # Use the independent 1080x1920 settings controls for the reverse switch.
                        box = page.locator("canvas").first.bounding_box()
                        page.mouse.click(box["x"] + box["width"] * 835 / 1080,
                                         box["y"] + box["height"] * 750 / 1920, delay=180)
                        wait_until(lambda: len(orientations) >= 2)
                        check_orientation("landscape-restored", False, ["portrait", "landscape"])
                        click(1506, 366)
                        wait_until(lambda: len(orientations) >= 3)
                        check_orientation("portrait-cached", True, ["portrait", "landscape", "portrait"])
                        return
                    click(50, 520)
                    page.wait_for_timeout(800)
                    click(x, y)
                    page.wait_for_timeout(900)
                    check_packages(f"{key} reopened")
                    click(50, 520)
                    page.wait_for_timeout(800)
                manifest = f"pack_{theme}_city_{args.sea}.json"
                if args.route in ("direct", "codex", "shop", "panels"):
                    click(SEA_X[args.sea], 734)
                else:
                    click(1383, 55)
                    page.wait_for_timeout(2800)
                    page.screenshot(path=str(logs / "webgl-hub.png"))
                    if args.route == "workshop":
                        click(1340, 842)
                    elif args.route == "blitz":
                        click(1410, 295)
                    else:
                        click(560, 294)
                        page.wait_for_timeout(500)
                        page.keyboard.type(share, delay=140)
                        page.wait_for_timeout(500)
                        page.screenshot(path=str(logs / "webgl-code.png"))
                        click(1044, 294)
                wait_until(lambda: manifest in packages)
                page.screenshot(path=str(logs / "webgl-prompt.png"))
                expected.add(manifest)
                preview = {"workshop": ["save", "preview-code"], "duel": ["preview-code"]}.get(args.route, [])
                if actions != preview or frames:
                    errors.append(f"unexpected activity before consent: {actions}, {frames} frames")
                check_packages("before confirmation")
                with urlopen(art + manifest, timeout=10) as reply:
                    sea_blocks = {"blocks/" + b["sha256"] + ".bin": b["size"] for b in json.load(reply)["blocks"]}
                    if shared and not shared.intersection(sea_blocks):
                        raise SystemExit("Sea did not reuse previously mounted previews")
                    if args.route == "shop" and config.get("defer_pet_portraits") and len(shared & set(sea_blocks)) != 1:
                        raise SystemExit("Expected one shared pet and celebration block")
                    if not portraits.issubset(sea_blocks):
                        raise SystemExit("Sea did not reuse friend portraits")
                    blocks.update(sea_blocks)
                    expected.update(blocks)
                before = frames
                click(1098, 716)
                wait_until(lambda: frames - before >= 3 and expected.issubset(packages))
                page.screenshot(path=str(logs / "webgl-table.png"))
                if args.route not in ("direct", "codex", "shop", "panels") and actions != preview + ["start" if args.route == "blitz" else "join-code"]:
                    errors.append(f"wrong assignment order: {actions}")
                check_packages(args.sea)
                if frames - before < 3:
                    raise SystemExit("Missing multiplayer WebSocket frames")
                for _ in range(5):
                    click(855, 535)
                    page.wait_for_timeout(650)
                    if shots_confirmed or errors:
                        break
                if not shots_confirmed:
                    raise SystemExit(f"No local firing broadcast after {shots_sent} requests")
                check_packages("local shot")
                if args.probe_dir:
                    checkpoint("shot")
                if barrier:
                    synchronize("table")
                    before = frames
                    wait_until(lambda: frames - before >= 3)
                    if frames - before < 3:
                        raise SystemExit(f"{args.sea} stopped receiving table frames")
                    check_packages(f"parallel {args.sea}")
                if args.route == "duel":
                    wait_until(lambda: "settle" in actions)
                    page.wait_for_timeout(1800)
                    page.screenshot(path=str(logs / "webgl-settlement.png"))
                    if actions != ["preview-code", "join-code", "settle"]:
                        errors.append(f"wrong duel sequence: {actions}")
                    check_packages("duel settlement")
        finally:
            browser.close()
            (logs / "webgl-browser.log").write_text("\n".join(console + errors + packages), encoding="utf-8")


if __name__ == "__main__":
    main()
