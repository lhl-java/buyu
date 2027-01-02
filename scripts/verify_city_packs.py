"""Check real CDN responses, package hashes, lossless payloads and cold-start boundaries."""
import argparse
import json
import struct
from pathlib import Path
from urllib.request import urlopen

from build_city_packs import ARCHIVE_ONLY, BLOCK_LIMIT, BOOT_ART, CONFIG, FEATURES, ROOT, THEMES, classify, digest, packed_widgets, zones


def verify_web_atlas(url, theme, pin=None):
    with urlopen(url.rstrip("/") + "/web-atlas.json", timeout=30) as response:
        raw = response.read()
    if pin is not None and raw != pin.read_bytes():
        raise ValueError("CDN and player atlas pins differ")
    pack = json.loads(raw)
    if pack.get("theme") != theme or not pack.get("blocks"):
        raise ValueError("wrong WebGL atlas")
    blocks = {}
    for block in pack["blocks"]:
        sha = block["sha256"]
        if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("invalid atlas hash")
        name = "blocks/" + sha + ".bin"
        with urlopen(url.rstrip("/") + "/" + name, timeout=30) as response:
            data = response.read()
        if (not 0 < len(data) == block["size"] <= BLOCK_LIMIT or digest(data) != sha
                or (not blocks and not data.startswith(b"UnityFS\x00")) or name in blocks):
            raise ValueError("damaged WebGL atlas " + name)
        blocks[name] = len(data)
    return blocks


def verify(url, source=ROOT):
    downloaded = {}

    def get(path, sha=None):
        with urlopen(url.rstrip("/") + "/" + path, timeout=30) as response:
            data = response.read()
        if sha and digest(data) != sha:
            raise ValueError("wrong SHA-256 for " + path)
        return data

    boot = json.loads(get("package-bootstrap.json"))
    catalog = json.loads(get("theme_catalog.json", boot.pop("sha256")))
    assert catalog == boot
    index = json.loads(get("city_pack_catalog.json", catalog["city_catalog_sha256"]))
    cities, features = index["cities"], index["features"]
    assert len(features) == len(FEATURES) and {f["feature"] for f in features} == set(FEATURES)
    themes = THEMES if boot["allow_runtime_theme_switch"] else (boot["default_theme"],)
    assert {t["id"] for t in catalog["themes"]} == {"pack_theme_" + t for t in themes}
    assert len(cities) == len(themes) * 5
    db = json.loads((source / "buyu-client/Assets/Resources/Buyu/art-database.json").read_text("utf-8-sig"))
    paths = {a["file"] for a in db["assets"]} | {f["file"] for c in db["clips"] for f in c["frames"]}
    cfg = json.loads(CONFIG.read_text("utf-8")) | boot
    fish = zones(cfg)
    assert catalog["sea_species"] == [dict(sea=sea, indices=sorted(ids)) for sea, ids in fish.items()]
    # Check the actual frame dependencies independently of the exporter's grouping.
    thumbnails, clips = set(), {}
    for clip in db["clips"]:
        if clip["actorId"].split("-")[0].isdigit():
            species = int(clip["actorId"].split("-")[0])
            clips.setdefault(species, set()).update(f["file"] for f in clip["frames"])
            if clip["action"] == "swim":
                thumbnails.add(clip["frames"][0]["file"])
    assert set(clips) == set.union(*fish.values()) and len(thumbnails) == len(clips)
    animation_paths = set.union(*clips.values())
    harbor = {}
    classified = {p: classify(p, cfg, fish) for p in paths}
    default_face = "assets/characters/portraits/fisher.png"
    faces = {p for p in paths if p.startswith("assets/characters/portraits/") or
             p.startswith("assets/characters/classics-") and p.endswith("-portrait.png")} - {default_face}
    assert len(faces) == 14
    def read_pack(city):
        pack = json.loads(get(city["id"] + ".json", city["sha256"]))
        assert pack["id"] == city["id"] and sum(b["size"] for b in pack["blocks"]) == city["size"]
        available = set()
        for block in pack["blocks"]:
            sha = block["sha256"]
            if sha not in downloaded:
                data = get("blocks/" + sha + ".bin", sha)
                assert 0 < len(data) == block["size"] <= BLOCK_LIMIT
                pos, entries = 0, set()
                while pos < len(data):
                    n, size = struct.unpack_from("<II", data, pos)
                    pos += 8
                    path = data[pos:pos+n].decode()
                    pos += n
                    assert path in paths and path not in entries
                    assert (source / "buyu-image/buyu-image" / path).read_bytes() == data[pos:pos+size], path
                    entries.add(path)
                    pos += size
                assert pos == len(data)
                downloaded[sha] = entries
            if downloaded[sha] & faces or "portrait" in block:
                assert downloaded[sha] == {block["portrait"]} and block["portrait"] in faces
            if cfg["orientation"] == "both":
                portrait = {p for p in downloaded[sha] if "/ui/portrait/" in p}
                assert portrait == (downloaded[sha] if block.get("portraitOnly") else set())
            else:
                assert "portraitOnly" not in block
            assert available.isdisjoint(downloaded[sha])
            available.update(downloaded[sha])
        return available

    expected_backups = {"assets/ui/" + old + ".png" for old, current in (
        ("table-hud-v2/modal-window-shell-1680x944", "ui-fidelity-v3/modal-window-shell-v3-1680x944"),
        ("runtime-panel/panel-runtime", "ui-fidelity-v3/compact-dialog-shell-v3"),
        ("panels/list-row", "ui-fidelity-v3/row-clean-ivory"),
        ("panels/panel-compact", "ui-fidelity-v3/detail-panel-ivory")
    ) if {"assets/ui/" + old + ".png", "assets/ui/" + current + ".png"} <= paths}
    expected_backups |= {"assets/" + key + ".png" for key in ARCHIVE_ONLY} & paths
    if expected_backups:
        assert index["fallbacks"]["id"] == "pack_fallbacks"
        assert read_pack(index["fallbacks"]) == expected_backups
        for legacy in expected_backups:
            classified[legacy] = ("common", ("fallbacks",))
    else:
        assert "fallbacks" not in index
    icons = {p for p in paths if p.startswith(("assets/icons/", "assets/skills/"))}
    if cfg.get("packed_icons"):
        assert boot["default_theme"] in THEMES and index["icon_sources"]["id"] == "pack_icon_sources"
        assert read_pack(index["icon_sources"]) == icons
    else:
        assert "icon_sources" not in index
    widgets = packed_widgets(db, cfg)
    if widgets:
        assert boot["atlas_widgets"] == sorted(widgets.values())
        assert index["widget_sources"]["id"] == "pack_widget_sources"
        assert read_pack(index["widget_sources"]) == set(widgets)
    else:
        assert "widget_sources" not in index and "atlas_widgets" not in boot
    medals = {"assets/ornaments/medal-silver.png", "assets/ornaments/medal-bronze.png"}
    slots = {"assets/ui/hud/slot-" + name + ".png" for name in ("normal", "empty", "selected", "locked")}
    controls = {"assets/ui/hud/" + kind + "-" + value + ".png"
                for kind in ("toggle", "checkbox") for value in ("on", "off")}
    controls.add("assets/ui/additions/slider-thumb-pressed.png")
    marker = "assets/ornaments/stage-marker.png"
    pets = {f"assets/themes/shared/pet-{key}.png"
            for key in ("xuangui", "jade-qilin", "crystal-kun", "fortune-koi")}
    pet_block = None
    for item in features:
        key = item["feature"]
        assert item["id"] == "pack_feature_" + key
        available = read_pack(item)
        if boot.get("defer_pet_portraits"):
            assert available & pets == (pets if key == "shop" else set())
            if key == "shop":
                pet_block, = [sha for sha, entries in downloaded.items() if pets <= entries]
        assert available == {p for p, k in classified.items() if k and key in k[1]}
        assert available & animation_paths == (thumbnails if key == "codex" else set())
        assert available & medals == (medals if key == "ranking" else set())
        assert available & slots == (slots if key == "bag" else set())
        assert available & controls == (controls if key == "settings" else set())
        assert (marker in available) == (key == "events")
        assert available & faces == (faces if key in ("friends", "profile", "ranking") else set())
        if key == "friends":
            assert available == faces | {"assets/ui/ui-fidelity-v4/signin-fishing-hero.png"}
        if key == "rooms":
            assert available == {"assets/" + c["barrelAssetId"] + ".png" for c in db["cannons"]}
    seen = set()
    for city in cities:
        theme, sea = city["theme"], city["sea"]
        assert theme in themes and (sea == 0 or sea in fish) and (theme, sea) not in seen
        assert city["id"] == f"pack_{theme}_city_{cfg['cities'][sea]['id']}"
        seen.add((theme, sea))
        if sea == 0:
            theme_pack = next(t for t in boot["themes"] if t["theme"] == theme)
            assert theme_pack["sha256"] == city["sha256"] and theme_pack["main"] == city["id"]
        available = read_pack(city)
        expected = {p for p, key in classified.items() if key and key[0] in ("common", theme) and sea in key[1]}
        if sea == 0:
            if theme == boot["default_theme"]:
                expected.difference_update(widgets)
                assert available.isdisjoint(widgets)
            else:
                assert set(widgets) <= available
        assert expected == available, (city["id"], expected ^ available)
        assert (default_face in available) == (sea == 0)
        assert available & faces == (set() if sea == 0 else faces)
        assert available.isdisjoint(BOOT_ART)
        if boot.get("defer_pet_portraits"):
            assert pet_block and (available & pets) == (pets if sea else set())
            if sea:
                manifest = json.loads(get(city["id"] + ".json", city["sha256"]))
                assert pet_block in {part["sha256"] for part in manifest["blocks"]}
        layers = {p for p in paths if p.startswith(f"assets/themes/{theme}/characters/rig-pet-")}
        if boot.get("defer_pet_layers"):
            assert available & layers == (layers if sea else set()), (city["id"], "companion layers")
        for deferred in ("assets/ornaments/aim-gold.png", "assets/ui/spring-festival-v1/celebration-banner.png"):
            assert (deferred in available) == (sea != 0), (city["id"], deferred)
        assert available.isdisjoint(slots | controls | {marker})
        if sea == 0:
            assert "assets/ui/ui-fidelity-v3/table-pill-jade.png" in available, "missing cannon badge source"
            assert "assets/ui/additions/slider-thumb-normal.png" in available, "missing download progress handle"
            assert available.isdisjoint(medals)
            assert available & icons == (set() if cfg.get("packed_icons") else icons)
            assert not any(p.startswith(("assets/cannons/", "assets/characters/dao-child/")) for p in available)
            assert not available & animation_paths
            assert not any(p.startswith(("assets/illustrations/", "assets/ui/multiplayer-",
                                         "assets/animations/dao-child/idle/", "assets/fx/")) for p in available)
            assert not any(p.startswith("assets/fish/") for p in available)
            harbor[theme] = available
        else:
            assert medals <= available
            assert available.isdisjoint(harbor[theme])
            assert available & animation_paths == set.union(*(clips[i] for i in fish[sea]))
            assert all(p in available for p in paths if p.startswith(("assets/fx/", "assets/cannons/")))
        stages = {p.split("/")[2] for p in available if p.startswith("assets/scenes/")}
        assert stages == {0: {"scene-harbor"}, 1: {"scene-shallow"}, 2: {"scene-coral"},
                          3: {"scene-deep"}, 4: {"scene-palace"}}[sea]
    # A PNG may belong to several manifests, always by reference to the same block.
    originals = set.union(*downloaded.values())
    assert len(originals) == sum(map(len, downloaded.values()))
    assert originals == {p for p, k in classified.items() if k and k[0] in ("common", *themes)}
    print(f"Verified {len(seen)} cities, {len(features)} features, {len(downloaded)} blocks, "
          f"{sum(map(len, downloaded.values()))} original PNGs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", help="BuyuArt directory or HTTP(S) URL")
    parser.add_argument("--source", type=Path, default=ROOT)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("verification requires assertions (do not use -O)")
    verify(args.base if "://" in args.base else Path(args.base).resolve().as_uri(), args.source)
