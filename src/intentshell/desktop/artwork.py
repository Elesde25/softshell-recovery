"""Crab Crew illustrated artwork loader, slot resolver, and provenance inspector.

Provides a toolkit-neutral asset discovery layer (used by PySide6 Command Center,
The Crab Shack onboarding wizard, Qt/Tk Desktop Companion, and CLI diagnostics)
that cleanly separates core SoftShell behavior from character artwork files:

- Supports all 5 Crab Crew characters: sebashian, crabigail, shellvis, clawrence, shelly
- Supports slot types (`avatar`, `portrait`, `full`, `card`) and per-event expression
  states (`idle`, `noticing`, `investigating`, `waiting_approval`, `repairing`,
  `repair_success`, `repair_fail`, `irritated`, `sleeping`, `celebrating`,
  `handoff`, `overheating`)
- Multi-tier lookup:
    1. `$SOFTSHELL_ARTWORK_DIR` (explicit override / test harness)
    2. `$XDG_DATA_HOME/softshell/assets/mascots` (`~/.local/share/softshell/assets/mascots`)
    3. `$XDG_DATA_HOME/intentshell/assets/mascots`
    4. Packaged `src/intentshell/desktop/assets/mascots`
- Never substitutes placeholder initials (`S`, `C`, `Sv`, `Cl`, `Sh`) or generic
  emoji when artwork files are absent or disabled (plain-edition safe).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
import struct
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
import shutil
from typing import Dict, List, Optional, Tuple


MASCOT_SPECS: Dict[str, Dict[str, str]] = {
    "sebashian": {
        "name": "Sebashian",
        "role": "The Burned-Out Sysadmin",
        "desc": "Red crab, black zip hoodie, coffee mug, exhausted scowl. Secretly cares.",
        "color": "#DB7741",
    },
    "crabigail": {
        "name": "Crabigail",
        "role": "The Passive-Aggressive Perfectionist",
        "desc": "Burgundy-purple crab, cat-eye glasses, pearls, immaculate composure.",
        "color": "#A56CC1",
    },
    "shellvis": {
        "name": "Shellvis",
        "role": "The Overconfident Rockstar",
        "desc": "Pompadour, gold-rimmed sunglasses, white star jumpsuit — your build is his stage.",
        "color": "#D9AA48",
    },
    "clawrence": {
        "name": "Clawrence",
        "role": "The Ancient Unix Veteran",
        "desc": "Sea-teal crab, silver mustache, reading glasses, elbow-patch cardigan, 40 years of Unix.",
        "color": "#5D9A96",
    },
    "shelly": {
        "name": "Shelly",
        "role": "Chief Encouragement Officer",
        "desc": "Coral-peach hermit crab, turquoise spiral shell, round glasses, warm encouraging smile.",
        "color": "#E88A9A",
    },
}

ARTWORK_SLOTS: Tuple[str, ...] = ("avatar", "portrait", "full", "card")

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

SUPPORTED_EXTENSIONS: Tuple[str, ...] = (".png", ".svg", ".webp")

_SLOT_FALLBACKS: Dict[str, Tuple[str, ...]] = {
    "avatar": ("avatar", "portrait", "card", "full"),
    "portrait": ("portrait", "card", "full", "avatar"),
    "card": ("card", "portrait", "full", "avatar"),
    "full": ("full", "portrait", "card", "avatar"),
}


@dataclass(frozen=True)
class ResolvedAsset:
    mascot: str
    requested_slot: str
    resolved_slot: str
    state: Optional[str]
    path: Path
    ext: str


_STATE_ART_INVENTORY_CACHE: Optional[Tuple[Tuple[object, ...], Dict[str, object]]] = None


def packaged_assets_root() -> Path:
    return Path(__file__).resolve().parent / "assets"


def user_mascots_dir() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else (Path.home() / ".local" / "share")
    return base / "softshell" / "assets" / "mascots"


def artwork_search_dirs() -> List[Path]:
    """Return ordered mascot artwork search roots (highest priority first)."""
    dirs: List[Path] = []
    override = os.environ.get("SOFTSHELL_ARTWORK_DIR", "").strip()
    if override:
        dirs.append(Path(override).expanduser())

    xdg = os.environ.get("XDG_DATA_HOME")
    data_base = Path(xdg) if xdg else (Path.home() / ".local" / "share")
    dirs.append(data_base / "softshell" / "assets" / "mascots")
    dirs.append(data_base / "intentshell" / "assets" / "mascots")
    dirs.append(packaged_assets_root() / "mascots")
    return dirs


def is_artwork_enabled() -> bool:
    """Return False when plain/no-mascot mode explicitly disables character chrome."""
    if os.environ.get("SOFTSHELL_PLAIN_UI", "").strip().lower() in ("1", "true", "yes"):
        return False
    return True


def _candidate_files_in_root(root: Path, mascot: str, key: str, is_state: bool = False) -> List[Path]:
    cands: List[Path] = []
    for ext in SUPPORTED_EXTENSIONS:
        if is_state:
            cands.append(root / mascot / "states" / f"{key}{ext}")
            cands.append(root / mascot / f"state_{key}{ext}")
        cands.append(root / mascot / f"{key}{ext}")
        cands.append(root / f"{mascot}_{key}{ext}")
        cands.append(root / f"{mascot}-{key}{ext}")
    return cands


def _is_nonempty_asset(p: Path) -> bool:
    try:
        return p.is_file() and p.stat().st_size > 16
    except OSError:
        return False


def _resolve_asset_in_roots(
    mid: str,
    slot: str,
    state: Optional[str],
    strict_slot: bool,
    roots: List[Path],
) -> Optional[ResolvedAsset]:
    """Resolve one file using the documented root/slot precedence."""
    norm_state = (state or "").strip().lower() or None
    if norm_state and norm_state in EXPRESSION_STATES:
        for root in roots:
            for cand in _candidate_files_in_root(root, mid, norm_state, is_state=True):
                if _is_nonempty_asset(cand):
                    return ResolvedAsset(
                        mascot=mid,
                        requested_slot=slot,
                        resolved_slot=f"state:{norm_state}",
                        state=norm_state,
                        path=cand,
                        ext=cand.suffix.lower(),
                    )
        if strict_slot:
            return None

    slot_chain = (slot,) if strict_slot else _SLOT_FALLBACKS.get(slot, (slot, "portrait", "full", "avatar"))
    for cand_slot in slot_chain:
        for root in roots:
            for cand in _candidate_files_in_root(root, mid, cand_slot, is_state=False):
                if _is_nonempty_asset(cand):
                    return ResolvedAsset(
                        mascot=mid,
                        requested_slot=slot,
                        resolved_slot=cand_slot,
                        state=norm_state,
                        path=cand,
                        ext=cand.suffix.lower(),
                    )
    return None


def resolve_mascot_asset(
    mascot: str,
    slot: str = "portrait",
    state: Optional[str] = None,
    *,
    strict_slot: bool = False,
) -> Optional[ResolvedAsset]:
    """Resolve an illustrated mascot asset file if available.

    State-specific paths are returned only when they contain genuinely distinct
    character/state artwork. Duplicate copies of neutral art or another state
    remain pending and are never presented as expression illustrations.
    """
    if not is_artwork_enabled():
        return None

    mid = (mascot or "").strip().lower()
    if mid not in MASCOT_SPECS:
        return None
    if state and state.strip().lower() in EXPRESSION_STATES:
        bespoke = resolve_mascot_state_artwork(mid, state)
        if bespoke is not None:
            return bespoke
        if strict_slot:
            return None
        # A missing expression is not silently returned as a state image. Let the
        # caller choose its explicit neutral portrait fallback instead.
        state = None

    roots = [d for d in artwork_search_dirs() if d.is_dir()]
    if not roots:
        return None
    return _resolve_asset_in_roots(mid, slot, state, strict_slot, roots)


def _png_rgba_pixels(data: bytes) -> Tuple[int, int, bytes]:
    """Decode non-interlaced PNGs using the standard library (no Pillow dependency)."""
    import struct
    import zlib

    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("invalid PNG signature")
    offset = 8
    width = height = bit_depth = color_type = interlace = None
    compressed = bytearray()
    palette = b""
    transparency = b""
    saw_end = False
    while offset + 12 <= len(data):
        length = struct.unpack_from(">I", data, offset)[0]
        chunk_type = data[offset + 4:offset + 8]
        start = offset + 8
        end = start + length
        if end + 4 > len(data):
            raise ValueError("truncated PNG chunk")
        payload = data[start:end]
        expected_crc = struct.unpack_from(">I", data, end)[0]
        actual_crc = zlib.crc32(chunk_type + payload) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            raise ValueError("PNG chunk checksum mismatch")
        if chunk_type == b"IHDR":
            if length != 13 or width is not None:
                raise ValueError("invalid PNG header")
            width, height, bit_depth, color_type, compression, filtering, interlace = struct.unpack(
                ">IIBBBBB", payload
            )
            if not width or not height or width * height > 100_000_000:
                raise ValueError("invalid or oversized PNG dimensions")
            if compression != 0 or filtering != 0 or interlace not in (0, 1):
                raise ValueError("unsupported PNG encoding")
        elif chunk_type == b"PLTE":
            palette = payload
        elif chunk_type == b"tRNS":
            transparency = payload
        elif chunk_type == b"IDAT":
            compressed.extend(payload)
        elif chunk_type == b"IEND":
            if length != 0:
                raise ValueError("invalid PNG end chunk")
            saw_end = True
            offset = end + 4
            break
        offset = end + 4
    if not saw_end or width is None or not compressed:
        raise ValueError("incomplete PNG image")
    if interlace != 0:
        raise ValueError("interlaced PNG requires an external image decoder")

    channels_by_type = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    channels = channels_by_type.get(color_type)
    if channels is None:
        raise ValueError("unsupported PNG color type")
    valid_depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
    if bit_depth not in valid_depths[color_type]:
        raise ValueError("unsupported PNG bit depth")
    if color_type == 3 and (not palette or len(palette) % 3 or len(palette) > 768):
        raise ValueError("invalid indexed PNG palette")

    row_bytes = (width * channels * bit_depth + 7) // 8
    bpp = max(1, (channels * bit_depth + 7) // 8)
    expected_size = height * (row_bytes + 1)
    try:
        decoded = zlib.decompress(bytes(compressed))
    except zlib.error as exc:
        raise ValueError("corrupt PNG image data") from exc
    if len(decoded) != expected_size:
        raise ValueError("PNG pixel data length does not match dimensions")

    raw_rows = []
    previous = bytearray(row_bytes)
    cursor = 0
    for _row in range(height):
        filter_kind = decoded[cursor]
        cursor += 1
        scan = bytearray(decoded[cursor:cursor + row_bytes])
        cursor += row_bytes
        if filter_kind > 4:
            raise ValueError("invalid PNG row filter")
        for idx in range(row_bytes):
            left = scan[idx - bpp] if idx >= bpp else 0
            above = previous[idx]
            upper_left = previous[idx - bpp] if idx >= bpp else 0
            if filter_kind == 1:
                scan[idx] = (scan[idx] + left) & 255
            elif filter_kind == 2:
                scan[idx] = (scan[idx] + above) & 255
            elif filter_kind == 3:
                scan[idx] = (scan[idx] + ((left + above) // 2)) & 255
            elif filter_kind == 4:
                predictor = left + above - upper_left
                pa, pb, pc = abs(predictor - left), abs(predictor - above), abs(predictor - upper_left)
                chosen = left if pa <= pb and pa <= pc else (above if pb <= pc else upper_left)
                scan[idx] = (scan[idx] + chosen) & 255
        raw_rows.append(bytes(scan))
        previous = scan

    def _samples(row: bytes):
        if bit_depth == 8:
            return list(row)
        if bit_depth == 16:
            return [int.from_bytes(row[i:i + 2], "big") for i in range(0, len(row), 2)]
        mask = (1 << bit_depth) - 1
        values = []
        for x in range(width * channels):
            bit = x * bit_depth
            shift = 8 - bit_depth - (bit % 8)
            values.append((row[bit // 8] >> shift) & mask)
        return values

    max_sample = (1 << bit_depth) - 1
    rgba = bytearray(width * height * 4)
    out = 0
    for y, row in enumerate(raw_rows):
        values = _samples(row)
        for x in range(width):
            px = values[x * channels:(x + 1) * channels]
            if color_type == 0:
                sample = px[0]
                gray = sample if bit_depth == 8 else (sample >> 8 if bit_depth == 16 else (sample * 255 // max_sample))
                alpha = 0 if transparency and len(transparency) == 2 and sample == int.from_bytes(transparency, "big") else 255
                colors = (gray, gray, gray, alpha)
            elif color_type == 2:
                rgb = tuple(value if bit_depth == 8 else value >> 8 for value in px)
                alpha = 255
                if len(transparency) == 6:
                    key = struct.unpack(">HHH", transparency)
                    alpha = 0 if tuple(px) == key else 255
                colors = (*rgb, alpha)
            elif color_type == 3:
                idx = px[0]
                if idx * 3 + 2 >= len(palette):
                    raise ValueError("indexed PNG references a missing palette entry")
                rgb = tuple(palette[idx * 3:idx * 3 + 3])
                alpha = transparency[idx] if idx < len(transparency) else 255
                colors = (*rgb, alpha)
            elif color_type == 4:
                gray, alpha_value = px
                gray8 = gray if bit_depth == 8 else gray >> 8
                alpha8 = alpha_value if bit_depth == 8 else alpha_value >> 8
                colors = (gray8, gray8, gray8, alpha8)
            else:
                rgba_px = tuple(value if bit_depth == 8 else value >> 8 for value in px)
                colors = rgba_px
            rgba[out:out + 4] = bytes(colors)
            out += 4
    return width, height, bytes(rgba)


def _asset_fingerprint(path: Path) -> Tuple[str, str]:
    """Return byte and normalized-pixel hashes, rejecting undecodable artwork."""
    raw = hashlib.sha256()
    chunks = []
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            raw.update(chunk)
            chunks.append(chunk)
    data = b"".join(chunks)
    raw_digest = raw.hexdigest()
    ext = path.suffix.lower()
    width = height = 0
    rgba = b""

    if ext in (".png", ".webp"):
        # Prefer optimized decoders. The native PNG fallback keeps the toolkit-neutral
        # artwork inventory useful in minimal Python installs without Pillow or Qt.
        try:
            from PIL import Image
            import io
            with Image.open(io.BytesIO(data)) as image:
                image.load()
                rgba_image = image.convert("RGBA")
                width, height, rgba = rgba_image.width, rgba_image.height, rgba_image.tobytes()
        except Exception as pillow_exc:
            try:
                from PySide6.QtGui import QImage
                image = QImage(str(path))
                if image.isNull():
                    raise ValueError(f"Qt could not decode {ext}")
                image = image.convertToFormat(QImage.Format_RGBA8888)
                width, height = image.width(), image.height()
                rgba = bytes(image.constBits())[: image.sizeInBytes()]
            except Exception as qt_exc:
                if ext == ".png":
                    try:
                        width, height, rgba = _png_rgba_pixels(data)
                    except Exception as png_exc:
                        raise ValueError(f"PNG decode failed: {png_exc}") from pillow_exc
                else:
                    raise ValueError(f"WebP decode failed: {qt_exc}") from pillow_exc
    elif ext == ".svg":
        import xml.etree.ElementTree as ET
        root = ET.fromstring(data)
        if root.tag.rsplit("}", 1)[-1].lower() != "svg":
            raise ValueError("SVG root element is missing")
        try:
            from PySide6.QtSvg import QSvgRenderer
            from PySide6.QtGui import QImage, QPainter
            from PySide6.QtCore import Qt
            renderer = QSvgRenderer(str(path))
            if not renderer.isValid():
                raise ValueError("Qt could not render SVG")
            image = QImage(128, 128, QImage.Format_RGBA8888)
            image.fill(Qt.transparent)
            painter = QPainter(image)
            renderer.render(painter)
            painter.end()
            width, height, rgba = image.width(), image.height(), bytes(image.constBits())[: image.sizeInBytes()]
        except ImportError as exc:
            # Without a renderer, visual uniqueness cannot be established; fail closed.
            raise ValueError("SVG renderer unavailable; uniqueness cannot be verified") from exc
    else:
        raise ValueError(f"unsupported artwork format: {ext}")

    pixel_hash = hashlib.sha256()
    pixel_hash.update(f"{width}x{height}:RGBA:".encode("ascii"))
    pixel_hash.update(rgba)
    return raw_digest, pixel_hash.hexdigest()

def _state_art_signature(roots: List[Path]) -> Tuple[object, ...]:
    """Cheap invalidation key for the state-art inventory, including new files."""
    signature: List[object] = [tuple(str(root) for root in roots)]
    for root in roots:
        provenance = root / "provenance.json"
        try:
            stat = provenance.stat()
            signature.append((str(provenance), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
        except OSError:
            signature.append((str(provenance), None, None))
        for mid in MASCOT_SPECS:
            for directory in (root, root / mid, root / mid / "states"):
                try:
                    stat = directory.stat()
                    signature.append((str(directory), stat.st_mtime_ns, stat.st_ctime_ns))
                except OSError:
                    signature.append((str(directory), None, None))
            for slot in ARTWORK_SLOTS:
                for cand in _candidate_files_in_root(root, mid, slot, is_state=False):
                    try:
                        stat = cand.stat()
                        if cand.is_file():
                            signature.append((str(cand), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
                    except OSError:
                        pass
            for state in EXPRESSION_STATES:
                for cand in _candidate_files_in_root(root, mid, state, is_state=True):
                    try:
                        stat = cand.stat()
                        if cand.is_file():
                            signature.append((str(cand), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
                    except OSError:
                        pass
    return tuple(signature)


def _state_artwork_manifest_approved(root: Path, mascot: str, state: str, candidate: Path) -> bool:
    """Only state files explicitly recorded by the confirmed importer are trusted."""
    manifest = root / "provenance.json"
    try:
        payload = json.loads(manifest.read_text(encoding="utf-8"))
        if payload.get("schema_version") != 2 or not isinstance(payload.get("files"), list):
            return False
        resolved = candidate.resolve(strict=True)
        if root.resolve() not in resolved.parents or candidate.is_symlink(): return False
        digest = sha256_file(candidate)
        return any(isinstance(item, dict) and item.get("kind") == "state" and
            item.get("mascot") == mascot and item.get("slot") == state and
            Path(item.get("installed", "")).resolve(strict=False) == resolved and
            item.get("sha256") == digest for item in payload["files"])
    except (OSError, ValueError, TypeError, AttributeError, json.JSONDecodeError):
        return False


def state_artwork_inventory(*, force_refresh: bool = False) -> Dict[str, object]:
    """Inventory real, unique character/state artwork without counting duplicates.

    A state asset is counted only when its content differs from every core mascot
    slot and from every other state illustration. Missing and duplicate files
    remain explicit fallback dependencies; behavior-state support is reported
    independently from artwork availability.
    """
    global _STATE_ART_INVENTORY_CACHE
    roots = [d for d in artwork_search_dirs() if d.is_dir()]
    signature = _state_art_signature(roots)
    if not force_refresh and _STATE_ART_INVENTORY_CACHE is not None:
        cached_signature, cached_inventory = _STATE_ART_INVENTORY_CACHE
        if cached_signature == signature:
            return cached_inventory

    core_fingerprints: Dict[str, Tuple[str, str]] = {}
    for mid in MASCOT_SPECS:
        for slot in ARTWORK_SLOTS:
            core = _resolve_asset_in_roots(mid, slot, None, True, roots)
            if core is not None:
                try:
                    byte_hash, pixel_hash = _asset_fingerprint(core.path)
                    core_fingerprints[str(core.path)] = (byte_hash, pixel_hash)
                except Exception:
                    # Corrupt core files are never used to classify or mask state art.
                    pass
    core_byte_hashes = {item[0] for item in core_fingerprints.values()}
    core_pixel_hashes = {item[1] for item in core_fingerprints.values()}

    seen_state_hashes: Dict[str, Dict[str, str]] = {}
    mascot_inventory: Dict[str, Dict[str, object]] = {}
    distinct_files: List[Dict[str, str]] = []
    actual_file_count = 0
    corrupt_file_count = 0
    unapproved_file_count = 0

    for mid in MASCOT_SPECS:
        per_state: Dict[str, Dict[str, object]] = {}
        for state in EXPRESSION_STATES:
            candidates: List[Path] = []
            for root in roots:
                for candidate in _candidate_files_in_root(root, mid, state, is_state=True):
                    if _is_nonempty_asset(candidate) and candidate not in candidates:
                        candidates.append(candidate)
            actual_file_count += len(candidates)
            selected: Optional[Path] = None
            duplicate_reason = "pending"
            duplicate_of: Optional[str] = None
            selected_byte_hash: Optional[str] = None

            for candidate in candidates:
                try:
                    resolved_candidate = candidate.resolve(strict=True)
                    owning_root = next((root for root in roots if root.resolve() in resolved_candidate.parents), None)
                    if candidate.is_symlink() or owning_root is None or candidate.stat().st_size > 32 * 1024 * 1024:
                        unapproved_file_count += 1
                        duplicate_reason = "unapproved_or_unsafe_path"
                        duplicate_of = None
                        continue
                    byte_hash, pixel_hash = _asset_fingerprint(candidate)
                except Exception:
                    corrupt_file_count += 1
                    duplicate_reason = "corrupt_or_unsupported"
                    duplicate_of = None
                    continue
                if not any(_state_artwork_manifest_approved(root, mid, state, candidate) for root in roots if root in candidate.parents):
                    unapproved_file_count += 1
                    duplicate_reason = "unapproved_manifest"
                    duplicate_of = None
                    continue
                if byte_hash in core_byte_hashes or pixel_hash in core_pixel_hashes:
                    duplicate_reason = "duplicate_core_artwork"
                    duplicate_of = next(
                        (path for path, hashes in core_fingerprints.items() if byte_hash in hashes or pixel_hash in hashes),
                        None,
                    )
                    continue
                prior = seen_state_hashes.get(pixel_hash) or seen_state_hashes.get(byte_hash)
                if prior is not None:
                    duplicate_reason = "duplicate_state_artwork"
                    duplicate_of = prior["path"]
                    continue
                selected = candidate
                selected_byte_hash = byte_hash
                seen_state_hashes[pixel_hash] = {"path": str(candidate), "mascot": mid, "state": state}
                seen_state_hashes[byte_hash] = {"path": str(candidate), "mascot": mid, "state": state}
                break

            if selected is not None:
                entry = {
                    "status": "distinct",
                    "distinct": True,
                    "path": str(selected),
                    "sha256": selected_byte_hash,
                    "duplicate_of": None,
                }
                distinct_files.append({
                    "mascot": mid,
                    "state": state,
                    "path": str(selected),
                    "sha256": str(selected_byte_hash),
                })
            else:
                entry = {
                    "status": duplicate_reason,
                    "distinct": False,
                    "path": str(candidates[0]) if candidates else None,
                    "sha256": None,
                    "duplicate_of": duplicate_of,
                }
            per_state[state] = entry
        mascot_inventory[mid] = {"states": per_state}

    fallback_states = {
        mid: [state for state, entry in data["states"].items() if not entry["distinct"]]
        for mid, data in mascot_inventory.items()
    }
    total_expected = len(MASCOT_SPECS) * len(EXPRESSION_STATES)
    inventory: Dict[str, object] = {
        "behavioral_states_implemented": list(EXPRESSION_STATES),
        "behavioral_states_count": len(EXPRESSION_STATES),
        "state_artwork_slots_expected": total_expected,
        "state_artwork_files_found": actual_file_count,
        "corrupt_or_unsupported_state_artwork_count": corrupt_file_count,
        "unapproved_state_artwork_count": unapproved_file_count,
        "distinct_state_artwork_count": len(distinct_files),
        "distinct_state_artwork_files": distinct_files,
        "states_using_neutral_fallback": fallback_states,
        "fallback_state_count": sum(len(states) for states in fallback_states.values()),
        "remaining_original_artwork_dependencies": [
            "Bespoke character-specific expression poses for each state not listed in distinct_state_artwork_files."
        ] if len(distinct_files) < total_expected else [],
        "mascots": mascot_inventory,
    }
    _STATE_ART_INVENTORY_CACHE = (signature, inventory)
    return inventory


def resolve_mascot_state_artwork(mascot: str, state: str) -> Optional[ResolvedAsset]:
    """Resolve only a verified distinct state illustration for this mascot."""
    if not is_artwork_enabled():
        return None
    mid = (mascot or "").strip().lower()
    st = (state or "").strip().lower()
    if mid not in MASCOT_SPECS or st not in EXPRESSION_STATES:
        return None
    inventory = state_artwork_inventory()
    entry = inventory["mascots"][mid]["states"][st]
    if not entry["distinct"]:
        return None
    path = Path(entry["path"])
    return ResolvedAsset(mid, "full", f"state:{st}", st, path, path.suffix.lower())


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def artwork_status() -> Dict[str, object]:
    """Inspect installed Crab Crew artwork slots and approved reference sheets."""
    per_mascot: Dict[str, Dict[str, object]] = {}
    total_slots_present = 0
    total_slots_expected = len(MASCOT_SPECS) * len(ARTWORK_SLOTS)

    for mid in MASCOT_SPECS:
        slots_found: Dict[str, Optional[str]] = {}
        for slot in ARTWORK_SLOTS:
            res = resolve_mascot_asset(mid, slot=slot, strict_slot=True)
            slots_found[slot] = str(res.path) if res else None
            if res:
                total_slots_present += 1
        states_found: Dict[str, str] = {}
        for st in EXPRESSION_STATES:
            sres = resolve_mascot_asset(mid, slot="full", state=st, strict_slot=True)
            if sres:
                states_found[st] = str(sres.path)
        any_art = resolve_mascot_asset(mid, slot="portrait", strict_slot=False)
        per_mascot[mid] = {
            "ready": any_art is not None,
            "primary_path": str(any_art.path) if any_art else None,
            "slots": slots_found,
            "states": states_found,
        }

    # Also check repo docs/reference for approved Notion master sheets when running from source
    repo_ref_dir = Path(__file__).resolve().parents[3] / "docs" / "reference"
    refs: Dict[str, Optional[str]] = {}
    for ref_name in (
        "SoftShell_Crab_Crew_Approved_Lineup.png",
        "SoftShell_Five_Mascot_Cove.png",
    ):
        rp = repo_ref_dir / ref_name
        refs[ref_name] = str(rp) if rp.is_file() else None

    ready_mascots = [m for m, info in per_mascot.items() if info["ready"]]
    total_states_expected = len(MASCOT_SPECS) * len(EXPRESSION_STATES)
    art_inventory = state_artwork_inventory()
    state_details = art_inventory["mascots"]
    missing_bespoke_states: Dict[str, List[str]] = {
        m: list(art_inventory["states_using_neutral_fallback"][m])
        for m in MASCOT_SPECS
    }
    return {
        "artwork_enabled": is_artwork_enabled(),
        "search_dirs": [str(d) for d in artwork_search_dirs()],
        "ready_mascots": ready_mascots,
        "all_mascots_have_art": len(ready_mascots) == len(MASCOT_SPECS),
        "slots_present": total_slots_present,
        "slots_expected": total_slots_expected,
        # Compatibility fields now count only unique, non-neutral, character/state art.
        "expression_states_present": art_inventory["distinct_state_artwork_count"],
        "expression_states_expected": total_states_expected,
        "procedural_state_engine_ready": True,
        "supported_expression_states": list(EXPRESSION_STATES),
        "behavioral_states_implemented": art_inventory["behavioral_states_implemented"],
        "behavioral_states_count": art_inventory["behavioral_states_count"],
        "distinct_state_artwork_files": art_inventory["distinct_state_artwork_files"],
        "state_artwork_files_found": art_inventory["state_artwork_files_found"],
        "states_using_neutral_fallback": art_inventory["states_using_neutral_fallback"],
        "fallback_state_count": art_inventory["fallback_state_count"],
        "remaining_original_artwork_dependencies": art_inventory["remaining_original_artwork_dependencies"],
        "state_artwork_inventory": state_details,
        "missing_bespoke_state_illustrations": missing_bespoke_states,
        "mascots": per_mascot,
        "reference_sheets": refs,
    }


def _artwork_dimensions(path: Path, data: bytes) -> Tuple[int, int, str]:
    """Headless structural validation and dimensions for supported artwork formats."""
    ext = path.suffix.lower()
    if ext == ".png":
        if len(data) < 24 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("invalid PNG signature or truncated header")
        width, height = struct.unpack_from(">II", data, 16)
        _validate_art_dimensions(width, height)
        _png_rgba_pixels(data)  # CRC, chunk, compressed-pixel and filter validation
        return width, height, "image/png"
    if ext == ".webp":
        if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
            raise ValueError("invalid WebP RIFF header")
        riff_size = struct.unpack_from("<I", data, 4)[0]
        if riff_size + 8 != len(data):
            raise ValueError("WebP RIFF length mismatch")
        chunk_type = data[12:16]
        length = struct.unpack_from("<I", data, 16)[0]
        payload = data[20:20 + length]
        if len(payload) != length:
            raise ValueError("truncated WebP image chunk")
        if chunk_type == b"VP8X" and length >= 10:
            width = 1 + int.from_bytes(payload[4:7], "little")
            height = 1 + int.from_bytes(payload[7:10], "little")
        elif chunk_type == b"VP8L" and length >= 5 and payload[0] == 0x2F:
            bits = int.from_bytes(payload[1:5], "little")
            width = (bits & 0x3FFF) + 1
            height = ((bits >> 14) & 0x3FFF) + 1
        elif chunk_type == b"VP8 " and length >= 10 and payload[3:6] == b"\x9d\x01\x2a":
            width = struct.unpack_from("<H", payload, 6)[0] & 0x3FFF
            height = struct.unpack_from("<H", payload, 8)[0] & 0x3FFF
        else:
            raise ValueError("unsupported or malformed WebP image chunk")
        _validate_art_dimensions(width, height)
        # Pixel decoder is required to verify that a header-only/truncated file is not accepted.
        _asset_fingerprint(path)
        return width, height, "image/webp"
    if ext == ".svg":
        if len(data) > 4 * 1024 * 1024:
            raise ValueError("SVG exceeds 4 MiB safety limit")
        root = ET.fromstring(data)
        if root.tag.rsplit("}", 1)[-1].lower() != "svg":
            raise ValueError("SVG root element is not <svg>")
        for element in root.iter():
            tag = element.tag.rsplit("}", 1)[-1].lower()
            if tag in {"script", "foreignobject", "iframe", "object", "embed"}:
                raise ValueError(f"unsafe SVG element: {tag}")
            for key, value in element.attrib.items():
                key_local = key.rsplit("}", 1)[-1].lower()
                val = value.strip().lower()
                if key_local.startswith("on") or key_local in {"href", "src"} and not val.startswith(("#", "data:image/")):
                    raise ValueError(f"unsafe external/event SVG attribute: {key_local}")
                if "url(" in val and not val.startswith("url(#"):
                    raise ValueError("external SVG URL reference is not allowed")
        def numeric(raw):
            if not raw:
                return None
            raw = str(raw).strip().lower().removesuffix("px")
            try: return float(raw)
            except ValueError: return None
        width, height = numeric(root.attrib.get("width")), numeric(root.attrib.get("height"))
        view_box = root.attrib.get("viewBox") or root.attrib.get("viewbox")
        if (width is None or height is None) and view_box:
            try:
                _x, _y, vbw, vbh = (float(part) for part in view_box.replace(",", " ").split())
                width = width or vbw; height = height or vbh
            except Exception:
                raise ValueError("invalid SVG viewBox")
        if width is None or height is None or width != int(width) or height != int(height):
            raise ValueError("SVG needs numeric width/height or viewBox dimensions")
        width, height = int(width), int(height)
        _validate_art_dimensions(width, height)
        return width, height, "image/svg+xml"
    raise ValueError(f"unsupported artwork format: {ext or '(no extension)'}")


def _validate_art_dimensions(width: int, height: int) -> None:
    if width < 64 or height < 64:
        raise ValueError("artwork dimensions must be at least 64x64 pixels")
    if width > 4096 or height > 4096 or width * height > 16_777_216:
        raise ValueError("artwork dimensions exceed 4096px or 16 megapixels")


def _slot_key_from_path(path: Path, source_root: Path):
    """Return (kind, mascot, slot) for recognized nested or flat filename layouts."""
    try: rel = path.relative_to(source_root)
    except ValueError: return None
    stem = path.stem.lower().replace("-", "_")
    parts = [part.lower() for part in rel.parts]
    if len(parts) >= 3 and parts[-2] == "states" and parts[-3] in MASCOT_SPECS and stem in EXPRESSION_STATES:
        return ("state", parts[-3], stem)
    if len(parts) >= 2 and parts[-2] in MASCOT_SPECS:
        mascot = parts[-2]
        if stem in EXPRESSION_STATES: return ("state", mascot, stem)
        if stem in ARTWORK_SLOTS: return ("base", mascot, stem)
        if stem == mascot: return ("base", mascot, "portrait")
    for mascot in MASCOT_SPECS:
        if stem == mascot: return ("base", mascot, "portrait")
        prefix = mascot + "_"
        if stem.startswith(prefix):
            name = stem[len(prefix):]
            if name in EXPRESSION_STATES: return ("state", mascot, name)
            if name in ARTWORK_SLOTS: return ("base", mascot, name)
    return None


def _candidate_state_files(source_root: Path):
    found = {mid: {state: [] for state in EXPRESSION_STATES} for mid in MASCOT_SPECS}
    base = {mid: {slot: [] for slot in ARTWORK_SLOTS} for mid in MASCOT_SPECS}
    for path in sorted(source_root.rglob("*")):
        if not path.is_file():
            continue
        key = _slot_key_from_path(path, source_root)
        if not key:
            continue
        kind, mascot, slot = key
        record = {"path": str(path), "extension": path.suffix.lower(), "supported": path.suffix.lower() in SUPPORTED_EXTENSIONS}
        if kind == "state": found[mascot][slot].append(record)
        else: base[mascot][slot].append(record)
    return found, base


def _fingerprints_for_existing(roots: List[Path]):
    fingerprints = {}
    for root in roots:
        for mid in MASCOT_SPECS:
            for slot in ARTWORK_SLOTS:
                for candidate in _candidate_files_in_root(root, mid, slot, is_state=False):
                    if not candidate.is_file(): continue
                    try:
                        byte_hash, pixel_hash = _asset_fingerprint(candidate)
                        fingerprints.setdefault(pixel_hash, str(candidate))
                        fingerprints.setdefault(byte_hash, str(candidate))
                    except Exception:
                        pass
            for state in EXPRESSION_STATES:
                for candidate in _candidate_files_in_root(root, mid, state, is_state=True):
                    if not candidate.is_file(): continue
                    try:
                        byte_hash, pixel_hash = _asset_fingerprint(candidate)
                        fingerprints.setdefault(pixel_hash, str(candidate))
                        fingerprints.setdefault(byte_hash, str(candidate))
                    except Exception:
                        pass
    return fingerprints


def validate_artwork_directory(source_dir: str | Path, *, dest_dir: Optional[Path] = None) -> Dict[str, object]:
    """Validate supplied state art (all 60 slots) and base overrides without writes.

    Validation is toolkit-independent. Each file must decode, have safe dimensions,
    pass format/content checks, and be pixel-distinct from current artwork and the
    other supplied candidates. Base-slot candidates are reported separately because
    they would shadow existing approved artwork when installed in the user override root.
    """
    src = Path(source_dir).expanduser().resolve()
    if not src.is_dir():
        raise FileNotFoundError(f"Artwork source directory not found: {src}")
    target_root = Path(dest_dir or user_mascots_dir()).expanduser().resolve()
    state_files, base_files = _candidate_state_files(src)
    existing_roots = [root for root in artwork_search_dirs() if root.is_dir()]
    existing_hashes = _fingerprints_for_existing(existing_roots)
    source_hashes = {}
    base_results = []

    def validate_file(record, kind, mascot, name):
        path = Path(record["path"])
        item = {**record, "mascot": mascot, "slot": name, "kind": kind,
                "status": "invalid", "width": None, "height": None,
                "sha256": None, "pixel_hash": None, "duplicate_of": None,
                "error": None}
        try:
            resolved = path.resolve(strict=True)
            if src != resolved and src not in resolved.parents:
                raise ValueError("source symlink escapes the selected artwork folder")
            if path.is_symlink():
                raise ValueError("symbolic-link assets are not imported")
            size = path.stat().st_size
            if size > 32 * 1024 * 1024:
                raise ValueError("asset exceeds 32 MiB safety limit")
            if not record["supported"]:
                item["status"] = "unsupported_format"
                item["error"] = f"Unsupported format {path.suffix or '(none)'}"
                return item
            data = path.read_bytes()
            width, height, media_type = _artwork_dimensions(path, data)
            byte_hash = hashlib.sha256(data).hexdigest()
            if path.suffix.lower() == ".svg":
                canonical = ET.canonicalize(data.decode("utf-8"), strip_text=True).encode("utf-8")
                pixel_hash = hashlib.sha256(canonical).hexdigest()
            else:
                actual_byte_hash, pixel_hash = _asset_fingerprint(path)
                byte_hash = actual_byte_hash
            item.update(status="valid", width=width, height=height, media_type=media_type,
                        sha256=byte_hash, pixel_hash=pixel_hash)
            duplicate = existing_hashes.get(pixel_hash) or existing_hashes.get(byte_hash)
            if duplicate:
                item.update(status="duplicate_artwork", duplicate_of=duplicate)
            elif pixel_hash in source_hashes or byte_hash in source_hashes:
                item.update(status="duplicate_artwork", duplicate_of=source_hashes.get(pixel_hash, source_hashes.get(byte_hash)))
            else:
                source_hashes[pixel_hash] = str(path)
                source_hashes[byte_hash] = str(path)
        except Exception as exc:
            item["status"] = "invalid_content"
            item["error"] = f"{type(exc).__name__}: {exc}"
        return item

    state_slots = {}
    valid_imports = []
    for mascot in MASCOT_SPECS:
        state_slots[mascot] = {}
        for state in EXPRESSION_STATES:
            candidates = state_files[mascot][state]
            existing_candidates = [
                candidate for root in existing_roots
                for candidate in _candidate_files_in_root(root, mascot, state, is_state=True)
                if candidate.is_file()
            ]
            existing_path = str(existing_candidates[0]) if existing_candidates else None
            if not candidates:
                result = {"mascot": mascot, "state": state, "status": "missing",
                          "candidate": None, "existing_artwork": existing_path,
                          "generated_overlay": True, "will_modify_existing": False}
            elif len(candidates) != 1:
                result = {"mascot": mascot, "state": state, "status": "multiple_candidates",
                          "candidate": None, "candidates": candidates,
                          "existing_artwork": existing_path, "generated_overlay": True,
                          "will_modify_existing": False}
            else:
                checked = validate_file(candidates[0], "state", mascot, state)
                result = {"mascot": mascot, "state": state, "candidate": checked,
                          "existing_artwork": existing_path,
                          "generated_overlay": True, "will_modify_existing": False}
                if checked["status"] == "valid":
                    if existing_candidates:
                        result["status"] = "existing_slot_conflict"
                        checked["error"] = "An existing state artwork file occupies this slot; automatic replacement is disabled"
                    else:
                        result["status"] = "valid"
                        valid_imports.append({"kind": "state", "mascot": mascot, "slot": state,
                                             "source": checked["path"], "sha256": checked["sha256"]})
                else:
                    result["status"] = checked["status"]
            state_slots[mascot][state] = result

    for mascot in MASCOT_SPECS:
        for slot in ARTWORK_SLOTS:
            for candidate in base_files[mascot][slot]:
                checked = validate_file(candidate, "base", mascot, slot)
                dest_path = target_root / mascot / f"{slot}{Path(candidate['path']).suffix.lower()}"
                installed = next((str(root / mascot / f"{slot}{Path(candidate['path']).suffix.lower()}")
                                  for root in existing_roots
                                  if (root / mascot / f"{slot}{Path(candidate['path']).suffix.lower()}").exists()), None)
                checked.update(existing_artwork=installed, would_shadow_approved=bool(installed or any(
                    (root / mascot / f"{slot}{Path(candidate['path']).suffix.lower()}").exists()
                    for root in existing_roots)), target=str(dest_path),
                    status=("base_override_requires_explicit_permission" if checked["status"] == "valid" else checked["status"]))
                base_results.append(checked)

    counts = {}
    for slots in state_slots.values():
        for result in slots.values(): counts[result["status"]] = counts.get(result["status"], 0) + 1
    return {
        "schema_version": 1,
        "source": str(src),
        "target_root": str(target_root),
        "state_slots_expected": len(MASCOT_SPECS) * len(EXPRESSION_STATES),
        "state_slots": state_slots,
        "state_status_counts": counts,
        "valid_state_artwork_count": sum(1 for items in state_slots.values() for item in items.values() if item["status"] == "valid"),
        "missing_state_slots": sum(1 for items in state_slots.values() for item in items.values() if item["status"] == "missing"),
        "base_artwork": base_results,
        "base_override_count": sum(1 for item in base_results if item["status"] == "base_override_requires_explicit_permission"),
        "approved_base_artwork_affected": [item for item in base_results if item.get("would_shadow_approved")],
        "proposed_imports": valid_imports,
        "existing_bespoke_state_count": state_artwork_inventory(force_refresh=True)["distinct_state_artwork_count"],
        "bespoke_state_slots_total": len(MASCOT_SPECS) * len(EXPRESSION_STATES),
        "preview_is_read_only": True,
    }


def preview_artwork_directory(source_dir: str | Path, *, dest_dir: Optional[Path] = None) -> Dict[str, object]:
    """Machine-readable read-only preview contract shared by CLI and GUI callers."""
    return validate_artwork_directory(source_dir, dest_dir=dest_dir)


def _atomic_json_write(path: Path, payload: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".provenance-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    except Exception:
        try: os.unlink(temp_name)
        except OSError: pass
        raise


def install_artwork_directory(
    source_dir: str | Path,
    dest_dir: Optional[Path] = None,
    *,
    confirm: bool = False,
    allow_base_overrides: bool = False,
) -> Dict[str, object]:
    """Validate, stage, and explicitly commit unique state artwork.

    Preview is the default and never writes. Installation requires `confirm=True`.
    Base artwork is only copied with the separate explicit allow flag; existing
    installed files are never replaced by this importer.
    """
    preview = validate_artwork_directory(source_dir, dest_dir=dest_dir)
    result = {**preview, "confirmed": bool(confirm), "imported": False, "imported_count": 0, "files": []}
    if not confirm:
        result["message"] = "Read-only preview only. Re-run with explicit confirmation to install validated assets."
        return result
    target_root = Path(dest_dir or user_mascots_dir()).expanduser().resolve()
    imports = list(preview["proposed_imports"])
    if allow_base_overrides:
        for item in preview["base_artwork"]:
            if item["status"] == "base_override_requires_explicit_permission":
                source = Path(item["path"])
                target = target_root / item["mascot"] / f"{item['slot']}{source.suffix.lower()}"
                if not target.exists():
                    imports.append({"kind": "base", "mascot": item["mascot"], "slot": item["slot"],
                                    "source": str(source), "sha256": item["sha256"], "target": str(target)})
    if not imports:
        result["message"] = "No validated, non-conflicting assets are eligible for installation."
        return result

    target_root.mkdir(parents=True, exist_ok=True)
    try:
        old_manifest_path = target_root / "provenance.json"
        if old_manifest_path.exists():
            old_manifest = json.loads(old_manifest_path.read_text(encoding="utf-8"))
            if not isinstance(old_manifest, dict) or not isinstance(old_manifest.get("files", []), list):
                raise ValueError("Existing provenance manifest is malformed; no files were installed")
        else:
            old_manifest = {"schema_version": 2, "files": []}
        installed = []
        created_paths = []
        with tempfile.TemporaryDirectory(prefix=".artwork-stage-", dir=str(target_root)) as stage_name:
            stage = Path(stage_name)
            staged = []
            for index, item in enumerate(imports):
                source = Path(item["source"]).resolve(strict=True)
                if not Path(preview["source"]).resolve() in source.parents:
                    raise ValueError("Artwork source changed to a path outside the selected directory")
                destination = target_root / item["mascot"]
                if item["kind"] == "state": destination = destination / "states" / f"{item['slot']}{source.suffix.lower()}"
                else: destination = destination / f"{item['slot']}{source.suffix.lower()}"
                if destination.exists() or destination.is_symlink():
                    raise FileExistsError(f"Refusing to overwrite existing artwork: {destination}")
                stage_path = stage / f"asset-{index}{source.suffix.lower()}"
                shutil.copy2(source, stage_path)
                actual_hash = sha256_file(stage_path)
                if actual_hash != item["sha256"]:
                    raise ValueError(f"Source changed during import: {source}")
                staged.append((item, stage_path, destination, actual_hash))
            # Hard-link within the destination filesystem gives atomic create-if-absent
            # behavior and prevents racing over a file created after validation.
            for item, stage_path, destination, actual_hash in staged:
                destination.parent.mkdir(parents=True, exist_ok=True)
                os.link(stage_path, destination)
                created_paths.append((destination, actual_hash))
                if item["kind"] == "state":
                    validation = (preview.get("state_slots", {}).get(item["mascot"], {}).get(item["slot"]) or {}).get("candidate") or {}
                else:
                    validation = next((candidate for candidate in preview.get("base_artwork", [])
                        if candidate.get("mascot") == item["mascot"] and candidate.get("slot") == item["slot"]
                        and candidate.get("path") == item["source"]), {})
                installed.append({"kind": item["kind"], "mascot": item["mascot"],
                    "slot": item["slot"], "source": item["source"],
                    "source_identity": {"basename": source.name, "source_path": str(source), "sha256": actual_hash},
                    "installed": str(destination), "sha256": actual_hash,
                    "validation": {"status": validation.get("status", "valid"), "width": validation.get("width"),
                        "height": validation.get("height"), "media_type": validation.get("media_type"),
                        "pixel_hash": validation.get("pixel_hash")},
                    "approval": {"approved": True, "method": "explicit_confirm_argument",
                        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                    "installed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
            updated_files = list(old_manifest.get("files", [])) + installed
            payload = {"schema_version": 2, "imported_from": preview["source"],
                       "installed_root": str(target_root), "files": updated_files}
            _atomic_json_write(old_manifest_path, payload)
    except Exception as exc:
        for path, expected_hash in reversed(locals().get("created_paths", [])):
            try:
                if path.is_file() and sha256_file(path) == expected_hash:
                    path.unlink()
            except OSError:
                pass
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["message"] = "Import failed; files created by this attempt were rolled back and the previous manifest was preserved."
        return result

    result.update(imported=True, imported_count=len(installed), copied_count=len(installed),
                  mascots_updated=sorted({item["mascot"] for item in installed}), files=installed,
                  manifest=str(target_root / "provenance.json"),
                  message="Validated artwork installed atomically; source files were preserved.")
    return result
