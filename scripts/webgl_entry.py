"""Build the optional offline aiming exercise and its handoff to Unity."""
import json
import shutil
from pathlib import Path

from build_city_packs import BOOT_ART, digest

TEMPLATE = Path(__file__).with_name("webgl-entry")
MAX_BOOT = 4 * 1024 * 1024


def size(folder):
    return sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())


def replace_once(html, before, after):
    if html.count(before) != 1:
        raise ValueError("Unexpected Unity template marker " + before[:48])
    return html.replace(before, after)


def pin_web_gateway(output):
    # Unity reads the gateway from Application.absoluteURL. The deployment
    # templates expose it on the same HTTPS origin. Preserve invitations.
    index = output / "index.html"
    html = index.read_text("utf-8")
    script = """<script id="buyu-gateway">
    if (location.protocol === "https:") {
      const url = new URL(location.href);
      for (const key of [...url.searchParams.keys()]) {
        if (key.trim().toLowerCase() === "server") url.searchParams.delete(key);
      }
      url.searchParams.append("server", url.origin);
      history.replaceState(history.state, "", url);
    }
    </script>"""
    if 'id="buyu-gateway"' not in html:
        index.write_bytes(replace_once(html, "</head>", script + "\n  </head>").encode())


def install(workspace, output, entry):
    """Use Unity's own template settings, but delay loader creation until consent."""
    from fontTools import subset
    from fontTools.ttLib import TTFont

    art = workspace / "buyu-image/buyu-image"
    resources = workspace / "buyu-client/Assets/Resources/Buyu"
    if any((resources / "Boot").glob("*.bytes")):
        raise ValueError("Practice PNGs must not also be embedded in the player")
    layout = json.loads((resources / "ui-fidelity-v4-layout.json").read_text("utf-8"))["loadingScreenV4"]
    if layout["size"] != [1920, 1080]:
        raise ValueError("Unsupported practice layout")
    db = json.loads((resources / "art-database.json").read_text("utf-8-sig"))
    hashes = {a["file"]: a["sha256"] for a in db["assets"] if a["file"] in BOOT_ART}
    files = []
    for path in BOOT_ART:
        raw = (art / path).read_bytes()
        if digest(raw) != hashes[path] or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Damaged boot PNG " + path)
        name = Path(path).name
        (output / name).write_bytes(raw)
        files.append(dict(url=name, hash=hashes[path]))
    if files[1]["hash"] != layout["shellSha256"]:
        raise ValueError("Loading artwork and layout must match")
    template = (TEMPLATE / "practice.html").read_text("utf-8")
    js = (TEMPLATE / "practice.js").read_text("utf-8")
    # Use the same display font and glyph outlines as the player's loading screen.
    chars = "".join(sorted({c for c in template + js if ord(c) > 127})) + " 0123456789/+.MiB%"
    font = output / "practice.ttf"
    subset.main([str(art / "assets/fonts/LXGWWenKaiLite-Medium.ttf"),
                 "--text=" + chars, "--output-file=" + str(font)])
    with TTFont(font) as tf:
        missing = set(map(ord, chars)) - tf.getBestCmap().keys()
        if missing:
            raise ValueError("Missing practice glyphs " + "".join(map(chr, missing)))
    html = (output / "index.html").read_text("utf-8")
    html = replace_once(html, 'lang="en-us"', 'lang="zh-CN"')
    html = replace_once(html, "</head>", '<link rel="stylesheet" href="practice.css">\n  </head>')
    html = replace_once(html, "<body>", "<body>\n" + template)
    html = replace_once(html, 'var script = document.createElement("script");',
                        'function loadPlayer(progressChanged, ready, failed) {\n'
                        '      var script = document.createElement("script");\n'
                        '      script.onerror = failed;')
    html = replace_once(html, "if (progress < 1) {", "progressChanged(progress);\n          if (progress < 1) {")
    html = replace_once(html, ".then((unityInstance) => {", ".then((unityInstance) => {\n                ready();")
    html = replace_once(html, "alert(message);", "failed(message);")
    options = dict(art=files, layout=layout, playerBytes=size(output / "Build"))
    html = replace_once(html, "document.body.appendChild(script);",
                        "document.body.appendChild(script);\n      }\n"
                        '    </script>\n    <script src="practice.js"></script>\n    <script>\n'
                        '      startPractice(loadPlayer, ' + json.dumps(options, ensure_ascii=True) + ');')
    (output / "index.html").write_bytes(html.encode())
    for file in ("practice.js", "practice.css"):
        shutil.copyfile(TEMPLATE / file, output / file)
    # Only the four exact deferred Unity files may be left out of the zip root.
    payload = {f"{output.name}.{ext}" for ext in ("loader.js", "data.br", "framework.js.br", "wasm.br")}
    if {p.name for p in (output / "Build").iterdir()} != payload:
        raise ValueError("Unexpected Unity payload")
    for child in output.iterdir():
        if child.name == "Build":
            continue
        entry.mkdir(parents=True, exist_ok=True)
        if child.is_dir():
            shutil.copytree(child, entry / child.name)
        else:
            shutil.copyfile(child, entry / child.name)
    first = size(entry)
    if first + options["playerBytes"] != size(output) or first > MAX_BOOT:
        raise ValueError(f"Invalid practice package size {first}")
    print(f"Practice {first:,} bytes, on demand Unity {options['playerBytes']:,} bytes", flush=True)
