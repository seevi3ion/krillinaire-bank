"""Process a keyed pixel-art sheet into the bank's Dev skin catalog.

Requires Pillow. Run from any directory:
    python scripts/process_skin_sheet.py SHEET.png MANIFEST.json --key ff00ff

The input manifest is an array of objects with id, name, subtitle, rarity,
family, suggestedWeekly and box. An id is skin-<slug>. A box is the
half-open [left, top, right, bottom] rectangle in the input sheet.
Pixel art uses a flat, reserved key color (white by default). Use
--key none for an already transparent sheet and --check to verify existing
outputs byte for byte. Keep the sheet and input manifest outside the bank.
"""

import argparse
from io import BytesIO
import json
from math import ceil
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from PIL import Image, ImageChops, ImageColor


ROOT = Path(__file__).resolve().parents[1]
SIZE = 256
PADDING = ceil(SIZE * 0.08)
MAX_PNG_BYTES = 80_000
DEV_URL = "https://raw.githubusercontent.com/seevi3ion/krillinaire-bank/main/skins/dev"
PRICES = {"common": 120, "rare": 300, "epic": 550, "legendary": 900, "krillion": 1500}
SKIN_ID = re.compile(r"skin-[a-z0-9]+(?:-[a-z0-9]+)*")


def metadata(entry):
    for field in ("id", "name", "subtitle", "rarity", "family"):
        if not isinstance(entry.get(field), str) or not entry[field].strip():
            raise ValueError(f"Missing or invalid {field!r} in skin manifest")
    skin_id = entry["id"]
    if not SKIN_ID.fullmatch(skin_id):
        raise ValueError(f"Invalid skin id: {skin_id!r}")
    rarity = entry["rarity"]
    if rarity not in PRICES:
        raise ValueError(f"{skin_id}: unsupported Dev rarity {rarity!r}")
    weekly = entry.get("suggestedWeekly")
    if type(weekly) is not bool:
        raise ValueError(f"{skin_id}: suggestedWeekly must be a boolean")
    filename = f"{skin_id}.png"
    image_url = f"{DEV_URL}/{filename}"
    return {
        "id": skin_id,
        "name": entry["name"],
        "subtitle": entry["subtitle"],
        "rarity": rarity,
        "price": PRICES[rarity],
        "family": entry["family"],
        "suggestedWeekly": weekly,
        "file": filename,
        "imageUrl": image_url,
        "sprite": image_url,
        "isCustomArt": True,
    }


def keyed_sprite(cell, key, tolerance):
    """Reserve the key and its near colors, then discard RGB under zero alpha."""
    alpha = cell.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    if key is not None:
        rgb = cell.convert("RGB")
        red, green, blue = ImageChops.difference(rgb, Image.new("RGB", cell.size, key)).split()
        distance = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        visible = distance.point(lambda value: 255 if value > tolerance else 0)
        alpha = ImageChops.multiply(alpha, visible)

    bounds = alpha.getbbox()
    if bounds is None or alpha.getextrema() != (0, 255):
        raise ValueError("Cell must contain both visible art and transparent or keyed background")

    # Nearest-neighbor scaling retains the sprite's hard pixel edges.
    cell.putalpha(alpha)
    cropped = cell.crop(bounds)
    scale = (SIZE - 2 * PADDING) / max(cropped.size)
    target = tuple(max(1, round(length * scale)) for length in cropped.size)
    resized = cropped.resize(target, Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", (SIZE, SIZE))
    origin = tuple((SIZE - length) // 2 for length in target)
    canvas.paste(resized, origin, resized.getchannel("A"))
    return canvas


def encode_png(image):
    # Keep source ICC, text, GPS and other metadata out of the final asset.
    stream = BytesIO()
    image.save(stream, format="PNG", optimize=True)
    contents = stream.getvalue()
    if len(contents) >= MAX_PNG_BYTES:
        raise ValueError(f"PNG is {len(contents)} bytes, limit is under {MAX_PNG_BYTES}")
    return contents


def checked_box(entry, size):
    box = entry.get("box")
    if not isinstance(box, list) or len(box) != 4 or any(type(value) is not int for value in box):
        raise ValueError(f"{entry['id']}: box must contain four integer coordinates")
    left, top, right, bottom = box
    if not (0 <= left < right <= size[0] and 0 <= top < bottom <= size[1]):
        raise ValueError(f"{entry['id']}: box is outside the sheet")
    return tuple(box)


def identity(value):
    return str(value).strip().casefold()


def catalog_keys(entry):
    return (
        identity(entry.get("id", "")).removeprefix("skin-"),
        identity(entry.get("name", "")),
        identity(entry.get("file", "")),
    )


def validate_catalog(entries, label):
    keys = [catalog_keys(entry) for entry in entries]
    if not keys:
        return
    if any("" in column or len(set(column)) != len(column) for column in zip(*keys)):
        raise ValueError(f"{label} contains missing or duplicate ids, names or filenames")


def overlaps_catalog(rows, prod_rows):
    if not rows or not prod_rows:
        return False
    left = zip(*(catalog_keys(row) for row in rows))
    right = zip(*(catalog_keys(row) for row in prod_rows))
    return any(set(new) & set(existing) for new, existing in zip(left, right))


def atomic_write(path, data):
    if path.is_file() and path.read_bytes() == data:
        return False
    # Publish a complete file even when two processes inspect the same output.
    stream = NamedTemporaryFile(dir=path.parent, prefix=".skin-", delete=False)
    scratch = Path(stream.name)
    try:
        with stream:
            stream.write(data)
        scratch.replace(path)
    finally:
        scratch.unlink(missing_ok=True)
    return True


def build_outputs(sheet, entries, key, tolerance):
    if not isinstance(entries, list) or not entries:
        raise ValueError("Manifest must be a nonempty array of skins")
    rows = [metadata(entry) for entry in entries]
    validate_catalog(rows, "Input manifest")
    boxes = [checked_box(entry, sheet.size) for entry in entries]
    if len(set(boxes)) != len(boxes):
        raise ValueError("Input manifest repeats a source cell")

    skins = ROOT / "skins"
    prod = json.loads((skins / "catalog_prod.json").read_text(encoding="utf-8"))
    if overlaps_catalog(rows, prod["skins"]):
        raise ValueError("Input manifest collides with a Prod skin")

    catalog = skins / "catalog_dev.json"
    previous_bytes = catalog.read_bytes() if catalog.is_file() else None
    live_dev = json.loads(previous_bytes) if previous_bytes is not None else {"version": 1, "skins": []}
    validate_catalog(live_dev["skins"], "Existing Dev catalog")
    existing = {entry["id"]: entry for entry in live_dev["skins"]}

    outputs = {}
    for row, box in zip(rows, boxes):
        png_path = skins / "dev" / row["file"]
        png = encode_png(keyed_sprite(sheet.crop(box), key, tolerance))
        if png_path.is_file() and row["id"] not in existing and png_path.read_bytes() != png:
            raise ValueError(f"Refusing to replace uncataloged Dev file: {row['file']}")
        outputs[png_path] = png
    if len(set(outputs.values())) != len(rows):
        raise ValueError("Multiple entries produced the same PNG")
    existing.update((entry["id"], entry) for entry in rows)
    live_dev["skins"] = list(existing.values())
    validate_catalog(live_dev["skins"], "Updated Dev catalog")
    catalog_bytes = (json.dumps(live_dev, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if previous_bytes and b"\r\n" in previous_bytes and b"\n" not in previous_bytes.replace(b"\r\n", b""):
        # Respect Git's CRLF checkout while retaining deterministic LF blobs.
        catalog_bytes = catalog_bytes.replace(b"\n", b"\r\n")
    outputs[catalog] = catalog_bytes
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--key", default="ffffff", help="reserved RGB key as six hex digits, or none")
    parser.add_argument("--tolerance", type=int, default=36, help="maximum per-channel distance from the key")
    parser.add_argument("--check", action="store_true", help="compare bytes without writing output")
    args = parser.parse_args()
    if not 0 <= args.tolerance <= 96:
        parser.error("--tolerance must be between 0 and 96")
    if args.key.casefold() == "none":
        key = None
    elif re.fullmatch(r"#?[0-9a-fA-F]{6}", args.key):
        key = ImageColor.getrgb("#" + args.key.lstrip("#"))
    else:
        parser.error("--key must be six hex digits or none")

    try:
        with Image.open(args.sheet) as sheet:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            outputs = build_outputs(sheet.convert("RGBA"), manifest, key, args.tolerance)
        if args.check:
            different = [str(path.relative_to(ROOT)) for path, data in outputs.items()
                         if not path.is_file() or path.read_bytes() != data]
            if different:
                parser.exit(1, "Output differs: " + ", ".join(different) + "\n")
            print(f"Verified {len(outputs) - 1} Dev PNGs and catalog byte for byte.")
        else:
            changed = sum(atomic_write(path, data) for path, data in outputs.items())
            print(f"Processed {len(outputs) - 1} Dev PNGs and catalog. Changed {changed} files.")
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
