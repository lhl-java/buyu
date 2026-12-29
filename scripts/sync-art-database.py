"""
Merges buyu-image baseline unity/BuyuClient/Assets/Resources/Buyu/art-database.json
with assets/runtime-catalog.multiplayer-v1.json and runtime-catalog.multiplayer-v2.json
into buyu-client's runtime art-database.json (idempotent; preserves all 924 baseline PNGs
& 89 clips, adds 112 multiplayer-v1 PNGs & 7 clips, and adds 17 multiplayer-v2 PNGs
(5 combat items + 3 Daoist Q-style classics heroes: Guan Yu, Lu Zhishen, Sun Wukong) & 1 clip).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG_ROOT = ROOT / "buyu-image" / "buyu-image"
BASE_DB_PATH = IMG_ROOT / "unity" / "BuyuClient" / "Assets" / "Resources" / "Buyu" / "art-database.json"
EXTRA_CATALOGS = [
    IMG_ROOT / "assets" / "runtime-catalog.multiplayer-v1.json",
    IMG_ROOT / "assets" / "runtime-catalog.multiplayer-v2.json",
    IMG_ROOT / "assets" / "runtime-catalog.guardian-classics-v2.json",
    IMG_ROOT / "assets" / "runtime-catalog.multiplayer-v3.json",
    IMG_ROOT / "assets" / "runtime-catalog.spring-festival-v1.json",
    IMG_ROOT / "assets" / "runtime-catalog.monetization-v1.json",
    IMG_ROOT / "assets" / "runtime-catalog.tournament-v1.json",
    IMG_ROOT / "assets" / "runtime-catalog.table-hud-v2.json",
    IMG_ROOT / "assets" / "runtime-catalog.ui-fidelity-v3.json",
    IMG_ROOT / "assets" / "runtime-catalog.ui-fidelity-v4.json",
    IMG_ROOT / "assets" / "runtime-catalog.gameplay-v5.json",
    IMG_ROOT / "assets" / "runtime-catalog.ui-fidelity-v6.json",
    IMG_ROOT / "assets" / "runtime-catalog.themes-v6.json",
]
OUT_DB_PATH = ROOT / "buyu-client" / "Assets" / "Resources" / "Buyu" / "art-database.json"


def source_nineslice_to_unity(ns):
    """Convert source [L, T, R, B] to Unity pixel border [L, B, R, T]."""
    if not ns or len(ns) != 4:
        return None
    return [float(ns[0]), float(ns[3]), float(ns[2]), float(ns[1])]


def main():
    base = json.loads(BASE_DB_PATH.read_text(encoding="utf-8"))

    # Lookup existing Boss swim display size so enrage-coop matches exact Boss scale
    swim_display_by_actor = {}
    for c in base["clips"]:
        if c.get("action") == "swim" and c.get("frames"):
            f0 = c["frames"][0]
            swim_display_by_actor[c["actorId"]] = (f0["displayWidth"], f0["displayHeight"])

    # Display sizes for new FX clips (kept proportional to stage 1920x1080)
    fx_display_sizes = {
        "fx-muzzle-flash": (140.0, 140.0),
        "fx-coin-flight": (64.0, 64.0),
        "fx-net-mid": (220.0, 220.0),
        "fx-net-high": (260.0, 260.0),
        "fx-guard-rebound": (256.0, 256.0),
        "fx-guanhai-xianjian-burst": (420.0, 420.0),
    }
    static_display_overrides = {
        "cannons/projectiles/guanhai-xianjian": [118.0, 118.0],
        "ui/multiplayer-v3/spring-fortune-wheel-disc": [540.0, 540.0],
        "ui/multiplayer-v3/spring-fortune-wheel-frame": [540.0, 540.0],
        "ui/multiplayer-v3/spring-fortune-wheel-button": [540.0, 540.0],
    }
    # Unity Sprite.border [left, bottom, right, top] overrides for HUD chrome strips
    # whose center bands are flat parchment/jade so wide/tall scaling never distorts end-caps.
    nineslice_unity_overrides = {
        "ui/hud/resource-capsule": [96.0, 26.0, 96.0, 26.0],
        "ui/hud/bottom-rail": [112.0, 32.0, 112.0, 32.0],
        "ui/multiplayer-v1/seat-self-badge": [116.0, 36.0, 116.0, 36.0],
    }

    for a in base["assets"]:
        if a["id"] in nineslice_unity_overrides:
            a["nineSlice"] = nineslice_unity_overrides[a["id"]]

    existing_asset_ids = {a["id"] for a in base["assets"]}
    existing_clip_ids = {c["id"] for c in base["clips"]}
    added_static = 0
    added_clips = 0

    for cat_path in EXTRA_CATALOGS:
        if not cat_path.is_file():
            continue
        mp = json.loads(cat_path.read_text(encoding="utf-8"))
        mp_by_id = {a["id"]: a for a in mp.get("assets", [])}
        mp_by_file = {a["file"]: a for a in mp.get("assets", [])}

        for a in mp.get("assets", []):
            # Static items (skip animation frames which live inside clips[])
            if "/frame-" in a.get("file", ""):
                continue
            if a["id"] in existing_asset_ids:
                continue
            anchor = a.get("anchor") or [0.5, 0.5]
            disp = static_display_overrides.get(a["id"]) or a.get("displaySize") or [a["width"], a["height"]]
            entry = {
                "id": a["id"],
                "name": a.get("name", a["id"]),
                "category": a.get("category", "ui"),
                "status": a.get("status", "candidate_pending_user_visual_review"),
                "file": a["file"],
                "width": int(a["width"]),
                "height": int(a["height"]),
                "pivotX": float(anchor[0]),
                "pivotY": float(anchor[1]),
                "displayWidth": float(disp[0]),
                "displayHeight": float(disp[1]),
                "durationMs": 0.0,
                "sha256": a.get("sha256", ""),
            }
            ns = nineslice_unity_overrides.get(a["id"]) or source_nineslice_to_unity(a.get("nineSlice"))
            if ns:
                entry["nineSlice"] = ns
            base["assets"].append(entry)
            existing_asset_ids.add(a["id"])
            added_static += 1

        for c in mp.get("clips", []):
            cid = c["id"]
            if cid in existing_clip_ids:
                continue

            root = c.get("root") or [0.5, 0.5]
            durations = c.get("durationsMs") or c.get("previewFrameDurationsMs") or []
            fps = c.get("fps") or (1000.0 / (sum(durations) / len(durations)) if durations else 16.0)

            if "/" in cid:
                actor_id, action = cid.split("/", 1)
            else:
                actor_id, action = cid, "fx"

            if actor_id in swim_display_by_actor:
                disp_w, disp_h = swim_display_by_actor[actor_id]
            elif cid in fx_display_sizes:
                disp_w, disp_h = fx_display_sizes[cid]
            else:
                canvas = c.get("canvas") or [256, 256]
                disp_w, disp_h = float(canvas[0]) * 0.5, float(canvas[1]) * 0.5

            frames_out = []
            raw_frames = c.get("frames")
            if isinstance(raw_frames, list):
                frame_refs = [mp_by_id[fid] for fid in raw_frames]
            else:
                frame_refs = [mp_by_file[fpath] for fpath in c.get("files", [])]

            for idx, fa in enumerate(frame_refs):
                dur = float(durations[idx]) if idx < len(durations) else (1000.0 / float(fps))
                frames_out.append({
                    "file": fa["file"],
                    "width": int(fa["width"]),
                    "height": int(fa["height"]),
                    "pivotX": float(root[0]),
                    "pivotY": float(root[1]),
                    "displayWidth": float(disp_w),
                    "displayHeight": float(disp_h),
                    "durationMs": dur,
                    "sha256": fa.get("sha256", ""),
                })

            base["clips"].append({
                "id": cid,
                "actorId": actor_id,
                "action": action,
                "name": cid,
                "fps": float(fps),
                "loop": bool(c.get("loop", False)),
                "status": c.get("status", "candidate_pending_user_visual_review"),
                "manifest": c.get("manifest", ""),
                "frames": frames_out,
            })
            existing_clip_ids.add(cid)
            added_clips += 1

    OUT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_DB_PATH.write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding="utf-8")

    # Also mirror table-hud-v2 and ui-fidelity-v3 layout.json into Resources so Editor + PC/Mobile/WebGL/WeChat all read exact pixel sockets
    hud_layout_src = IMG_ROOT / "assets" / "ui" / "table-hud-v2" / "layout.json"
    if hud_layout_src.is_file():
        (OUT_DB_PATH.parent / "table-hud-v2-layout.json").write_text(
            hud_layout_src.read_text(encoding="utf-8"), encoding="utf-8"
        )
    v3_layout_src = IMG_ROOT / "assets" / "ui" / "ui-fidelity-v3" / "layout.json"
    if v3_layout_src.is_file():
        (OUT_DB_PATH.parent / "ui-fidelity-v3-layout.json").write_text(
            v3_layout_src.read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
        )
    v4_layout_src = IMG_ROOT / "assets" / "ui" / "ui-fidelity-v4" / "layout.json"
    if v4_layout_src.is_file():
        (OUT_DB_PATH.parent / "ui-fidelity-v4-layout.json").write_text(
            v4_layout_src.read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
        )

    # Verify every single file exists on disk
    unique_files = set()
    for a in base["assets"]:
        unique_files.add(a["file"])
    for c in base["clips"]:
        for fr in c["frames"]:
            unique_files.add(fr["file"])
    missing = [f for f in unique_files if not (IMG_ROOT / f).is_file()]
    print(
        f"Merged art-database.json: total assets={len(base['assets'])} (+{added_static}), "
        f"total clips={len(base['clips'])} (+{added_clips}), unique PNGs={len(unique_files)}, missing={len(missing)}"
    )
    assert not missing, f"Missing files: {missing[:5]}"


if __name__ == "__main__":
    main()
