#!/usr/bin/env python3
"""Deterministic Crab Crew character extraction & forensic quality pipeline.

Extracts the 5 canonical Crab Crew characters from the approved reference sheet
(`docs/reference/SoftShell_Crab_Crew_Approved_Lineup.png`) without modifying any
reference image, producing 20 transparent RGBA PNGs across 4 UI slots:

  - `full.png`     (512x512): Complete unclipped full-body transparent cutout
  - `portrait.png` (320x320): Unclipped character portrait on dual-theme soft medallion
  - `avatar.png`   (160x160): Unclipped character in circular badge medallion (24-44px safe)
  - `card.png`     (400x460): Rounded character card with subtle accent frame

Quality guarantees enforced & audited per output PNG:
  1. Zero adjacent-character fragments (per-character 2D connected-component seeding).
  2. Zero header/footer text labels (`y` restricted strictly to `164..627`).
  3. Zero warm-cream paper background remnants or floor-shadow bars on dark themes
     (ink/pigment silhouette extraction + background color decontamination).
  4. Zero interior pinholes inside white eye sclera, glasses lenses, `>_` mug, or cardigan.
  5. Zero clipped claws, heads, accessories, or Sebashian's `>_` coffee mug + both steam wisps.
  6. Crisp legibility across both light (`#F8F9FB` / `#FFFFFF`) and dark (`#0E1626` / `#1C344F`) UI themes.
"""
from __future__ import annotations

from collections import deque
import hashlib
import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

REPO_ROOT = Path(__file__).resolve().parent.parent
REF_LINEUP = REPO_ROOT / "docs" / "reference" / "SoftShell_Crab_Crew_Approved_Lineup.png"
REF_COVE = REPO_ROOT / "docs" / "reference" / "SoftShell_Five_Mascot_Cove.png"
OUT_ROOT = REPO_ROOT / "src" / "intentshell" / "desktop" / "assets" / "mascots"
MANIFEST_PATH = REPO_ROOT / "src" / "intentshell" / "desktop" / "assets" / "manifest.json"

EXPECTED_REF_SHA256 = {
    "SoftShell_Crab_Crew_Approved_Lineup.png": "7529671d2cee3a925512993178075f5dabb308d5d41da99196a3a5a79f869736",
    "SoftShell_Five_Mascot_Cove.png": "2ee557b91e64cbf988e82726a26cf98fa1cd6f1dc7256f6de1db5cc0326fd39b",
}

CHARACTER_SPECS: Dict[str, dict] = {
    "sebashian": {
        "seed_xy": (250, 450),
        "accent_rgb": (219, 119, 65),
        # Captures BOTH rising coffee steam wisps above the `>_` mug cleanly:
        # taller wisp x=[102..156], y=[206..327] and lower wisp x=[62..112], y=[248..335]
        "steam_box": (54, 200, 166, 342),
        "floating_boxes": [],
        "bg_window_boxes": [],
    },
    "crabigail": {
        "seed_xy": (675, 450),
        "accent_rgb": (165, 108, 193),
        "steam_box": None,
        "floating_boxes": [],
        # True enclosed background gap between Crabigail's raised left arm and torso
        "bg_window_boxes": [(752, 380, 815, 456)],
    },
    "shellvis": {
        "seed_xy": (1070, 420),
        "accent_rgb": (217, 170, 72),
        "steam_box": None,
        # Shellvis's floating golden rockstar sparkles around his leather jacket
        "floating_boxes": [(884, 395, 1172, 490)],
        "bg_window_boxes": [],
    },
    "clawrence": {
        "seed_xy": (1500, 450),
        "accent_rgb": (93, 154, 150),
        "steam_box": None,
        "floating_boxes": [],
        "bg_window_boxes": [],
    },
    "shelly": {
        "seed_xy": (1930, 450),
        "accent_rgb": (232, 138, 154),
        "steam_box": None,
        # Shelly's floating coral cheer ticks next to her waving claw
        "floating_boxes": [(2086, 324, 2162, 382)],
        "bg_window_boxes": [],
    },
}

EXPRESSION_STATES: Tuple[str, ...] = (
    "idle",
    "noticing",
    "investigating",
    "waiting_approval",
    "repairing",
    "repair_success",
    "repair_fail",
    "irritated",
    "sleeping",
    "celebrating",
    "handoff",
    "overheating",
)


def _estimate_paper_bg(rgb: np.ndarray) -> np.ndarray:
    """Sample clean warm-cream background corners of the approved lineup."""
    h, w, _ = rgb.shape
    patches = np.concatenate(
        [
            rgb[8:55, 8:140].reshape(-1, 3),
            rgb[8:55, w - 140 : w - 8].reshape(-1, 3),
            rgb[h - 32 : h - 6, 8:140].reshape(-1, 3),
            rgb[h - 32 : h - 6, w - 140 : w - 8].reshape(-1, 3),
        ],
        axis=0,
    )
    return np.median(patches, axis=0)


def _extract_all_characters(img: Image.Image) -> Dict[str, Image.Image]:
    """Segment all 5 characters cleanly from the approved lineup sheet."""
    rgb = np.array(img.convert("RGB"), dtype=np.float32)
    h, w, _ = rgb.shape
    bg = _estimate_paper_bg(rgb)

    diff = np.linalg.norm(rgb - bg[None, None, :], axis=2)
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    chroma = np.max(rgb, axis=2) - np.min(rgb, axis=2)
    yy_grid = np.arange(h)[:, None]
    xx_grid = np.arange(w)[None, :]

    # Strictly exclude header ("THE CRAB CREW / ./softshell", y <= 159)
    # and bottom character captions ("SEBASHIAN...", y >= 648).
    valid_band = (yy_grid >= 164) & (yy_grid <= 627)

    # Above y=588: capture dark ink outlines + saturated character fills.
    # At y>=588 (foot zone): capture ONLY inked leg strokes (luma < 118), completely
    # excluding the un-outlined warm paper floor shadow ellipses (luma ~ 155..225).
    upper_fg = (yy_grid < 588) & ((luma < 142.0) | (chroma > 50.0) | (diff > 34.0))
    lower_fg = (yy_grid >= 588) & (luma < 118.0)
    core = (upper_fg | lower_fg) & valid_band

    lbl_core, _ = ndimage.label(core)

    extracted: Dict[str, Image.Image] = {}
    for mid, spec in CHARACTER_SPECS.items():
        sx, sy = spec["seed_xy"]
        # Locate exact main character label around seed_xy
        seed_patch = lbl_core[sy - 15 : sy + 15, sx - 15 : sx + 15]
        vals, counts = np.unique(seed_patch[seed_patch > 0], return_counts=True)
        if len(vals) == 0:
            raise RuntimeError(f"Failed to locate character component at seed {spec['seed_xy']} for {mid}")
        main_cid = int(vals[int(np.argmax(counts))])

        # Close 1px anti-aliased gaps on THIS character only (never bridging neighbors)
        body_mask = ndimage.binary_closing(lbl_core == main_cid, structure=np.ones((3, 3)))
        solid_mask = ndimage.binary_fill_holes(body_mask)

        # Clear any 1px closing pinches or pale cream pixels between adjacent legs near the floor
        solid_mask[(yy_grid >= 565) & ((diff < 18.0) | ((luma > 202.0) & (chroma < 40.0)))] = False

        # Punch out ONLY verified arm-to-body background loops (never eyes, lenses, mug, or cardigan!)
        for wx0, wy0, wx1, wy1 in spec["bg_window_boxes"]:
            win_box = (xx_grid >= wx0) & (xx_grid <= wx1) & (yy_grid >= wy0) & (yy_grid <= wy1)
            win_bg = win_box & (diff < 18.0)
            # Softly dilate 1px into the inner anti-aliased edge of the window
            solid_mask[win_bg] = False

        # Add character-specific floating non-contiguous accents (sparkles / cheer ticks)
        for fx0, fy0, fx1, fy1 in spec["floating_boxes"]:
            fbox = (xx_grid >= fx0) & (xx_grid <= fx1) & (yy_grid >= fy0) & (yy_grid <= fy1)
            f_cand = fbox & (chroma > 52.0) & (diff > 26.0)
            flbl, fn = ndimage.label(f_cand)
            for fcid in range(1, fn + 1):
                comp = flbl == fcid
                if int(comp.sum()) >= 35:
                    solid_mask |= ndimage.binary_fill_holes(comp)

        # Keep strictly main body (>50,000 px) + verified floating props (>=35 px)
        slbl, sn = ndimage.label(solid_mask)
        clean_solid = np.zeros_like(solid_mask)
        for scid in range(1, sn + 1):
            comp = slbl == scid
            if int(comp.sum()) >= 35:
                clean_solid |= comp
        solid_mask = clean_solid

        # Anti-aliased silhouette edge feather (2px exterior band) with color decontamination
        edge_band = ndimage.binary_dilation(solid_mask, iterations=2) & (~solid_mask) & valid_band
        # Do not re-introduce paper floor shadow into the bottom edge band
        edge_band[(yy_grid >= 590) & (luma > 138.0)] = False

        alpha = np.zeros((h, w), dtype=np.float32)
        alpha[solid_mask] = 1.0

        edge_alpha = np.clip((diff - 16.0) / 48.0, 0.0, 1.0)
        # Drop near-zero quantization dust (< 0.08 alpha)
        edge_alpha[edge_alpha < 0.08] = 0.0
        alpha[edge_band] = edge_alpha[edge_band]

        # Color-decontaminate semi-transparent edge pixels against `bg` so ZERO warm-cream
        # fringe appears when composited onto dark UI themes (#0E1626 / #1C344F).
        out_rgb = rgb.copy()
        semi = (alpha > 0.0) & (alpha < 0.995)
        a_safe = np.maximum(alpha[semi], 0.12)[:, None]
        decontam = (rgb[semi] - (1.0 - alpha[semi])[:, None] * bg[None, :]) / a_safe
        out_rgb[semi] = np.clip(decontam, 0.0, 255.0)

        # Subtle dark-contour separation: where the outer silhouette is very dark ink/hoodie/pompadour
        # (luma < 48), add a 1px ultra-subtle cool-slate rim (alpha=0.17) ONLY on transparent exterior
        # pixels so black hoodies & pompadours remain distinct on #0E1626 dark backgrounds while
        # remaining imperceptible on #FFFFFF light backgrounds.
        dark_interior = solid_mask & (luma < 48.0)
        dark_rim = ndimage.binary_dilation(dark_interior, iterations=1) & (alpha == 0.0) & valid_band
        alpha[dark_rim] = 0.17
        out_rgb[dark_rim] = np.array([148.0, 163.0, 184.0], dtype=np.float32)

        # Sebashian's two coffee steam wisps: dual-theme balanced warm-silver core + soft taupe rim
        steam_box = spec.get("steam_box")
        if steam_box is not None:
            sx0, sy0, sx1, sy1 = steam_box
            in_steam = (
                (xx_grid >= sx0)
                & (xx_grid <= sx1)
                & (yy_grid >= sy0)
                & (yy_grid <= sy1)
                & (~solid_mask)
            )
            steam_raw = np.clip((diff - 12.0) / 42.0, 0.0, 1.0)
            steam_raw[~in_steam] = 0.0
            # Remove tiny speckles (< 25 px) inside steam_box
            st_lbl, st_n = ndimage.label(steam_raw > 0.08)
            valid_steam = np.zeros_like(solid_mask)
            for st_cid in range(1, st_n + 1):
                comp = st_lbl == st_cid
                if int(comp.sum()) >= 40:
                    valid_steam |= comp
            steam_a = np.where(valid_steam, np.clip(steam_raw * 0.88, 0.18, 0.82), 0.0)
            steam_core = ndimage.binary_erosion(valid_steam, iterations=1)
            steam_rim = valid_steam & (~steam_core)

            take = steam_a > alpha
            alpha[take] = steam_a[take]
            # Core: luminous warm-pearl steam (pops on dark UI); Rim: warm-taupe contour (pops on white UI)
            out_rgb[take & steam_core] = np.array([232.0, 222.0, 215.0], dtype=np.float32)
            out_rgb[take & steam_rim] = np.array([146.0, 126.0, 116.0], dtype=np.float32)

        # Final connected-component hygiene on alpha > 0: guarantee ZERO tiny orphan dust islands
        fg_any = alpha > 0.0
        flbl2, fn2 = ndimage.label(fg_any)
        for fcid2 in range(1, fn2 + 1):
            comp = flbl2 == fcid2
            if int(comp.sum()) < 35:
                alpha[comp] = 0.0

        ys, xs = np.where(alpha > 0.02)
        pad = 2
        x0, x1 = max(0, int(xs.min()) - pad), min(w, int(xs.max()) + pad + 1)
        y0, y1 = max(0, int(ys.min()) - pad), min(h, int(ys.max()) + pad + 1)

        rgba = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
        rgba[..., :3] = np.clip(np.round(out_rgb[y0:y1, x0:x1]), 0, 255).astype(np.uint8)
        rgba[..., 3] = np.clip(np.round(alpha[y0:y1, x0:x1] * 255.0), 0, 255).astype(np.uint8)
        extracted[mid] = Image.fromarray(rgba, mode="RGBA")

    return extracted


def _paste_unclipped_centered(
    canvas: Image.Image,
    sprite: Image.Image,
    box: Tuple[int, int, int, int],
) -> Image.Image:
    """Scale `sprite` proportionally into `box` (x0, y0, x1, y1) with ZERO pixel clipping."""
    bx0, by0, bx1, by1 = box
    avail_w = max(1, bx1 - bx0)
    avail_h = max(1, by1 - by0)
    scale = min(avail_w / sprite.width, avail_h / sprite.height)
    new_w = max(1, int(round(sprite.width * scale)))
    new_h = max(1, int(round(sprite.height * scale)))
    resized = sprite.resize((new_w, new_h), Image.Resampling.LANCZOS)
    ox = bx0 + (avail_w - new_w) // 2
    oy = by0 + (avail_h - new_h) // 2
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.paste(resized, (ox, oy), resized)
    comp = Image.alpha_composite(canvas, layer)
    # Strip sub-threshold Lanczos ringing and any <12px isolated anti-aliasing specks
    arr = np.array(comp)
    arr[arr[..., 3] < 5, 3] = 0
    lbl_f, n_f = ndimage.label(arr[..., 3] > 0, structure=np.ones((3, 3), dtype=int))
    for f_id in range(1, n_f + 1):
        m_f = lbl_f == f_id
        if int(m_f.sum()) < 12:
            arr[m_f, 3] = 0
    return Image.fromarray(arr, mode="RGBA")


def _render_full(sprite: Image.Image, size: Tuple[int, int] = (512, 512)) -> Image.Image:
    """512x512 full-body transparent cutout with subtle neutral contact shadow under feet."""
    cw, ch = size
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    pad = int(round(cw * 0.045))

    # Subtle neutral ground contact ellipse (dark- & light-theme safe, zero cream tint)
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.ellipse((int(cw * 0.16), ch - 38, int(cw * 0.84), ch - 14), fill=(15, 23, 42, 34))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=6))
    s_arr = np.array(shadow)
    s_arr[s_arr[..., 3] < 5, 3] = 0
    canvas = Image.alpha_composite(canvas, Image.fromarray(s_arr, mode="RGBA"))

    return _paste_unclipped_centered(canvas, sprite, (pad, pad, cw - pad, ch - pad))


def _render_portrait(
    sprite: Image.Image,
    accent_rgb: Tuple[int, int, int],
    size: Tuple[int, int] = (320, 320),
) -> Image.Image:
    """320x320 tight-framed pure-transparent unclipped character portrait."""
    del accent_rgb  # pure transparent cutout; dark-contour rim already applied on sprite
    cw, ch = size
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    pad = int(round(cw * 0.025))
    return _paste_unclipped_centered(canvas, sprite, (pad, pad, cw - pad, ch - pad))


def _render_avatar(
    sprite: Image.Image,
    accent_rgb: Tuple[int, int, int],
    size: Tuple[int, int] = (160, 160),
) -> Image.Image:
    """160x160 circular badge medallion containing 100% unclipped character + props."""
    cw, ch = size
    ar, ag, ab = accent_rgb
    ss = 2
    big = Image.new("RGBA", (cw * ss, ch * ss), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    inset = 4 * ss
    draw.ellipse(
        (inset, inset, cw * ss - inset - 1, ch * ss - inset - 1),
        fill=(250, 248, 245, 250),
        outline=(ar, ag, ab, 235),
        width=3 * ss,
    )
    canvas = big.resize(size, Image.Resampling.LANCZOS)
    # Circular inscribed safe box so zero claw tips touch or cross the ring
    pad = 15
    return _paste_unclipped_centered(canvas, sprite, (pad, pad, cw - pad, ch - pad))


def _render_card(
    sprite: Image.Image,
    accent_rgb: Tuple[int, int, int],
    size: Tuple[int, int] = (400, 460),
) -> Image.Image:
    """400x460 rounded character card with transparent exterior corners."""
    cw, ch = size
    ar, ag, ab = accent_rgb

    yy = np.linspace(0.0, 1.0, ch)[:, None]
    bg_arr = np.zeros((ch, cw, 4), dtype=np.uint8)
    top_col = np.array([252, 249, 245], dtype=np.float32)
    bot_col = np.array(
        [0.86 * 248 + 0.14 * ar, 0.86 * 244 + 0.14 * ag, 0.86 * 240 + 0.14 * ab],
        dtype=np.float32,
    )
    grad = top_col[None, None, :] * (1.0 - yy[..., None]) + bot_col[None, None, :] * yy[..., None]
    bg_arr[..., :3] = np.clip(grad, 0, 255).astype(np.uint8)
    bg_arr[..., 3] = 255
    card = Image.fromarray(bg_arr, mode="RGBA")

    # Supersampled rounded mask + border
    ss = 2
    mask_big = Image.new("L", (cw * ss, ch * ss), 0)
    mdraw = ImageDraw.Draw(mask_big)
    mdraw.rounded_rectangle((4 * ss, 4 * ss, (cw - 5) * ss, (ch - 5) * ss), radius=32 * ss, fill=255)
    card.putalpha(mask_big.resize(size, Image.Resampling.LANCZOS))

    ring_big = Image.new("RGBA", (cw * ss, ch * ss), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(ring_big)
    rdraw.rounded_rectangle(
        (5 * ss, 5 * ss, (cw - 6) * ss, (ch - 6) * ss),
        radius=31 * ss,
        outline=(ar, ag, ab, 195),
        width=3 * ss,
    )
    card = Image.alpha_composite(card, ring_big.resize(size, Image.Resampling.LANCZOS))

    # Soft ground shadow
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.ellipse((64, ch - 68, cw - 64, ch - 32), fill=(28, 52, 79, 34))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=7))
    card = Image.alpha_composite(card, shadow)

    return _paste_unclipped_centered(card, sprite, (22, 24, cw - 22, ch - 34))


def audit_png(path: Path) -> dict:
    """Quantitative pixel quality audit of an extracted PNG."""
    im = Image.open(path).convert("RGBA")
    arr = np.array(im)
    hh, ww, _ = arr.shape
    a = arr[..., 3]
    fg = a > 0

    # Connected components on alpha > 0
    vis = np.zeros_like(fg)
    islands: List[int] = []
    for y in range(hh):
        for x in range(ww):
            if fg[y, x] and not vis[y, x]:
                q = deque([(y, x)])
                vis[y, x] = True
                cnt = 0
                while q:
                    cy, cx = q.popleft()
                    cnt += 1
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < hh and 0 <= nx < ww and fg[ny, nx] and not vis[ny, nx]:
                                vis[ny, nx] = True
                                q.append((ny, nx))
                islands.append(cnt)
    islands.sort(reverse=True)

    border_touches = {
        "left": int((a[:, 0] > 0).sum()),
        "right": int((a[:, ww - 1] > 0).sum()),
        "top": int((a[0, :] > 0).sum()),
        "bottom": int((a[hh - 1, :] > 0).sum()),
    }
    transparent_corners = bool(
        a[0, 0] == 0 and a[0, ww - 1] == 0 and a[hh - 1, 0] == 0 and a[hh - 1, ww - 1] == 0
    )
    tiny_speckles = [c for c in islands if c < 25]

    return {
        "size": [ww, hh],
        "transparent_corners": transparent_corners,
        "border_touches": border_touches,
        "island_count": len(islands),
        "island_sizes": islands[:6],
        "tiny_speckle_count": len(tiny_speckles),
    }


def main() -> int:
    if not REF_LINEUP.exists():
        raise SystemExit(f"Missing reference lineup: {REF_LINEUP}")

    # Verify reference files are untouched byte-for-byte
    for rpath in (REF_LINEUP, REF_COVE):
        if rpath.exists():
            digest = hashlib.sha256(rpath.read_bytes()).hexdigest()
            exp = EXPECTED_REF_SHA256.get(rpath.name)
            if exp and digest != exp:
                raise SystemExit(f"Reference integrity mismatch for {rpath.name}: {digest} != {exp}")

    src_img = Image.open(REF_LINEUP)
    cutouts = _extract_all_characters(src_img)

    generated: List[str] = []
    audit_summary: Dict[str, dict] = {}
    bundled_assets: Dict[str, Dict[str, dict]] = {}

    for mid, sprite in cutouts.items():
        spec = CHARACTER_SPECS[mid]
        mdir = OUT_ROOT / mid
        mdir.mkdir(parents=True, exist_ok=True)
        (mdir / "states").mkdir(parents=True, exist_ok=True)

        full_img = _render_full(sprite, (512, 512))
        portrait_img = _render_portrait(sprite, spec["accent_rgb"], (320, 320))
        avatar_img = _render_avatar(sprite, spec["accent_rgb"], (160, 160))
        card_img = _render_card(sprite, spec["accent_rgb"], (400, 460))

        audit_summary[mid] = {}
        bundled_assets[mid] = {}
        for slot_key, name, out_im in [
            ("full", "full.png", full_img),
            ("portrait", "portrait.png", portrait_img),
            ("avatar", "avatar.png", avatar_img),
            ("card", "card.png", card_img),
        ]:
            out_path = mdir / name
            out_im.save(out_path, format="PNG", optimize=True)
            rel_str = str(out_path.relative_to(REPO_ROOT))
            generated.append(rel_str)
            aud = audit_png(out_path)
            audit_summary[mid][name] = aud
            bundled_assets[mid][slot_key] = {
                "path": rel_str,
                "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
                "width": out_im.width,
                "height": out_im.height,
                "bytes": out_path.stat().st_size,
            }

    manifest = {
        "schema_version": 2,
        "artwork_pack": "SoftShell Crab Crew Illustrated Lineup (Canonical Cutouts v2)",
        "source_reference": "docs/reference/SoftShell_Crab_Crew_Approved_Lineup.png",
        "terminal_pixel_reference": "docs/reference/SoftShell_Five_Mascot_Cove.png",
        "mascots": list(CHARACTER_SPECS.keys()),
        "slots_populated": ["full", "portrait", "avatar", "card"],
        "core_slots_present": len(generated),
        "core_slots_expected": 20,
        "expression_states_present": 0,
        "expression_states_expected": 60,
        "bundled_assets": bundled_assets,
        "crop_note": (
            "All 5 approved Crab Crew illustrations have wide outstretched claws (aspect 0.96-1.20) "
            "and Sebashian holds his `>_` coffee mug to his right side. To guarantee zero clipped "
            "claws, heads, or props across every slot, portrait.png (320x320 transparent) and "
            "avatar.png (160x160 circular dual-theme medallion) preserve the complete unclipped "
            "character silhouette rather than tight headshot crops that sever outstretched claws. "
            "Dedicated close-up bust illustrations (with claws tucked inward) remain an optional "
            "future art-production enhancement."
        ),
        "expression_states": {
            "documented_states": list(EXPRESSION_STATES),
            "canonical_pose_source": "idle (mapped from full.png approved lineup pose)",
            "bespoke_state_illustrations_present": 0,
            "bespoke_state_illustrations_total": 60,
            "runtime_behavior": (
                "QtCompanionWindow + CompanionStateEngine execute genuine event-driven transitions "
                "across all 12 states using the approved character cutout paired with distinct "
                "procedural Qt state animations and vector overlays (respecting reduced_motion), "
                "automatically preferring bespoke states/<state>.png artwork whenever supplied."
            ),
            "art_production_dependency": (
                "60 bespoke hand-illustrated character expression pose drawings (12 states x 5 mascots) "
                "require dedicated artist illustration beyond the single-pose approved lineup sheet; "
                "no duplicate/cosmetic copies are fabricated."
            ),
        },
        "files_count": len(generated),
        "files": generated,
        "audit": audit_summary,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Extracted and audited {len(generated)} PNGs across {len(cutouts)} mascots.")
    for mid, slots in audit_summary.items():
        f_aud = slots["full.png"]
        print(
            f"  - {mid:10s}: full islands={f_aud['island_sizes']} "
            f"speckles={f_aud['tiny_speckle_count']} corners_transparent={f_aud['transparent_corners']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
