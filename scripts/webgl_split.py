"""Isolated WebGL module build and verification."""
import argparse
import os
from pathlib import Path
import json
import shutil
import subprocess
import tempfile

import check_webgl_local
from build_packaged_player import (ROOT, CONFIG, MAX_BOOT, fit_desktop_canvas, pin_web_gateway, prepare_webgl,
                                   publish_tree, stage, tree_size, verify_web_atlas, webgl_splash)


def prepare(client):
    """Wire optional actions in the temporary player project only."""
    if not (client / "Assets/link.substitutions.xml").exists():
        raise ValueError("Prepare an isolated WebGL project first")
    scripts = client / "Assets/Scripts"
    control = scripts / "Art/BuyuRegisteredControl.cs"
    game = scripts / "Fishing/BuyuOnlineGameController.cs"
    def once(text, token, after):
        if text.count(token) != 1:
            raise ValueError("Unknown menu structure: " + token)
        return text.replace(token, after)
    button = once(control.read_text("utf-8-sig"), "private Action clicked;", """private Action clicked;

        internal void RouteThrough(Action<Action> dispatch)
        {
            var original = clicked;
            if (original != null) clicked = () => dispatch(original);
        }""")
    text = once(game.read_text("utf-8-sig"), "private bool _ready;", """private bool _ready;
        private BuyuFeatureGate _features;""")
    text = once(text, "            BuildLobbyUI();", """            BuildLobbyUI();
            _features = new BuyuFeatureGate(this, _lobbyRoot);""")
    for name in ("ann", "set"):
        marker = "            var " + name + "Ic = CreateImage(" + name + "Ctrl.transform"
        text = once(text, marker, "            " + name + "Ctrl.RouteThrough(a => _features.Invoke(a));\n" + marker)
    call = "EnterSeaOnline(DomainSeaZone.ShallowShores, inviteRoomId);"
    text = once(text, call, "_features.Invoke(() => " + call[:-1] + ");")
    for name, dest in [("BuyuFeatureGate.cs", scripts),
                       ("BuyuFeatureGate.jslib", client / "Assets/Plugins/WebGL")]:
        shutil.copyfile(Path(__file__).with_name(name), dest / name)
    game.write_bytes(text.encode())
    control.write_bytes(button.encode())


def collect(work, config, tool):
    """Train on real front-door actions using the same Unity code as the output."""
    theme = config["default_theme"]
    raw = work / "dist" / ("webgl-" + theme)
    cdn = work / "dist" / ("cdn-" + theme) / "BuyuArt"
    root = work / "split"
    root.mkdir()
    player = root / "player"
    shutil.copytree(raw, player)
    fit_desktop_canvas(player, config["orientation"])
    pin_web_gateway(player)
    verify_web_atlas(cdn.resolve().as_uri(), theme, work / "buyu-client/Assets/Resources/Buyu/web-atlas.json")
    webgl_splash(work / "buyu-client", "verify")
    if "practice" in (player / "index.html").read_text("utf-8"):
        raise ValueError("Expected direct full player")

    def run(*args):
        subprocess.run(args, cwd=root, check=True, env=dict(os.environ, BINARYEN_CORES="2"))

    wasm, = (raw / "Build").glob("*.wasm.br")
    helper = Path(__file__).with_name("probe_webgl_wasm.cjs").resolve()
    run("node", helper, root, wasm, "prepare")
    run(tool, "original.wasm", "--all-features", "--instrument", "-o", "instrumented.wasm")
    run("node", helper, root, wasm, "profile")
    (root / "measure-actions").touch()
    profiles = []
    for name, sea, route in (("sea", "shallow", None), ("panels", "coral", "panels")):
        settings = argparse.Namespace(source=work, theme=theme, route=route, sea=sea, parallel=False,
                                      proxy=None, on_demand=False, retry_code=False)
        check_webgl_local.run(settings, player, cdn, root)
        profile = name + ".profile"
        (root / "action.profile").rename(root / profile)
        profiles.append(profile)
    run(tool, "--merge-profiles", *profiles, "-o", "front.profile")
    run(tool, "original.wasm", "--all-features", "--no-placeholders", "--profile=front.profile",
        "-o1", "primary.wasm", "-o2", "secondary.wasm")


def package(work, config):
    theme = config["default_theme"]
    root = work / "split"
    player = root / "player"
    cdn = work / "dist" / ("cdn-" + theme) / "BuyuArt"
    scripts = Path(__file__).resolve().parent
    subprocess.run(["node", scripts / "webgl_harbor.cjs", cdn], check=True)
    subprocess.run(["node", scripts / "webgl_split.cjs", root, cdn], check=True)
    subprocess.run(["node", scripts / "recompress_webgl.cjs", player / "Build"], check=True)
    subprocess.run(["node", scripts / "webgl_download.cjs", player / "Build"], check=True)


def verify_and_copy(work, config):
    theme = config["default_theme"]
    player = work / "split/player"
    cdn = work / "dist" / ("cdn-" + theme) / "BuyuArt"
    deferred, = (cdn / "runtime").glob("*.wasm.br")
    size = tree_size(player)
    print(f"Full split Unity player: {size:,} bytes ({size / 2**20:.3f} MiB). "
          f"On first feature use: {deferred.stat().st_size:,} code bytes. "
          f"Combined: {size + deferred.stat().st_size:,} bytes", flush=True)
    for sea, route, retry in [("shallow", None, True), ("coral", "codex", False)]:
        args = argparse.Namespace(source=work, theme=theme, route=route, sea=sea, parallel=False,
                                  proxy=None, on_demand=True, retry_code=retry)
        check_webgl_local.run(args, player, cdn, None)
    publish_tree(cdn, ROOT / "dist" / ("cdn-split-" + theme) / "BuyuArt")
    publish_tree(player, ROOT / "dist" / ("webgl-split-" + theme))
    if size > MAX_BOOT:
        raise SystemExit(f"NOT RELEASEABLE: {size} > {MAX_BOOT} bytes. Local test build retained.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unity", required=True, type=Path)
    parser.add_argument("--wasm-split", type=Path)
    args = parser.parse_args()
    unity = args.unity.resolve(strict=True)
    support = unity.parent / "Data/PlaybackEngines/WebGLSupport"
    if not support.is_dir():
        parser.error("Unity WebGL Build Support is required")
    tool = args.wasm_split or support / "BuildTools/Emscripten/binaryen/bin/wasm-split.exe"
    tool = tool.resolve(strict=True)
    config = json.loads(CONFIG.read_text("utf-8-sig"))
    if config["cdn_base_url"] or config["default_theme"] != "dao_q" or config["orientation"] != "both":
        parser.error("This measured build requires the local dual-orientation dao_q configuration")
    config["packed_icons"] = True
    (ROOT / "tmp").mkdir(exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="webgl-split-", dir=ROOT / "tmp") as temp:
        work = Path(temp)
        client = stage(work, config)
        prepare_webgl(client)
        prepare(client)
        subprocess.run([unity, "-batchmode", "-nographics", "-quit", "-accept-apiupdate", "-projectPath", client,
                        "-buildTarget", "WebGL", "-GameTheme", config["default_theme"],
                        "-executeMethod", "BuyuClient.Editor.BuyuPackagePlayerBuild.Build",
                        "-logFile", ROOT / "logs/webgl-split.log"], check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        collect(work, config, tool)
        package(work, config)
        verify_and_copy(work, config)


if __name__ == "__main__":
    main()
