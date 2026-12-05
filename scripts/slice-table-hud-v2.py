"""
Slices the 3 gpt-image-2.6-sunburst (max, transparent) flagship UI masters into
exact 1:1 integer-pixel runtime sprites under buyu-image/buyu-image/assets/ui/table-hud-v2/,
cleans alpha fringe, clears the top-bar progress trough for live fill, emits
layout.json + runtime-catalog.table-hud-v2.json + repo-relative .generation.json receipts,
and renders offline true-font QA composites when --qa-dir is supplied.
"""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
IMG_ROOT = ROOT / "buyu-image" / "buyu-image"
DESIGN_DIR = IMG_ROOT / "designs" / "ui" / "table-hud-v2"
ASSET_DIR = IMG_ROOT / "assets" / "ui" / "table-hud-v2"
CATALOG_PATH = IMG_ROOT / "assets" / "runtime-catalog.table-hud-v2.json"
FONT_PATH = IMG_ROOT / "assets" / "fonts" / "LXGWWenKaiLite-Medium.ttf"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_alpha(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a <= 3:
                px[x, y] = (0, 0, 0, 0)
            elif a >= 248:
                px[x, y] = (r, g, b, 255)
    return im


def clear_top_progress_trough(top_master: Image.Image) -> Image.Image:
    """
    Replace the baked green fill inside the left progress trough (x=356..518, y=126..138
    in table-hud-chrome-master.png) by sampling the clean recessed empty-trough columns
    immediately to its right (x=522..578), so runtime Image.Type.Filled starts from 0%.
    """
    out = top_master.copy()
    px = out.load()
    sample_x0, sample_x1 = 524, 576
    sample_w = sample_x1 - sample_x0
    for y in range(125, 141):
        for x in range(358, 524):
            sx = sample_x0 + ((x - 358) % sample_w)
            px[x, y] = px[sx, y]
    return out


def scale_rect(rect, crop_x0, crop_y0, sx, sy):
    x0, y0, x1, y1 = rect
    rx = int(round((x0 - crop_x0) * sx))
    ry = int(round((y0 - crop_y0) * sy))
    rw = int(round((x1 - x0) * sx))
    rh = int(round((y1 - y0) * sy))
    return [rx, ry, rw, rh]


def sanitize_receipt(src_receipt_path: Path, rel_output_path: str, rel_source_master: str, out_sha: str, out_bytes: int, note: str) -> dict:
    raw = {}
    if src_receipt_path.is_file():
        raw = json.loads(src_receipt_path.read_text(encoding="utf-8-sig"))
    refs = []
    for r in raw.get("references", []):
        p = str(r).replace("\\", "/")
        if "/buyu-image/" in p:
            refs.append(p.split("/buyu-image/", 1)[1])
        else:
            refs.append(Path(p).name)
    return {
        "ok": True,
        "used_openai_api_key": bool(raw.get("used_openai_api_key", True)),
        "route": raw.get("route", "openai_images_api"),
        "endpoint": raw.get("endpoint", "https://api.openai.com/v1/images/edits"),
        "model_requested": raw.get("model_requested", "gpt-image-2.6-sunburst"),
        "quality_requested": raw.get("quality_requested", "max"),
        "size_requested": raw.get("size_requested", ""),
        "background_requested": raw.get("background_requested", "transparent"),
        "key_source": raw.get("key_source", "dpapi_slot_1"),
        "key_slot": raw.get("key_slot", 1),
        "key_label": raw.get("key_label", "account-1"),
        "key_masked": raw.get("key_masked", ""),
        "references": refs,
        "source_master": rel_source_master,
        "source_master_sha256": raw.get("sha256", ""),
        "output_path": rel_output_path,
        "sha256": out_sha,
        "bytes": out_bytes,
        "created_utc": raw.get("created_utc", ""),
        "slice_note": note,
    }


def sanitize_master_receipt_inplace(master_png: Path, rel_master_path: str):
    rec_path = Path(str(master_png) + ".generation.json")
    if not rec_path.is_file():
        return
    raw = json.loads(rec_path.read_text(encoding="utf-8-sig"))
    refs = []
    for r in raw.get("references", []):
        p = str(r).replace("\\", "/")
        if "/buyu-image/" in p:
            refs.append(p.split("/buyu-image/", 1)[1])
        else:
            refs.append(Path(p).name)
    raw["references"] = refs
    raw["output_path"] = rel_master_path
    rec_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--qa-dir", type=str, default="", help="Optional scratch dir for offline true-font QA composites")
    args = parser.parse_args()

    ASSET_DIR.mkdir(parents=True, exist_ok=True)

    hud_master_path = DESIGN_DIR / "table-hud-chrome-master.png"
    modal_master_path = DESIGN_DIR / "modal-window-shell-1680x944.png"
    card_master_path = DESIGN_DIR / "lobby-sea-card-shell.png"

    for p in (hud_master_path, modal_master_path, card_master_path):
        if not p.is_file():
            raise FileNotFoundError(f"Missing master PNG: {p}")

    # 1. Top Header Bar (cropped from table-hud-chrome-master.png -> 1548x178, 1:1 on 1920x1080)
    hud_master = Image.open(hud_master_path).convert("RGBA")
    hud_cleaned = clear_top_progress_trough(hud_master)
    top_crop_box = (16, 2, 1904, 218)  # 1888x216
    top_w, top_h = 1548, 178
    top_sx = top_w / (top_crop_box[2] - top_crop_box[0])
    top_sy = top_h / (top_crop_box[3] - top_crop_box[1])
    top_img = clean_alpha(hud_cleaned.crop(top_crop_box).resize((top_w, top_h), Image.Resampling.LANCZOS))
    top_out = ASSET_DIR / "top-header-bar.png"
    top_img.save(top_out, optimize=True)

    # 2. Bottom Control Dock (cropped from table-hud-chrome-master.png -> 980x170, 1:1 between Seat 0 & Seat 1)
    bot_crop_box = (332, 870, 1588, 1088)  # 1256x218
    bot_w, bot_h = 980, 170
    bot_sx = bot_w / (bot_crop_box[2] - bot_crop_box[0])
    bot_sy = bot_h / (bot_crop_box[3] - bot_crop_box[1])
    bot_img = clean_alpha(hud_master.crop(bot_crop_box).resize((bot_w, bot_h), Image.Resampling.LANCZOS))
    bot_out = ASSET_DIR / "bottom-control-dock.png"
    bot_img.save(bot_out, optimize=True)

    # 3. Modal Window Shell (native 1680x944 -> scale = 1.000!)
    modal_master = Image.open(modal_master_path).convert("RGBA")
    assert modal_master.size == (1680, 944), f"Unexpected modal size: {modal_master.size}"
    modal_img = clean_alpha(modal_master)
    modal_out = ASSET_DIR / "modal-window-shell-1680x944.png"
    modal_img.save(modal_out, optimize=True)

    # 4. Lobby Sea Card Shell (cropped from 768x960 -> 332x464, 1:1 in Harbor Lobby)
    card_master = Image.open(card_master_path).convert("RGBA")
    card_crop_box = (58, 23, 710, 933)  # 652x910
    card_w, card_h = 332, 464
    card_sx = card_w / (card_crop_box[2] - card_crop_box[0])
    card_sy = card_h / (card_crop_box[3] - card_crop_box[1])
    card_img = clean_alpha(card_master.crop(card_crop_box).resize((card_w, card_h), Image.Resampling.LANCZOS))
    card_out = ASSET_DIR / "lobby-sea-card-shell.png"
    card_img.save(card_out, optimize=True)

    # Exact top-left [x, y, w, h] pixel layout coordinates
    layout = {
        "schemaVersion": 1,
        "designResolution": [1920, 1080],
        "topHeaderBar": {
            "assetId": "ui/table-hud-v2/top-header-bar",
            "size": [top_w, top_h],
            "backSocket": scale_rect((74, 48, 178, 152), 16, 2, top_sx, top_sy),
            "avatarSocket": scale_rect((218, 46, 326, 154), 16, 2, top_sx, top_sy),
            "playerNameRect": scale_rect((346, 56, 610, 92), 16, 2, top_sx, top_sy),
            "playerSubtitleRect": scale_rect((346, 92, 610, 120), 16, 2, top_sx, top_sy),
            "progressTrackRect": scale_rect((356, 125, 586, 139), 16, 2, top_sx, top_sy),
            "seaTitleRect": scale_rect((780, 56, 1138, 128), 16, 2, top_sx, top_sy),
            "roomSubtitleRect": scale_rect((832, 160, 1086, 198), 16, 2, top_sx, top_sy),
            "coinCapsuleRect": scale_rect((1254, 68, 1396, 126), 16, 2, top_sx, top_sy),
            "coinPlusRect": scale_rect((1396, 68, 1456, 128), 16, 2, top_sx, top_sy),
            "jadeCapsuleRect": scale_rect((1490, 68, 1628, 126), 16, 2, top_sx, top_sy),
            "jadePlusRect": scale_rect((1628, 68, 1688, 128), 16, 2, top_sx, top_sy),
            "settingsSocket": scale_rect((1742, 48, 1846, 152), 16, 2, top_sx, top_sy),
        },
        "bottomControlDock": {
            "assetId": "ui/table-hud-v2/bottom-control-dock",
            "size": [bot_w, bot_h],
            "skillTrayRect": scale_rect((434, 950, 886, 1028), 332, 870, bot_sx, bot_sy),
            "betMinusSocket": scale_rect((930, 960, 994, 1024), 332, 870, bot_sx, bot_sy),
            "betReadoutRect": scale_rect((1002, 954, 1138, 1028), 332, 870, bot_sx, bot_sy),
            "betPlusSocket": scale_rect((1148, 960, 1212, 1024), 332, 870, bot_sx, bot_sy),
            "actionTrayRect": scale_rect((1248, 950, 1484, 1028), 332, 870, bot_sx, bot_sy),
        },
        "modalWindowShell": {
            "assetId": "ui/table-hud-v2/modal-window-shell-1680x944",
            "size": [1680, 944],
            "titlePlaqueRect": [616, 60, 452, 68],
            "closeHitboxRect": [1510, 50, 104, 104],
            "contentAreaRect": [240, 246, 1228, 628],
        },
        "lobbySeaCardShell": {
            "assetId": "ui/table-hud-v2/lobby-sea-card-shell",
            "size": [card_w, card_h],
            "titlePlaqueRect": scale_rect((140, 88, 628, 178), 58, 23, card_sx, card_sy),
            "portalRect": scale_rect((104, 204, 664, 656), 58, 23, card_sx, card_sy),
            "footerApronRect": scale_rect((100, 664, 668, 886), 58, 23, card_sx, card_sy),
            "subtitleRect": scale_rect((110, 676, 658, 738), 58, 23, card_sx, card_sy),
            "ctaCenter": [
                int(round((384 - 58) * card_sx)),
                int(round((812 - 23) * card_sy)),
            ],
        },
    }

    layout_path = ASSET_DIR / "layout.json"
    layout_path.write_text(json.dumps(layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Sanitize master receipts in-place (repo-relative paths for cross-machine portability)
    sanitize_master_receipt_inplace(hud_master_path, "designs/ui/table-hud-v2/table-hud-chrome-master.png")
    sanitize_master_receipt_inplace(modal_master_path, "designs/ui/table-hud-v2/modal-window-shell-1680x944.png")
    sanitize_master_receipt_inplace(card_master_path, "designs/ui/table-hud-v2/lobby-sea-card-shell.png")

    # Write per-asset .generation.json receipts + runtime-catalog.table-hud-v2.json
    slices = [
        (
            "ui/table-hud-v2/top-header-bar",
            "捕鱼桌顶部统一导航横幅 (1:1)",
            top_out,
            top_w,
            top_h,
            hud_master_path,
            "designs/ui/table-hud-v2/table-hud-chrome-master.png",
            "Cropped top HUD bar (16,2,1904,218), cleared progress trough, Lanczos3 1548x178 + alpha cleanup.",
        ),
        (
            "ui/table-hud-v2/bottom-control-dock",
            "捕鱼桌底部技能炮台控制坞 (1:1)",
            bot_out,
            bot_w,
            bot_h,
            hud_master_path,
            "designs/ui/table-hud-v2/table-hud-chrome-master.png",
            "Cropped bottom dock (332,870,1588,1088), Lanczos3 980x170 + alpha cleanup.",
        ),
        (
            "ui/table-hud-v2/modal-window-shell-1680x944",
            "道家Q版旗舰全屏弹窗外壳 (1:1)",
            modal_out,
            1680,
            944,
            modal_master_path,
            "designs/ui/table-hud-v2/modal-window-shell-1680x944.png",
            "Native 1680x944 1:1 modal shell + alpha cleanup.",
        ),
        (
            "ui/table-hud-v2/lobby-sea-card-shell",
            "仙港大厅海域透空框卡牌外壳 (1:1)",
            card_out,
            card_w,
            card_h,
            card_master_path,
            "designs/ui/table-hud-v2/lobby-sea-card-shell.png",
            "Cropped card bounds (58,23,710,933), Lanczos3 332x464 + alpha cleanup.",
        ),
    ]

    catalog_assets = []
    for aid, name, out_path, w, h, src_master, rel_master, note in slices:
        out_sha = sha256_file(out_path)
        out_bytes = out_path.stat().st_size
        rel_out = out_path.relative_to(IMG_ROOT).as_posix()
        rec = sanitize_receipt(Path(str(src_master) + ".generation.json"), rel_out, rel_master, out_sha, out_bytes, note)
        Path(str(out_path) + ".generation.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        catalog_assets.append({
            "id": aid,
            "name": name,
            "category": "ui",
            "status": "approved_v2_1to1",
            "file": rel_out,
            "width": w,
            "height": h,
            "anchor": [0.5, 0.5],
            "displaySize": [w, h],
            "sha256": out_sha,
        })

    catalog = {
        "packId": "table-hud-v2",
        "description": "1:1 integer-pixel Daoist Q-style flagship HUD, modal, and lobby sea card shells generated via gpt-image-2.6-sunburst (max).",
        "assets": catalog_assets,
        "clips": [],
    }
    CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Sliced {len(catalog_assets)} 1:1 runtime PNGs + layout.json + {CATALOG_PATH.name}")

    # Offline true-font QA composite verification
    if args.qa_dir:
        qa_dir = Path(args.qa_dir)
        qa_dir.mkdir(parents=True, exist_ok=True)
        font_file = str(FONT_PATH) if FONT_PATH.is_file() else None
        f28 = ImageFont.truetype(font_file, 28) if font_file else ImageFont.load_default()
        f22 = ImageFont.truetype(font_file, 22) if font_file else ImageFont.load_default()
        f18 = ImageFont.truetype(font_file, 18) if font_file else ImageFont.load_default()
        f14 = ImageFont.truetype(font_file, 14) if font_file else ImageFont.load_default()

        # QA 1: 1920x1080 Fishing Table Top + Bottom Dock over real shallow sea scene
        sea = Image.open(IMG_ROOT / "assets" / "scenes" / "scene-shallow" / "scene-shallow.png").convert("RGBA").resize((1920, 1080))
        top_x = (1920 - top_w) // 2
        top_y = 2
        sea.alpha_composite(top_img, (top_x, top_y))
        bot_x = (1920 - bot_w) // 2
        bot_y = 1080 - bot_h - 4
        sea.alpha_composite(bot_img, (bot_x, bot_y))
        d = ImageDraw.Draw(sea)
        th = layout["topHeaderBar"]
        for key, text, font, fill in [
            ("playerNameRect", "青云渔仙", f18, (28, 62, 51, 255)),
            ("playerSubtitleRect", "关羽 · 青龙斩王", f14, (71, 97, 87, 255)),
            ("seaTitleRect", "青澜浅海", f28, (253, 245, 222, 255)),
            ("roomSubtitleRect", "房间 #8001", f18, (255, 230, 122, 255)),
            ("coinCapsuleRect", "20,000", f18, (158, 87, 10, 255)),
            ("jadeCapsuleRect", "120", f18, (28, 62, 51, 255)),
        ]:
            rx, ry, rw, rh = th[key]
            d.rectangle([top_x + rx, top_y + ry, top_x + rx + rw, top_y + ry + rh], outline=(255, 0, 0, 160), width=1)
            d.text((top_x + rx + rw // 2, top_y + ry + rh // 2), text, font=font, fill=fill, anchor="mm")
        px, py, pw, ph = th["progressTrackRect"]
        d.rectangle([top_x + px, top_y + py, top_x + px + int(pw * 0.65), top_y + py + ph], fill=(46, 204, 113, 230))
        bd = layout["bottomControlDock"]
        for key in ("skillTrayRect", "betMinusSocket", "betReadoutRect", "betPlusSocket", "actionTrayRect"):
            rx, ry, rw, rh = bd[key]
            d.rectangle([bot_x + rx, bot_y + ry, bot_x + rx + rw, bot_y + ry + rh], outline=(0, 255, 255, 200), width=1)
        brx, bry, brw, brh = bd["betReadoutRect"]
        d.text((bot_x + brx + brw // 2, bot_y + bry + brh // 2 - 10), "10 倍", font=f22, fill=(28, 62, 51, 255), anchor="mm")
        d.text((bot_x + brx + brw // 2, bot_y + bry + brh // 2 + 14), "葫芦炮", font=f14, fill=(158, 87, 10, 255), anchor="mm")
        sea.save(qa_dir / "qa_table_hud.png")

        # QA 2: Modal shell 1680x944
        mqa = Image.new("RGBA", (1920, 1080), (6, 16, 20, 255))
        mx, my = (1920 - 1680) // 2, (1080 - 944) // 2
        mqa.alpha_composite(modal_img, (mx, my))
        md = ImageDraw.Draw(mqa)
        ml = layout["modalWindowShell"]
        for key, col in [("titlePlaqueRect", (255, 220, 0, 220)), ("closeHitboxRect", (255, 0, 0, 220)), ("contentAreaRect", (0, 200, 255, 220))]:
            rx, ry, rw, rh = ml[key]
            md.rectangle([mx + rx, my + ry, mx + rx + rw, my + ry + rh], outline=col, width=2)
        tx, ty, tw, thh = ml["titlePlaqueRect"]
        md.text((mx + tx + tw // 2, my + ty + thh // 2), "仙港商城 · 良心外观", font=f28, fill=(253, 245, 222, 255), anchor="mm")
        mqa.save(qa_dir / "qa_modal_shell.png")

        # QA 3: Lobby sea card with real sea thumbnail behind transparent portal
        cqa = Image.new("RGBA", (card_w + 40, card_h + 40), (18, 40, 48, 255))
        cl = layout["lobbySeaCardShell"]
        prx, pry, prw, prh = cl["portalRect"]
        thumb = Image.open(IMG_ROOT / "assets" / "scenes" / "scene-coral" / "scene-coral.png").convert("RGBA").resize((prw, prh), Image.Resampling.LANCZOS)
        cqa.alpha_composite(thumb, (20 + prx, 20 + pry))
        cqa.alpha_composite(card_img, (20, 20))
        cd = ImageDraw.Draw(cqa)
        tx, ty, tw, thh = cl["titlePlaqueRect"]
        cd.text((20 + tx + tw // 2, 20 + ty + thh // 2), "灵珊瑚礁", font=f22, fill=(253, 245, 222, 255), anchor="mm")
        sx, sy, sw, sh = cl["subtitleRect"]
        cd.text((20 + sx + sw // 2, 20 + sy + sh // 2), "10-100 倍 · 灵锦鲤出没", font=f14, fill=(28, 62, 51, 255), anchor="mm")
        cqa.save(qa_dir / "qa_lobby_card.png")
        print(f"Saved offline QA composites in {qa_dir}")


if __name__ == "__main__":
    main()
