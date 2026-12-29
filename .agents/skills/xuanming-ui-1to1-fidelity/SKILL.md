---
name: xuanming-ui-1to1-fidelity
description: "Xuanming V2 1:1 commercial game UI, Landscape/Portrait dual-layout & Per-UI Anchor Contract, and Unity SpriteAtlas V2 icon-mode pipeline: local Codex gpt-image-2.6-sunburst (max) master generation, homologous shell/slice extraction (static max_diff == 0), single-source layout.landscape.json & layout.portrait.json with explicit anchors, SpriteAtlas V2 batching, and scale=1.000 live screenshot verification."
---

# Xuanming Commercial UI 1:1 Fidelity, Dual-Orientation Anchor Contract & Unity SpriteAtlas V2 Pipeline

Distilled from `luyuan-cpp/xuanming-ai-workspace/docs/rules/ui-commercial-generation-and-1to1-pipeline.md` (V2) plus mandatory **Remake-Missing-Masters-First**, **Independent Landscape (`1920x1080`) + Portrait (`1080x1920`) UIs**, **Per-UI Explicit Anchor Contract**, **Unity `SpriteAtlas V2` Icon Mode**, and **Multi-Theme (`dao_q` / `coc_cartoon` / `native`) Build-Flag Decoupling**.

Eliminates all 5 causes of broken game UI (**R1–R5**):
- **R1 (Detached generic frames or blind UI without masters)**: Never code a screen without an approved master preview, and never draw separate generic empty frames after approving a preview. If a screen, character, or map lacks an approved master (or looks flat/rough), remake the master first via local Codex (`gpt-image-2.6-sunburst`, `max`), then extract `shell_empty.png` and `slices/*.png` from that exact `master_approved.png`.
- **R2 (Hardcoded guessed coordinates or one-size-fits-all anchors)**: Never hand-guess `RectTransform` anchors or stretch a landscape panel into portrait. Maintain independent `layout.landscape.json` and `layout.portrait.json` where every UI panel and widget explicitly declares `anchorMin`, `anchorMax`, `pivot`, `safeAreaScope`, and integer pixel rect `[x, y, w, h]`.
- **R3 (Non-integer canvas scale & runtime raw downscale)**: Lock Landscape `CanvasScaler` to `1920x1080` (`matchWidthOrHeight = 1f`, `scale = 1.000`) and Portrait `CanvasScaler` to `1080x1920` (`matchWidthOrHeight = 0f`, `scale = 1.000`). Use 16-multiple master dimensions (`1680x944` for landscape modals; `960x1568` or `944x1680` for portrait modals). Pre-downscale 30–64px icons offline with Lanczos3 (`1x`/`2x`).
- **R4 (Split typography & alpha dust)**: Bundle commercial-free CJK fonts (`LXGWWenKaiLite` / `NotoSansCJKsc`), never assign `.font =` to clobber SDF material presets, never mix baked raster text with dynamic text in one row, and purge `alpha <= 3` dust pixels.
- **R5 (Missing 1:1 QA & dual-orientation live screenshot diff)**: Verify offline `qa_composite.png` (`static_mask_max_diff == 0`) AND side-by-side Landscape + Portrait Unity live/offscreen screenshots before claiming completion.

---

## Stage A: Commercial Master Generation (Landscape & Portrait Independently via Local Codex `max`)

1. Generate masters via local logged-in Codex CLI (`tools/Invoke-ImageApi.ps1 -ForceCodexFallback` / `codex exec --enable image_generation`, locked to `gpt-image-2.6-sunburst` + `quality: "max"`). Never silently downgrade quality.
2. Independent orientation dimensions (multiples of 16):
   - **Landscape (`ui/landscape/`)**: `1920x1080` full-bleed Lobby/HUD; `1680x944` floating modal (`-Background transparent`, 4 corners `alpha == 0`).
   - **Portrait (`ui/portrait/`)**: `1080x1920` full-bleed Lobby/HUD tailored for one-hand thumb reach, top notch/capsule, and bottom HomeBar; `960x1568` (or `944x1680`) floating modal (`-Background transparent`, 4 corners `alpha == 0`).
3. Bright soft daylight hand-painted finish, clear multi-tier material depth, zero neon/HDR bloom, zero ornaments overlapping text or hitboxes, real Chinese labels with radical disambiguation.
4. Archive `<output>.generation.json` with repo-relative paths and report: ① actual route (`local_codex_cli`), ② model & quality, ③ reference images, ④ output + `.generation.json` paths.

---

## Stage B: Homologous Triplet, Per-UI Explicit Anchor Schema & 5 Slicing Rules

From each approved `master_approved.png` (separately for `landscape` and `portrait`), produce:
1. `master_approved.png` (visual source of truth + SHA-256).
2. `shell_empty.png` (exact same dimensions; dynamic text/list cleared via **Strict Flood-Fill + 2px Interior Erosion**; static outer frame/ornaments/backdrop losslessly pasted back so static mask `max_diff == 0`).
3. `slices/*.png` + shared theme `icons/*.png` + `layout.landscape.json` / `layout.portrait.json`:
   - **Per-UI Explicit Anchor Contract** in `layout.<orientation>.json`:
     - Fullscreen dimmers/backdrops: `anchorPreset: "StretchFull"` (`anchorMin=[0,0], anchorMax=[1,1], pivot=[0.5,0.5]`).
     - Top header / currency bars: `TopCenter` or `TopStretch` + `safeAreaScope: "TopAndCapsule"`.
     - Corner HUD clusters / avatars / tactical docks: `TopLeft`, `TopRight`, `MiddleRight`.
     - Bottom cannon dock / skill bar / nav bar: `BottomLeft`, `BottomRight`, `BottomCenter`, or `BottomStretch` + `safeAreaScope: "BottomHomeBar"`.
     - Floating modal shell container: `MiddleCenter` (`anchorMin=anchorMax=pivot=[0.5,0.5]`), while children inside the shell use top-left `(0,1)` integer offsets `[x, -y, w, h]` relative to the shell.
   - **Alpha Dust Purge & Solidify** (`alpha <= 3 -> 0`, `alpha >= 248 -> 255`), **Offline Lanczos3 Pre-Downscale**, and **Offline True-Font `qa_composite.png`** (`static_mask_max_diff == 0`).

---

## Stage C: Unity `SpriteAtlas V2` Icon Mode & Dual-Orientation 1:1 Assembly

1. **SpriteAtlas V2 Icon Mode (Shared Across Landscape & Portrait Within One Theme)**:
   - Enable `EditorSettings.spritePackerMode = SpritePackerMode.SpriteAtlasV2`.
   - `IPreprocessBuildWithReport` (`SpriteAtlasAsset` + `SpriteAtlasImporter` in Editor; `SpriteAtlas.GetSprite(key)` at Runtime) builds per-theme atlases:
     - `Atlas_UI_Common_<theme>.spriteatlasv2` (shared 9-slice buttons, tabs, cards, pills, badges)
     - `Atlas_Icons_<theme>.spriteatlasv2` (skills, items, currencies, companion pets, tactical icons)
   - Mandatory importer settings: **`padding = 4` (>= 4px), `enableRotation = false`, `enableTightPacking = false`, `generateMipMaps = false`, `sRGB = true`, ASTC & WebGL platform overrides**. Keep large `shell_empty.png` shells out of small-icon atlases.
2. **Theme & Orientation Build-Flag Stripping**:
   - Resolve all UI/Icons/Characters/Maps via `ThemeManifest` / `IThemeAssetResolver` (`-GameTheme dao_q|coc_cartoon|native|all`, `-Orientation landscape|portrait|both`), physically stripping unused themes/orientations so WebGL / Mini-Game first package stays `<= 4 MiB`.
3. **Dual-Orientation Live Screenshot Verification**:
   - Capture both Landscape (`1920x1080`, plus `21:9` anchor check) and Portrait (`1080x1920`, plus `9:19.5` safe-area check) live Unity screenshots side-by-side against `master_approved.png`.
