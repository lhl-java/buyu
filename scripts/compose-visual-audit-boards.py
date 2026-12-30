#!/usr/bin/env python3
"""
Composes side-by-side comparison boards (Approved Codex Master vs Unity 1:1 scale=1.000 Live Screenshot)
across all 3 themes (dao_q / coc_cartoon / native) and both independent orientations (Landscape 1920x1080 & Portrait 1080x1920).
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
IMG_ROOT = ROOT / "buyu-image" / "buyu-image"
AUDIT_DIR = ROOT / "buyu-client" / "Logs" / "UiVisualAudit"
BOARDS_DIR = AUDIT_DIR / "SideBySideBoards"
FONT_PATH = IMG_ROOT / "assets" / "fonts" / "LXGWWenKaiLite-Medium.ttf"


def load_font(sz: int):
    if FONT_PATH.is_file():
        return ImageFont.truetype(str(FONT_PATH), sz)
    return ImageFont.load_default()


def make_board(left_path: Path, right_path: Path, left_caption: str, right_caption: str, out_name: str):
    if not left_path.is_file() or not right_path.is_file():
        print(f"[skip] missing {left_path} or {right_path}")
        return
    im_l = Image.open(left_path).convert("RGBA")
    im_r = Image.open(right_path).convert("RGBA")

    # Composite transparent master over soft dark-ocean backdrop so alpha edges are clearly visible
    bg_l = Image.new("RGBA", im_l.size, (14, 38, 46, 255))
    bg_l.alpha_composite(im_l)
    im_l = bg_l.convert("RGB")
    im_r = im_r.convert("RGB")

    # Match height to right (live screenshot) while preserving aspect
    th = min(960, im_r.height)
    lw = int(im_l.width * (th / im_l.height))
    rw = int(im_r.width * (th / im_r.height))
    im_l = im_l.resize((lw, th), Image.Resampling.LANCZOS)
    im_r = im_r.resize((rw, th), Image.Resampling.LANCZOS)

    pad = 24
    hdr = 64
    board = Image.new("RGB", (lw + rw + pad * 3, th + hdr + pad), (18, 26, 32))
    draw = ImageDraw.Draw(board)
    f = load_font(26)
    draw.text((pad + lw // 2, hdr // 2), left_caption, fill=(248, 224, 156), font=f, anchor="mm")
    draw.text((pad * 2 + lw + rw // 2, hdr // 2), right_caption, fill=(144, 240, 212), font=f, anchor="mm")
    board.paste(im_l, (pad, hdr))
    board.paste(im_r, (pad * 2 + lw, hdr))

    BOARDS_DIR.mkdir(parents=True, exist_ok=True)
    out = BOARDS_DIR / out_name
    board.save(out, format="PNG")
    print(f"[board] wrote {out.relative_to(ROOT).as_posix()} ({board.width}x{board.height})")


def main():
    pairs = [
        (
            IMG_ROOT / "designs/ui/ui-fidelity-v3/modal-window-shell-v3-1680x944.png",
            AUDIT_DIR / "03-modal-shop-1920x1080.png",
            "定稿母图 (dao_q 横屏 1680×944)",
            "Unity 实机 1:1 (dao_q 横屏 1920×1080 scale=1.000)",
            "board-01-dao-q-landscape-modal.png",
        ),
        (
            IMG_ROOT / "designs/themes/coc_cartoon/ui/landscape/coc-landscape-modal-master-1680x944.png",
            AUDIT_DIR / "30-theme-coc-landscape-modal-1920x1080.png",
            "定稿母图 (coc_cartoon 横屏 1680×944)",
            "Unity 实机 1:1 (coc_cartoon 横屏 1920×1080 scale=1.000)",
            "board-02-coc-landscape-modal.png",
        ),
        (
            IMG_ROOT / "designs/themes/native/ui/landscape/native-landscape-modal-master-1680x944.png",
            AUDIT_DIR / "33-theme-native-landscape-modal-1920x1080.png",
            "定稿母图 (native 琉璃幻海 横屏 1680×944)",
            "Unity 实机 1:1 (native 横屏 1920×1080 scale=1.000)",
            "board-03-native-landscape-modal.png",
        ),
        (
            IMG_ROOT / "designs/themes/coc_cartoon/maps/coc-sea-stage-master.png",
            AUDIT_DIR / "31-theme-coc-landscape-table-1920x1080.png",
            "定稿海域母图 (coc_cartoon 三层分离)",
            "Unity 实机渔桌 (coc_cartoon 联机 4 座 + 2D骨骼伴宠)",
            "board-04-coc-landscape-table.png",
        ),
        (
            IMG_ROOT / "designs/themes/native/maps/native-sea-stage-master.png",
            AUDIT_DIR / "34-theme-native-landscape-table-1920x1080.png",
            "定稿海域母图 (.dream-loop/target.png)",
            "Unity 实机渔桌 (native 琉璃幻海 + 水波焦散 + 2D骨骼)",
            "board-05-native-landscape-table.png",
        ),
        (
            IMG_ROOT / "designs/themes/dao_q/ui/portrait/dao-q-portrait-ui-master.png",
            AUDIT_DIR / "36-portrait-dao-q-modal-1080x1920.png",
            "独立竖屏母图 (dao_q 1088×1920)",
            "Unity 实机竖屏 (dao_q 1080×1920 显式锚点 scale=1.000)",
            "board-06-dao-q-portrait-modal.png",
        ),
        (
            IMG_ROOT / "designs/themes/coc_cartoon/ui/portrait/coc-portrait-ui-master.png",
            AUDIT_DIR / "38-portrait-coc-modal-1080x1920.png",
            "独立竖屏母图 (coc_cartoon 1088×1920)",
            "Unity 实机竖屏 (coc_cartoon 1080×1920 scale=1.000)",
            "board-07-coc-portrait-modal.png",
        ),
        (
            IMG_ROOT / "designs/themes/native/ui/portrait/native-portrait-ui-master.png",
            AUDIT_DIR / "40-portrait-native-modal-1080x1920.png",
            "独立竖屏母图 (native 1088×1920)",
            "Unity 实机竖屏 (native 1080×1920 scale=1.000)",
            "board-08-native-portrait-modal.png",
        ),
    ]
    for lp, rp, lc, rc, out in pairs:
        make_board(lp, rp, lc, rc, out)


if __name__ == "__main__":
    main()
