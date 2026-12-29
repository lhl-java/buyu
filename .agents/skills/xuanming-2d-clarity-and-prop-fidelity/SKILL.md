---
name: xuanming-2d-clarity-and-prop-fidelity
description: "Xuanming 2D/2.5D map and sprite clarity standard: 1:1 linear camera tracking, 4-tier ddx/ddy premultiplied supersampling shader, scale calibration, and warm-brown grounded contact shadows."
---

# Xuanming 2D/2.5D Map, Sprite Clarity & Prop Fidelity Standard

Distilled from `luyuan-cpp/xuanming-ai-workspace/docs/rules/2d-map-linear-camera-and-motion-clarity.md` (2026-12-10 + 2026-12-25 prop fidelity addendum).

Solves the gap where crystal-clear 2D preview art turns blurry, shimmery, jagged, or "floating sticker-like" once rendered inside Unity / Godot / Cocos / WebGL2.

## 4 Root Causes & Mandatory Fixes

1. **Non-linear Spring Camera Lag (`SmoothDamp`/`Lerp`)**:
   - Use strict 1:1 linear camera tracking in `LateUpdate()` synchronized immediately after player movement (`Update()`). Keep exponential smoothing only for zoom, never for translation.
2. **Single-Tap Bilinear Shimmer or Blurry Mipmap Downgrade**:
   - Never enable automatic Unity mipmaps on independent 2D map tiles or transparent `shared_props` (causes blurry low-mips and dark edge seams).
   - Keep `mipmapEnabled = false` + `Bilinear`, and render with a single-variant URP/WebGL2-safe **`ddx(uv)/ddy(uv)` premultiplied alpha box/tent supersampling shader** (`SAMPLE_TEXTURE2D_LOD(..., 0)` inside branches, UV clamped to `[uvMin, uvMax]`, `rgbSum += s.rgb * s.a` premultiplied weighting so transparent edges never pick up dark fringes).
   - Apply gentle foreground clarity pop (`saturation = 1.07`, `contrast = 1.05..1.06`, `brightness = 1.02`) so gameplay characters and props stand crisply above lower-contrast backgrounds.
3. **Festival Layer Grouping & Prop Scale Drift**:
   - Anchor all world prop & hero sizes to real playable character height (avoid transparent canvas padding shrinking heroes below crates/props).
   - Resolve `festivalLayer` fallback cleanly so seasonal decor never mixes across festivals.
4. **Cold Cyan-Black Sticker Shadows**:
   - Never use harsh cold cyan-black elliptical shadows (`Color(0.08, 0.16, 0.18)`) under warm-toned characters/props.
   - Use soft, low-saturation **warm-brown grounded contact micro-shadows** (`Color(0.24, 0.16, 0.10, a)`).