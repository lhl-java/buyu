---
name: xuanming-production-quality-gates
description: "Xuanming 90-point commercial game production 4 hard quality gates: 1:1 commercial UI master vs live screenshot parity, 3-layer scene depth & warm shadows, 4-phase action feel & AudioMixer ducking, and 10,000-match Python Monte Carlo balance verification."
---

# Xuanming 90-Point Production Quality Gates (4 Hard Gates)

Distilled from `luyuan-cpp/xuanming-ai-workspace/docs/rules/game-production-quality-gates.md`.

Eliminates the 60-point "programmer-art functional demo" look and enforces 90-point commercial release parity across every project.

## Gate 1: Commercial 1:1 UI Parity (Zero Code-Assembled Web Forms)
1. Lock a 1-page Visual Contract (palette, 3-tier bundled CJK typography, stroke/shadow, button states) and generate architectural flagship `master_approved.png` masters via `gpt-image-2.6-sunburst` (`quality: "max"`).
2. Never ship flat CSS/UGUI fallback panels, `<select>`/`<input>` debug strips, or 85% blank beige paper boxes. Every visible ribbon, drawer, card frame, tab, plaque, and button must come from same-source `shell_empty.png` + `slices/*.png` driven by `layout.json` at `1920x1080` `scale = 1.000`.
3. Mandatory proof: offline `qa_composite.png` with `static_mask_max_diff == 0` AND live runtime screenshot side-by-side comparison against `master_approved.png` (including safe-area & WeChat/Douyin top-right capsule clear zone).

## Gate 2: Full-Bleed 16:9 Scene Depth & 3-Layer Separation
1. Never float a cut-out island over blank solid CSS/camera background color. Use full-bleed 16:9 hand-painted world/battle stages where terrain, cliffs, pavilions, waterfalls, and courtyard seamlessly fill `1920x1080`.
2. Enforce 3-layer luminance/saturation separation: calm lower-contrast background/ground (`saturate ~0.92–0.95`), crisp foreground heroes/units/structures (`saturate ~1.06–1.08`), warm-brown grounded contact micro-shadows `Color(0.24, 0.16, 0.10, 0.28)` (never cold cyan-black sticker ellipses), and subtle ambient motion (drifting clouds/petals/water) with zero neon bloom.

## Gate 3: 4-Phase Action Rhythm, Hit Feedback & AudioMixer Ducking
1. Every combat action follows 4 phases: Anticipation -> Squash/Stretch Burst -> 30–60ms single-owner Hit-stop -> Follow-through recovery.
2. Hit feedback triad: 0.08s hit white-flash + sprite/atlas impact VFX + `trauma^2` decaying camera micro-shake + carved HP plates & bouncy damage numbers.
3. Audio feel: 3–5% random pitch variation on repeated SFX and dB bus separation with automatic BGM ducking on burst/ultimate SFX.

## Gate 4: 10,000-Match Monte Carlo Balance & Conscientious Fair Play
1. Validate TTK, match duration, and main free archetype win-rate spread (`<= 8–10%`) via a reproducible 5,000–10,000 match Python Monte Carlo simulation saved under `docs/`.
2. Enforce `combat_bonus == 0`, zero gacha, zero stamina/training timers, never-expiring Chronicles, and CN no-ISBN physical hide of real-money IAP.
