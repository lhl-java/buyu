"""Build CDN catalogs and content-addressed, lossless Buyu art packs."""
import argparse
import hashlib
import json
import re
import struct
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
THEMES = ("dao_q", "coc_cartoon", "native")
ORIENTATIONS = ("both", "portrait", "landscape")
CONFIG = ROOT / "config/theme_build_config.json"
FEATURES = {"codex": "灵鱼图鉴", "events": "灵海寻宝", "profile": "护法名将",
            "cannons": "炮台", "shop": "商城", "rooms": "多人房间",
            "signin": "迎新", "ranking": "排行", "bag": "背包", "settings": "音画设置", "friends": "道友与同桌组队"}
BLOCK_LIMIT = 4 * 1024 * 1024
BOOT_ART = ("assets/ui/hud/progress-fill.png", "assets/ui/ui-fidelity-v4/loading-shell-empty.png")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.write_bytes(raw)
    partial.replace(path)
    return digest(raw)


def zones(config):
    # Read authoritative species bounds, including the boss outside the normal range.
    source = (ROOT / "buyu-fishing-server/internal/room/catalog.go").read_text("utf-8")
    bounds = re.findall(r'Name:\s*"([^"]+)",\s*MinBet:[^{}]+?MinSpecies:\s*(\d+),\s*'
                        r'MaxSpecies:\s*(\d+),\s*BossIndex:\s*(\d+)', source)
    cities = config["cities"]
    if (len(bounds) != 4 or [c["sea"] for c in cities] != [0, 1, 2, 3, 4]
            or cities[0]["id"] != "main" or cities[0]["stage"] != "harbor"
            or len({c["id"] for c in cities}) != 5 or len({c["stage"] for c in cities}) != 5):
        raise ValueError("expected a harbor and four distinct fishing zones")
    result = {}
    for city, (name, lo, hi, boss) in zip(cities[1:], bounds):
        if name not in city["name"] or not re.fullmatch("[a-z_]+", city["id"]):
            raise ValueError(f"unknown city or mismatched zone {name}")
        result[city["sea"]] = set(range(int(lo), int(hi) + 1)) | {int(boss)}
    return result


def classify(path, config, fish):
    parts = path.split("/")
    if parts[0] != "assets" or any(p in ("", ".", "..") or ":" in p or "\\" in p for p in parts):
        raise ValueError(f"bad runtime path {path}")
    category, actor = parts[1:3]
    if path in BOOT_ART:
        return None  # Staged in Resources/Buyu/Boot. Never download these a second time.
    # The default dao_q icon atlas is pinned in the WebGL player. Other themes
    # share it via the registry's icon fallback. Keep every original in the CDN
    # archive, but no consumer needs to download those PNGs a second time.
    if config.get("packed_icons") and category in ("icons", "skills"):
        return ("common", ("icon_sources",))
    # Oversized dao_q-only landscape shells are 100% replaced in coc_cartoon and native,
    # so non-dao_q priority builds only pull them on demand when switching to dao_q.
    if path in ("assets/ui/ui-fidelity-v3/modal-window-shell-v3-1680x944.png",
                "assets/ui/ui-fidelity-v3/lobby-bottom-dock.png",
                "assets/ui/ui-fidelity-v3/row-clean-ivory.png",
                "assets/ui/ui-fidelity-v3/row-clean-selected.png"):
        return ("dao_q", (0,))
    if category == "themes":
        # Portraits appear on the shop cards, cannon rigs and settlement.
        # Share the same block with every sea and all three themes.
        if config.get("defer_pet_portraits") and path.startswith("assets/themes/shared/pet-"):
            return ("common", (*fish, "shop"))
        if actor == 'shared':
            return ('common', (0,))
        if actor not in THEMES:
            raise ValueError(f"unregistered theme {actor}")
        # Only the in-table cannon rigs read these layers. All four seas share
        # one immutable block per theme. Menu portraits have their own shared block.
        if config.get("defer_pet_layers") and path.startswith(f"assets/themes/{actor}/characters/rig-pet-"):
            return (actor, tuple(fish))
        if config["orientation"] == "landscape" and "/ui/portrait/" in path:
            return None
        # Small landscape buttons are the shared icon source. Exclude large landscape shells.
        if config["orientation"] == "portrait" and "/ui/landscape/" in path and parts[-1].startswith(
                ("modal-shell", "top-header", "bottom-dock")):
            return None
        return (actor, (0,))
    if category == "scenes":
        sea = next(c["sea"] for c in config["cities"] if actor == "scene-" + c["stage"])
        return ("common", (sea,))
    # The room browser uses barrel previews. Seats need both halves of each rig.
    if category == "cannons" and actor.startswith("batch-"):
        return ("common", (*fish, "rooms") if path.endswith("-barrel.png") else tuple(fish))
    if path == "assets/ui/ui-fidelity-v4/signin-fishing-hero.png":
        return ("common", ("signin", "friends"))
    if path == "assets/ui/ui-fidelity-v4/ranking-champion-podium.png":
        return ("common", ("ranking",))
    # The gold medal also appears on the tasks panel. Only the other two can wait.
    if path in ("assets/ornaments/medal-silver.png", "assets/ornaments/medal-bronze.png"):
        return ("common", (*fish, "ranking"))
    # The tutorial arrow and lock marker, plus table celebrations, first appear
    # after joining a sea. Share one copy across all four destinations.
    if path == "assets/ornaments/aim-gold.png":
        return ("common", tuple(fish))
    if path == "assets/ui/spring-festival-v1/celebration-banner.png":
        return ("common", (*fish, "shop"))
    # Build the table only on first entry. Every sea shares the same battle blocks.
    if path.startswith(("assets/fx/", "assets/cannons/projectiles/", "assets/ui/multiplayer-v",
                        "assets/characters/dao-child/", "assets/ui/table-hud-v2/top-header-bar",
                        "assets/ui/table-hud-v2/bottom-control-dock", "assets/ui/ui-fidelity-v3/right-tactical-dock",
                        "assets/ornaments/multiplayer-v", "assets/ui/gameplay-v5/",
                        "assets/ui/spring-festival-v1/sword-launch-btn-",
                        "assets/ui/ui-fidelity-v4/settlement-mascot-")):
        return ("common", tuple(fish))
    if path.startswith("assets/ui/hud/slot-"):
        return ("common", ("bag",))
    # The download dialog itself uses slider-thumb-normal before any feature is mounted.
    if path.startswith(("assets/ui/hud/toggle-", "assets/ui/hud/checkbox-")) or path == "assets/ui/additions/slider-thumb-pressed.png":
        return ("common", ("settings",))
    if category == "illustrations" or path == "assets/ornaments/stage-marker.png":
        return ("common", ("events",))
    # Only the default avatar is a startup dependency. Profile selection,
    # rankings, friends and multiplayer seats share identical portrait blocks.
    if category == "characters" and (actor == "portraits" or
            actor.startswith("classics-") and path.endswith("-portrait.png")):
        if path != "assets/characters/portraits/fisher.png":
            return ("common", (*fish, "friends", "profile", "ranking"))
    if (category == "characters" and actor.startswith("classics-") and not path.endswith("-portrait.png")
            or category == "animations" and actor == "dao-child" and parts[3] != "celebrate"):
        return ("common", ("profile",))
    if path.startswith("assets/ui/ui-fidelity-v6/cannon-hero-"):
        return ("common", ("cannons",))
    if path.startswith("assets/ui/ui-fidelity-v6/shop-"):
        return ("common", ("shop",))
    if category == "fish" or (category == "animations" and actor != "dao-child"):
        species = int((parts[-1] if category == "fish" else actor).split("-")[0])
        seas = tuple(sea for sea, indices in fish.items() if species in indices)
        if not seas:
            raise ValueError(f"no sea for {actor}")
        # Preview PNGs are shared with the exact seas that use these clips.
        if category == "animations" and path.endswith("/swim/frame-00.png"):
            seas += ("codex",)
        return ("common", seas)
    return ("common", (0,))


def export_blocks(paths, art_root, out, hashes):
    # Block format: repeated <uint32 nameBytes, uint32 pngBytes, UTF-8 name, PNG>.
    # Bound peak allocation on WebGL and share identical blocks across cities.
    block = bytearray()
    def publish():
        sha = digest(block)
        target = out / "blocks" / (sha + ".bin")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or digest(target.read_bytes()) != sha:
            partial = target.with_suffix(".part")
            partial.write_bytes(block)
            partial.replace(target)
        return dict(sha256=sha, size=len(block))
    for path in sorted(paths):
        source = (art_root / path).resolve()
        if not source.is_relative_to(art_root.resolve()):
            raise ValueError(path)
        data, name = source.read_bytes(), path.encode()
        if hashes.get(path) and digest(data) != hashes[path]:
            raise ValueError(f"PNG and art-database.json disagree: {path}")
        if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) + len(name) + 8 > BLOCK_LIMIT:
            raise ValueError(f"missing LFS object, invalid or oversized PNG: {path}")
        if len(block) + len(data) + len(name) + 8 > BLOCK_LIMIT:
            yield publish()
            block.clear()
        block.extend(struct.pack("<II", len(name), len(data)))
        block.extend(name)
        block.extend(data)
    if block:
        yield publish()


def packed_widgets(db, config):
    # Keep the default-priority theme's icon & common widget SpriteAtlas V2 resident.
    # Non-default themes pull widget source PNGs on demand at switch time.
    if not config.get("packed_icons"):
        return {}
    prefixes = ("ui/buttons/", "ui/ui-fidelity-v3/", "ui/monetization-v1/", "ui/tournament-v1/")
    return {a["file"]: a["id"] for a in db["assets"]
            if a["id"].startswith(prefixes) and max(a["width"], a["height"]) <= 768
            # The cannon's two badges use BuyuArtLoader directly, preserving the PNG.
            and a["id"] not in ("ui/ui-fidelity-v3/right-tactical-dock", "ui/ui-fidelity-v3/table-pill-jade")}


# These original sprites are still validated by the editor. No active screen,
# control family or runtime sprite lookup uses them. Retain CDN byte coverage.
ARCHIVE_ONLY = {
    "ui/panels/panel-large", "ui/panels/tooltip-panel", "ui/hud/bottom-rail",
    "ornaments/aim-jade", "ornaments/skill-speed", "ornaments/rarity-star",
    "ornaments/brand-emblem", "ui/spring-festival-v1/harbor-festive-garland",
}


def inactive_art(source, db):
    refs = json.dumps({k: v for k, v in db.items() if k != "assets"})
    for path in (source / "buyu-client/Assets/Scripts").rglob("*.cs"):
        code = path.read_text("utf-8-sig")
        # Allow the single catalog declaration, but fail if a consumer starts using it.
        if path.name == "BuyuArtCatalog.cs":
            code = re.sub(r'public const string HarborFestiveGarland\s*=\s*"ui/spring-festival-v1/harbor-festive-garland";', '', code)
        if "HarborFestiveGarland" in code:
            raise ValueError("festive garland is referenced by " + path.name)
        refs += code
    for key in ARCHIVE_ONLY:
        if '"' + key + '"' in refs or "assets/" + key + ".png" in refs:
            raise ValueError("restore referenced sprite to an active package: " + key)
    return {a["file"] for a in db["assets"] if a["id"] in ARCHIVE_ONLY}


def build(config, out, source=ROOT):
    config = dict(config, defer_pet_layers=True, defer_pet_portraits=True)
    default = config["default_theme"]
    if default not in THEMES or config["orientation"] not in ORIENTATIONS:
        raise ValueError("invalid default_theme or orientation")
    if type(config["allow_runtime_theme_switch"]) is not bool or not config["version"]:
        raise ValueError("expected boolean switch and nonempty version")
    url = urlsplit(config["cdn_base_url"])
    if config["cdn_base_url"] and (url.scheme != "https" or not url.hostname or url.username or url.query or url.fragment):
        raise ValueError("cdn_base_url must be empty or an HTTPS base URL")
    fish = zones(config)
    db = json.loads((source / "buyu-client/Assets/Resources/Buyu/art-database.json").read_text("utf-8-sig"))
    rows = db["assets"] + [f for c in db["clips"] for f in c["frames"]]
    paths = {a["file"] for a in rows}
    hashes = {a["file"]: a["sha256"] for a in rows if a.get("sha256")}
    for path in BOOT_ART:
        data = (source / "buyu-image/buyu-image" / path).read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n") or digest(data) != hashes.get(path):
            raise ValueError(f"invalid startup PNG: {path}")
    # Keep the legacy artwork on the CDN. The dialog resolver can only reach these
    # fallbacks when its preferred shell is not present in the active catalog.
    backups = {legacy for active, legacy in (
        ("assets/ui/ui-fidelity-v3/modal-window-shell-v3-1680x944.png", "assets/ui/table-hud-v2/modal-window-shell-1680x944.png"),
        ("assets/ui/ui-fidelity-v3/compact-dialog-shell-v3.png", "assets/ui/runtime-panel/panel-runtime.png"),
        ("assets/ui/ui-fidelity-v3/row-clean-ivory.png", "assets/ui/panels/list-row.png"),
        ("assets/ui/ui-fidelity-v3/detail-panel-ivory.png", "assets/ui/panels/panel-compact.png")
    ) if active in paths and legacy in paths}
    backups.update(inactive_art(source, db))
    # Cards outside the bag fall back to slot-normal in legacy catalogs.
    if "assets/ui/ui-fidelity-v3/card-ivory-normal.png" not in paths:
        raise ValueError("bag split requires the shared ivory card")
    widgets = packed_widgets(db, config)
    groups = defaultdict(list)
    themes = THEMES if config["allow_runtime_theme_switch"] else (default,)
    for path in paths:
        key = ("common", ("fallbacks",)) if path in backups else classify(path, config, fish)
        if path in widgets:
            if key not in (("common", (0,)), ("dao_q", (0,))):
                raise ValueError("Only harbor widgets can use the common atlas: " + path)
            key = ("common", ("widget_sources",))
        if key and key[0] in ("common", *themes):
            groups[key].append(path)
    packs = defaultdict(list)
    for (owner, seas), files in sorted(groups.items(), key=lambda item: str(item[0])):
        art_root = source / "buyu-image/buyu-image"
        if owner in THEMES and seas == (0,) and config["orientation"] == "both":
            # Keep the pinned manifest shared. The portrait-only shell and docks
            # are requested on portrait boot or before committing an orientation switch.
            portrait = [p for p in files if "/ui/portrait/" in p]
            blocks = list(export_blocks([p for p in files if "/ui/portrait/" not in p], art_root, out, hashes))
            blocks.extend(dict(block, portraitOnly=True)
                          for block in export_blocks(portrait, art_root, out, hashes))
        elif "friends" in seas and "signin" not in seas:
            # The signed feature manifest lets a returning player request exactly
            # one avatar without mounting the entire roster on login.
            blocks = [dict(next(export_blocks([file], art_root, out, hashes)), portrait=file)
                      for file in sorted(files)]
        else:
            blocks = list(export_blocks(files, art_root, out, hashes))
        for theme in themes if owner == "common" else (owner,):
            for sea in seas:
                packs[theme, sea].extend(blocks)
    if widgets:
        for theme in themes:
            if theme != default:
                packs[theme, 0].extend(packs[theme, "widget_sources"])
    cities, index = [], []
    for theme in themes:
        for city in config["cities"]:
            sea = city["sea"]
            pack_id = f"pack_{theme}_city_{city['id']}"
            blocks = packs[theme, sea]
            if not blocks:
                raise ValueError(f"empty {pack_id}")
            total = sum(b["size"] for b in blocks)
            sha = write_json(out / (pack_id + ".json"), dict(id=pack_id, blocks=blocks))
            item = dict(id=pack_id, theme=theme, sea=sea, name=city["name"],
                        size=total, version=config["version"], sha256=sha)
            cities.append(item)
            if sea == 0:
                index.append(dict(item, id="pack_theme_" + theme, main=pack_id))
    features = []
    for key, name in FEATURES.items():
        blocks = packs[default, key]
        pack_id = "pack_feature_" + key
        if not blocks or not all(packs[t, key] == blocks for t in themes):
            raise ValueError("expected shared feature pack " + key)
        sha = write_json(out / (pack_id + ".json"), dict(id=pack_id, blocks=blocks))
        features.append(dict(id=pack_id, feature=key, name=name, sha256=sha,
                             size=sum(b["size"] for b in blocks)))
    contents = dict(cities=cities, features=features)
    if backups:
        blocks = packs[default, "fallbacks"]
        sha = write_json(out / "pack_fallbacks.json", dict(id="pack_fallbacks", blocks=blocks))
        contents["fallbacks"] = dict(id="pack_fallbacks", sha256=sha, size=sum(b["size"] for b in blocks))
    if config.get("packed_icons"):
        blocks = packs[default, "icon_sources"]
        sha = write_json(out / "pack_icon_sources.json", dict(id="pack_icon_sources", blocks=blocks))
        contents["icon_sources"] = dict(id="pack_icon_sources", sha256=sha, size=sum(b["size"] for b in blocks))
    if widgets:
        blocks = packs[default, "widget_sources"]
        sha = write_json(out / "pack_widget_sources.json", dict(id="pack_widget_sources", blocks=blocks))
        contents["widget_sources"] = dict(id="pack_widget_sources", sha256=sha, size=sum(b["size"] for b in blocks))
    city_sha = write_json(out / "city_pack_catalog.json", contents)
    catalog = {k: v for k, v in config.items() if k != "cities"}
    if widgets:
        catalog["atlas_widgets"] = sorted(widgets.values())
    catalog.update(themes=index, city_catalog_sha256=city_sha,
                   sea_species=[dict(sea=sea, indices=sorted(ids)) for sea, ids in fish.items()])
    sha = write_json(out / "theme_catalog.json", catalog)
    write_json(out / "package-bootstrap.json", dict(sha256=sha, **catalog))
    return cities


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--default-theme", choices=THEMES)
    parser.add_argument("--orientation", choices=ORIENTATIONS)
    parser.add_argument("--locked", action="store_true")
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    config = json.loads(CONFIG.read_text("utf-8-sig"))
    for key in ("default_theme", "orientation"):
        if getattr(args, key):
            config[key] = getattr(args, key)
    if args.locked:
        config["allow_runtime_theme_switch"] = False
    out = args.out or ROOT / "dist" / ("cdn-" + config["default_theme"]) / "BuyuArt"
    for item in build(config, out, args.source):
        print(item["id"], item["size"], item["sha256"][:12])
