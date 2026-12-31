"""Check real CDN responses, package hashes, lossless payloads and cold-start boundaries."""
import argparse
import json
import struct
from pathlib import Path
from urllib.request import urlopen

from build_city_packs import BLOCK_LIMIT, CONFIG, ROOT, THEMES, classify, digest, zones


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
    cities = json.loads(get("city_pack_catalog.json", catalog["city_catalog_sha256"]))["cities"]
    themes = THEMES if boot["allow_runtime_theme_switch"] else (boot["default_theme"],)
    assert {t["id"] for t in catalog["themes"]} == {"pack_theme_" + t for t in themes}
    assert len(cities) == len(themes) * 4
    db = json.loads((source / "buyu-client/Assets/Resources/Buyu/art-database.json").read_text("utf-8-sig"))
    paths = {a["file"] for a in db["assets"]} | {f["file"] for c in db["clips"] for f in c["frames"]}
    cfg = json.loads(CONFIG.read_text("utf-8")) | boot
    fish = zones(cfg)
    classified = {p: classify(p, cfg, fish) for p in paths}
    seen = set()
    for city in cities:
        theme, sea = city["theme"], city["sea"]
        assert theme in themes and sea in fish and (theme, sea) not in seen
        seen.add((theme, sea))
        if sea == 1:
            theme_pack = next(t for t in boot["themes"] if t["theme"] == theme)
            assert theme_pack["sha256"] == city["sha256"] and theme_pack["main"] == city["id"]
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
            assert available.isdisjoint(downloaded[sha])
            available.update(downloaded[sha])
        expected = {p for p, key in classified.items() if key and key[0] in ("common", theme)
                    and sea in key[1] and (sea == 1 or 1 not in key[1])}
        assert expected == available, (city["id"], expected ^ available)
        stages = {p.split("/")[2] for p in available if p.startswith("assets/scenes/")}
        assert stages == {1: {"scene-harbor", "scene-shallow"}, 2: {"scene-coral"},
                          3: {"scene-deep"}, 4: {"scene-palace"}}[sea]
    print(f"Verified {len(seen)} packs, {len(downloaded)} blocks, "
          f"{sum(map(len, downloaded.values()))} original PNGs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", help="BuyuArt directory or HTTP(S) URL")
    parser.add_argument("--source", type=Path, default=ROOT)
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("verification requires assertions (do not use -O)")
    verify(args.base if "://" in args.base else Path(args.base).resolve().as_uri(), args.source)
