"""Stage an isolated Unity project and publish only verified player output."""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from build_city_packs import BOOT_ART, CONFIG, ORIENTATIONS, ROOT, THEMES, build
from verify_city_packs import verify, verify_web_atlas
from webgl_protocol import prepare_binary_protocol
from webgl_entry import MAX_BOOT, install as install_practice, pin_web_gateway, size as tree_size


def boot_art(art, resources):
    dest = resources / "Boot"
    dest.mkdir(exist_ok=True)
    # Stage original PNG bytes. Texture import would expand the splash to 7.9 MiB
    # and may rescale non-power-of-two frames before native dimension checks.
    for name in BOOT_ART:
        src = art / name
        shutil.copyfile(src, dest / (src.stem + ".bytes"))


def stage(stage_root, config, practice=False):
    from fontTools import subset

    source = ROOT / "buyu-client"
    client = stage_root / "buyu-client"
    # Include local edits to tracked files without copying generated atlases, Library
    # or hundreds of MiB of unpacked StreamingAssets from a previous desktop run.
    tracked = subprocess.check_output(["git", "ls-files", "-z", "--", "Assets", "Packages",
                                       "ProjectSettings"], cwd=source).decode().split("\0")
    for rel in filter(None, tracked):
        dest = client / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / rel, dest)
    # Keep machine-wide fallback folders out of the isolated Unity SDK restore.
    # Unity adds the package source for the selected editor on first open.
    (client / "NuGet.config").write_bytes(
        b"<configuration>\n  <fallbackPackageFolders><clear /></fallbackPackageFolders>\n</configuration>\n")
    art = stage_root / "buyu-image/buyu-image"
    for folder in ("assets", "designs/ui"):
        shutil.copytree(ROOT / "buyu-image/buyu-image" / folder, art / folder)
    out = stage_root / "dist" / ("cdn-" + config["default_theme"]) / "BuyuArt"
    build(config, out, stage_root)
    verify(out.resolve().as_uri(), stage_root)
    resources = client / "Assets/Resources/Buyu"
    shutil.copyfile(out / "package-bootstrap.json", resources / "package-bootstrap.json")
    if not practice:
        boot_art(art, resources)

    # Preserve the complete source fonts. Subset only the staged build copies.
    chars = set(chr(i) for i in range(32, 127))
    for folder, pattern in [(client / "Assets/Scripts", "*.cs"), (client / "Assets/Resources", "*.json"),
                            (ROOT / "buyu-fishing-server/internal", "*.go")]:
        for file in folder.rglob(pattern):
            chars.update(file.read_text("utf-8-sig"))
    charset = stage_root / "chars.txt"
    charset.write_bytes("".join(sorted(chars)).encode())
    (resources / "Fonts").mkdir()
    for name in ("NotoSansCJKsc-Regular.otf", "LXGWWenKaiLite-Medium.ttf"):
        subset.main([str(art / "assets/fonts" / name), "--text-file=" + str(charset),
                     "--output-file=" + str(resources / "Fonts" / name), "--no-hinting", "--layout-features="])
    return client


def webgl_splash(client, mode):
    name = "loading-shell-empty"
    source = client.parent / "buyu-image/buyu-image/assets/ui/ui-fidelity-v4" / (name + ".png")
    staged = client / "Assets/Resources/Buyu/Boot" / (name + ".bytes")
    if mode == "encode" and not staged.exists():
        return  # Protocol-only test fixture.
    node = shutil.which("node")
    if not node:
        if source.read_bytes() != staged.read_bytes():
            raise ValueError("Cannot verify the encoded WebGL splash without Node")
        return
    subprocess.run([node, str(ROOT / "scripts/webgl_boot.cjs"), mode, str(source), str(staged),
                    str(client / "Assets/Plugins/WebGL/BuyuBoot.jslib")], check=True)


def prepare_webgl(client, *, practice=False):
    """Only change the disposable player project. Desktop and PlayMode keep their modules."""
    if client.resolve() == (ROOT / "buyu-client").resolve():
        raise ValueError("WebGL stripping requires an isolated project")
    prepare_binary_protocol(client)
    path = client / "Packages/manifest.json"
    manifest = json.loads(path.read_text("utf-8-sig"))
    # The client uses uGUI, server-authoritative collisions and its own 2D rigs.
    # LocalizationRuntime -> SmartStrings -> UIElements pulls in Physics and InputForUI.
    # SpriteMask -> Tilemap -> Physics2D pulls in a second physics backend.
    for name in ("animationcore", "localizationruntime", "physics2d", "smartstrings", "spritemask", "uielements",
                 "unitywebrequesttexture"):
        manifest["dependencies"].pop("com.unity.modules." + name, None)
    path.write_bytes((json.dumps(manifest, indent=2) + "\n").encode())
    for link_file in ("link.xml", "link.substitutions.xml"):
        shutil.copyfile(ROOT / "scripts" / ("webgl-" + link_file), client / "Assets" / link_file)

    # BuildAssetBundles compiles player scripts before BuildPlayer applies
    # extraScriptingDefines. The stripped temporary project has no texture
    # downloader even during that earlier compilation.
    loader = client / "Assets/Scripts/Art/BuyuArtLoader.cs"
    guard = "#if UNITY_WEBGL && !UNITY_EDITOR\n#define BUYU_PACKAGED_WEBGL\n#endif\n"
    loader.write_bytes((guard + loader.read_text("utf-8-sig")).encode())

    # The WebGL texture decoder borrows native buffers for a synchronous call.
    # Do not enable unsafe compilation in the source project or other targets.
    assembly = client / "Assets/Scripts/BuyuClient.asmdef"
    if assembly.exists():
        settings = json.loads(assembly.read_text("utf-8-sig"))
        settings["allowUnsafeCode"] = True
        assembly.write_bytes((json.dumps(settings, indent=4) + "\n").encode())
    if practice:
        # The separate practice installer reads the two original boot hashes after compilation.
        return
    webgl_splash(client, "encode")
    # The source catalog has already been checked against the original PNGs by build().
    # Runtime integrity uses build-pinned catalog and block hashes, not per-frame hashes.
    catalog = client / "Assets/Resources/Buyu/art-database.json"
    db = json.loads(catalog.read_text("utf-8-sig"))
    for asset in db["assets"]:
        asset.pop("sha256", None)
    for clip in db["clips"]:
        for frame in clip["frames"]:
            frame.pop("sha256", None)
    catalog.write_bytes(json.dumps(db, ensure_ascii=False, separators=(",", ":")).encode())


def record_webgl_dependencies(client, output):
    # Inspect what Unity actually linked, including modules brought back by transitive dependencies.
    folder = client / "Library/Bee/artifacts/WebGL/ManagedStripped/wasm"
    linker = folder / "UnityLinkerToEditorData.json"
    if not linker.is_file():
        print("Unity did not expose the wasm linker report in the expected location")
        return
    report = json.loads(linker.read_text("utf-8-sig"))["report"]
    modules = sorted(m["name"] for m in report["modules"])
    sizes = {f.name: f.stat().st_size for f in sorted(folder.glob("*.dll"))}
    total = sum(sizes.values())
    output.write_bytes((json.dumps(dict(modules=modules, assemblies=sizes, managed_bytes=total),
                                   indent=2) + "\n").encode())
    print(f"Unity linker: {len(modules)} native modules, {total:,} managed bytes before IL2CPP")
    unexpected = {"UIElements", "Physics", "Physics2D", "PhysicsBackendPhysX",
                  "UnityWebRequest", "UnityWebRequestTexture"} & set(modules)
    unexpected.update({"System.Text.RegularExpressions.dll"} & sizes.keys())
    if unexpected:
        print("Review WebGL dependencies:", sorted(unexpected))


def publish_tree(src, dest):
    # Keep previous builds available without mixing in stale JS, data or CDN blocks.
    if dest.is_symlink() or not dest.resolve().is_relative_to(ROOT):
        raise ValueError("unsafe output directory")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        backup = Path(tempfile.mkdtemp(prefix="previous-", dir=ROOT / "tmp"))
        dest.rename(backup / dest.name)
    shutil.copytree(src, dest)


def fit_desktop_canvas(output, orientation):
    # Unity's default desktop wrapper centers a fixed canvas plus a 38px footer.
    # Bound both axes together without stretching or changing fullscreen/mobile.
    css = output / "TemplateData/style.css"
    marker = "/* Buyu desktop viewport */"
    current = css.read_text("utf-8")
    if marker in current:
        return
    w, h = (9, 16) if orientation == "portrait" else (16, 9)
    with css.open("ab") as f:
        f.write(f"""
{marker}
.unity-desktop #unity-fullscreen-container:not(:fullscreen) {{
  --buyu-width: {w};
  --buyu-height: {h};
  max-width: min(100vw, calc((100vh - 38px) * var(--buyu-width) / var(--buyu-height)));
  max-height: min(calc(100vh - 38px), calc(100vw * var(--buyu-height) / var(--buyu-width)));
}}
""".encode())


def publish(workspace, config, target, practice=False):
    theme = config["default_theme"]
    orientation = config["orientation"]
    web = target == "WebGL"
    name = "webgl-" + theme if web else f"win64-{theme}-{orientation}"
    output = workspace / "dist" / name
    cdn = "cdn-" + theme
    remote = workspace / "dist" / cdn / "BuyuArt"
    if web:
        if not (output / "index.html").is_file() or not all(
            any(p.stat().st_size > 0 for p in (output / "Build").glob("*." + ext))
            for ext in ("wasm.br", "data.br", "loader.js", "framework.js.br")
        ):
            raise RuntimeError("missing WebGL executable or compressed payload")
        resources = workspace / "buyu-client/Assets/Resources/Buyu"
        atlas = verify_web_atlas(remote.resolve().as_uri(), theme, resources / "web-atlas.json")
        if not practice:
            webgl_splash(workspace / "buyu-client", "verify")
            for path in BOOT_ART:
                if path.endswith("/loading-shell-empty.png"):
                    continue
                png = workspace / "buyu-image/buyu-image" / path
                if (resources / "Boot" / (png.stem + ".bytes")).read_bytes() != png.read_bytes():
                    raise ValueError("Direct player must retain original loading art")
        node = shutil.which("node")
        if node:
            subprocess.run([node, str(ROOT / "scripts/recompress_webgl.cjs"), str(output / "Build"),
                            str(ROOT / "dist" / name / "Build")], check=True)
        else:
            print("Node.js unavailable, retaining Unity's original Brotli streams")
        fit_desktop_canvas(output, orientation)
        pin_web_gateway(output)
        if practice:
            entry = workspace / "dist" / ("practice-" + theme)
            install_practice(workspace, output, entry)
            publish_tree(entry, ROOT / "dist" / entry.name)
            publish_tree(entry, ROOT / "buyu-client/Builds/WebGL-Practice")
        size = tree_size(output)
        print(f"Full Unity WebGL: {size:,} bytes ({size / 2**20:.3f} MiB)", flush=True)
        print(f"Required remote atlas: {sum(atlas.values()):,} bytes. "
              f"Player + atlas before harbor PNGs: {size + sum(atlas.values()):,} bytes", flush=True)
    elif not (output / "BuyuClient.exe").is_file():
        raise RuntimeError("missing desktop player")
    elif not config["cdn_base_url"]:
        # Offline desktop distribution has a local content store outside the player.
        shutil.copytree(remote, output / "BuyuArt")
    publish_tree(remote, ROOT / "dist" / cdn / "BuyuArt")
    publish_tree(output, ROOT / "dist" / name)
    if web:
        publish_tree(output, ROOT / "buyu-client/Builds/WebGL")
        if size > MAX_BOOT:
            raise SystemExit(f"NOT RELEASEABLE: {size} > {MAX_BOOT} bytes. Local test build retained.")


def smoke(workspace, unity, config):
    if config["cdn_base_url"] or config["orientation"] != "both":
        raise ValueError("Use both orientations and the local CDN for PlayMode checks")
    client = workspace / "buyu-client"
    content = workspace / "dist" / ("cdn-" + config["default_theme"]) / "BuyuArt"
    shutil.copytree(content, client / "BuyuArt", dirs_exist_ok=True)
    shutil.copyfile(ROOT / "scripts/BuyuCityPackSmoke.cs", client / "Assets/Scripts/BuyuCityPackSmoke.cs")
    log = ROOT / "logs/city-playmode.log"
    subprocess.run([str(unity), "-batchmode", "-projectPath", str(client),
                    "-executeMethod", "BuyuCityPackSmoke.Run", "-logFile", str(log)],
                   check=True, timeout=900, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    if "[CityQA] finished errors=False" not in log.read_text("utf-8", errors="replace"):
        raise RuntimeError("PlayMode checks did not finish. See logs/city-playmode.log")
    for name in ("lobby-landscape", "lobby-portrait", "coral-confirm"):
        shutil.copyfile(workspace / (name + ".png"), ROOT / "logs" / (name + ".png"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--unity", required=True, type=Path)
    parser.add_argument("--target", choices=("WebGL", "Win64"), default="WebGL")
    parser.add_argument("--default-theme", choices=THEMES)
    parser.add_argument("--orientation", choices=ORIENTATIONS)
    parser.add_argument("--locked", action="store_true")
    parser.add_argument("--playmode", action="store_true")
    parser.add_argument("--practice", action="store_true", help="Stage the standalone landscape practice entry")
    args = parser.parse_args()
    config = json.loads(CONFIG.read_text("utf-8-sig"))
    for field in ("default_theme", "orientation"):
        if getattr(args, field):
            config[field] = getattr(args, field)
    if args.locked:
        config["allow_runtime_theme_switch"] = False
    if args.practice and (args.playmode or args.target != "WebGL" or config["orientation"] == "portrait"):
        parser.error("Practice needs WebGL with the landscape loading screen")
    if not args.unity.is_file():
        raise SystemExit("Set UNITY_EDITOR_PATH to the Unity editor executable")
    if not args.playmode and args.target == "WebGL" and not (args.unity.parent / "Data/PlaybackEngines/WebGLSupport").is_dir():
        raise SystemExit("WebGL Build Support missing. No player was built.")
    (ROOT / "tmp").mkdir(exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)
    log = ROOT / "logs" / f"player-{args.target}-{config['default_theme']}-{config['orientation']}.log"
    with tempfile.TemporaryDirectory(prefix="player-", dir=ROOT / "tmp") as work:
        if not args.playmode and args.target == "WebGL" and config["default_theme"] == "dao_q":
            config["packed_icons"] = True
        client = stage(Path(work), config, args.practice)
        if args.playmode:
            smoke(Path(work), args.unity, config)
            return
        if args.target == "WebGL":
            prepare_webgl(client, practice=args.practice)
        print(f"Unity build log: {log.relative_to(ROOT)}", flush=True)
        subprocess.run([str(args.unity), "-batchmode", "-nographics", "-quit", "-projectPath", str(client),
                        "-buildTarget", args.target, "-GameTheme", config["default_theme"],
                        "-executeMethod", "BuyuClient.Editor.BuyuPackagePlayerBuild.Build", "-logFile", str(log)],
                       check=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        if args.target == "WebGL":
            record_webgl_dependencies(client, log.with_suffix(".dependencies.json"))
        publish(Path(work), config, args.target, args.practice)


if __name__ == "__main__":
    main()
