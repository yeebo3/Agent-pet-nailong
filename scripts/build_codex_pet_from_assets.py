#!/usr/bin/env python3
"""Build a Codex custom-pet atlas from the provided Nailong/Beliya PNG frames."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from PIL import Image, ImageOps

COLUMNS = 8
ROWS = 9
CELL_WIDTH = 192
CELL_HEIGHT = 208
ATLAS_WIDTH = COLUMNS * CELL_WIDTH
ATLAS_HEIGHT = ROWS * CELL_HEIGHT
SPRITE_MAX = 184
BOTTOM_MARGIN = 10

ROW_SPECS = [
    ("idle", 6),
    ("running-right", 8),
    ("running-left", 8),
    ("waving", 4),
    ("jumping", 5),
    ("failed", 8),
    ("waiting", 6),
    ("running", 6),
    ("review", 6),
]

ROW_PLAN = {
    # Keep the installed/default rest state as Nailong.
    "idle": {
        "animation": "idle_nailong",
        "indices": [0, 1, 2, 3, 4, 5],
    },
    "running-right": {
        "animation": "idle_nailong",
        "indices": [0, 1, 2, 3, 4, 5, 6, 7],
        "offsets": [(-8, 0), (-4, 0), (0, 0), (4, 0), (8, 0), (4, 0), (0, 0), (-4, 0)],
    },
    "running-left": {
        "animation": "idle_nailong",
        "indices": [0, 1, 2, 3, 4, 5, 6, 7],
        "mirror": True,
        "offsets": [(8, 0), (4, 0), (0, 0), (-4, 0), (-8, 0), (-4, 0), (0, 0), (4, 0)],
    },
    "waving": {
        "animation": "idle_nailong",
        "indices": [0, 2, 5, 1],
        "offsets": [(0, 0), (0, -2), (0, -3), (0, 0)],
    },
    "jumping": {
        "animation": "idle_nailong",
        "indices": [0, 2, 4, 6, 7],
        "offsets": [(0, 8), (0, 0), (0, -16), (0, -8), (0, 6)],
    },
    "failed": {
        "animation": "transform",
        "indices": [1, 2, 3, 4, 5, 6, 7, 8],
    },
    "waiting": {
        "animation": "idle_nailong",
        "indices": [0, 1, 2, 3, 4, 5],
    },
    # Show the provided transformation while Codex is actively working.
    "running": {
        "animation": "transform",
        "indices": [0, 3, 6, 9, 12, 15],
    },
    "review": {
        "animation": "idle_nailong",
        "indices": [2, 3, 4, 5, 6, 7],
    },
}


def transparent_image(size: tuple[int, int]) -> Image.Image:
    return Image.new("RGBA", size, (0, 0, 0, 0))


def clear_transparent_rgb(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    data = bytearray(rgba.tobytes())
    for index in range(0, len(data), 4):
        if data[index + 3] == 0:
            data[index] = 0
            data[index + 1] = 0
            data[index + 2] = 0
    return Image.frombytes("RGBA", rgba.size, bytes(data))


def fill_large_internal_alpha_holes(image: Image.Image, min_area: int = 1) -> Image.Image:
    rgba = image.convert("RGBA")
    bbox = rgba.getbbox()
    if bbox is None:
        return rgba

    alpha = rgba.getchannel("A")
    crop = alpha.crop(bbox)
    width, height = crop.size
    alpha_pixels = crop.load()

    outside: set[tuple[int, int]] = set()
    queue: list[tuple[int, int]] = []

    def mark_outside(point: tuple[int, int]) -> None:
        if point not in outside:
            outside.add(point)
            queue.append(point)

    for x in range(width):
        if alpha_pixels[x, 0] == 0:
            mark_outside((x, 0))
        if alpha_pixels[x, height - 1] == 0:
            mark_outside((x, height - 1))
    for y in range(height):
        if alpha_pixels[0, y] == 0:
            mark_outside((0, y))
        if alpha_pixels[width - 1, y] == 0:
            mark_outside((width - 1, y))

    for x, y in queue:
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < width and 0 <= ny < height and alpha_pixels[nx, ny] == 0:
                mark_outside((nx, ny))

    seen = set(outside)
    pixels = rgba.load()

    for y in range(height):
        for x in range(width):
            if alpha_pixels[x, y] != 0 or (x, y) in seen:
                continue

            component: list[tuple[int, int]] = []
            stack = [(x, y)]
            seen.add((x, y))
            while stack:
                px, py = stack.pop()
                component.append((px, py))
                for nx, ny in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
                    if (
                        0 <= nx < width
                        and 0 <= ny < height
                        and alpha_pixels[nx, ny] == 0
                        and (nx, ny) not in seen
                    ):
                        seen.add((nx, ny))
                        stack.append((nx, ny))

            if len(component) < min_area:
                continue

            boundary_colors: list[tuple[int, int, int, int]] = []
            component_set = set(component)
            for px, py in component:
                for nx in range(px - 1, px + 2):
                    for ny in range(py - 1, py + 2):
                        if (
                            0 <= nx < width
                            and 0 <= ny < height
                            and (nx, ny) not in component_set
                        ):
                            color = pixels[bbox[0] + nx, bbox[1] + ny]
                            if color[3] > 0:
                                boundary_colors.append(color)

            if boundary_colors:
                # The Nailong belly hole is bordered mostly by off-white pixels.
                fill = max(boundary_colors, key=boundary_colors.count)
            else:
                fill = (252, 250, 246, 255)

            for px, py in component:
                pixels[bbox[0] + px, bbox[1] + py] = fill

    return rgba


def portable_parts(relative_path: str) -> list[str]:
    parts = [part for part in relative_path.replace("\\", "/").split("/") if part and part != "."]
    if ".." in parts:
        raise ValueError(f"asset path cannot traverse upward: {relative_path}")
    return parts


def load_manifest(asset_root: Path) -> dict[str, object]:
    manifest_path = asset_root / "manifest.json"
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def frame_path(asset_root: Path, animation: dict[str, object], frame: str) -> Path:
    frame_text = str(frame)
    if "/" in frame_text or "\\" in frame_text:
        relative = frame_text
    else:
        relative = f"{animation.get('dir', '')}/{frame_text}"
    return asset_root.joinpath(*portable_parts(relative))


def load_animation_frames(asset_root: Path, manifest: dict[str, object]) -> dict[str, list[Path]]:
    animations = manifest.get("animations", {})
    if not isinstance(animations, dict):
        raise ValueError("manifest.json must contain an animations object")

    result: dict[str, list[Path]] = {}
    for name, animation in animations.items():
        if not isinstance(animation, dict):
            continue
        frames = animation.get("frames", [])
        if not isinstance(frames, list):
            continue
        paths = [frame_path(asset_root, animation, str(frame)) for frame in frames]
        missing = [str(path) for path in paths if not path.is_file()]
        if missing:
            raise FileNotFoundError(f"{name} has missing frames: {missing}")
        result[name] = paths

    return result


def fit_sprite(source: Image.Image, mirror: bool) -> Image.Image:
    sprite = fill_large_internal_alpha_holes(source)
    if mirror:
        sprite = ImageOps.mirror(sprite)

    fitted = sprite.copy()
    fitted.thumbnail((SPRITE_MAX, SPRITE_MAX), Image.Resampling.NEAREST)
    return fitted


def make_cell(source_path: Path, offset: tuple[int, int] = (0, 0), mirror: bool = False) -> Image.Image:
    with Image.open(source_path) as opened:
        sprite = fit_sprite(opened, mirror)

    cell = transparent_image((CELL_WIDTH, CELL_HEIGHT))
    left = (CELL_WIDTH - sprite.width) // 2 + offset[0]
    top = CELL_HEIGHT - sprite.height - BOTTOM_MARGIN + offset[1]
    cell.alpha_composite(sprite, (round(left), round(top)))
    cell = fill_large_internal_alpha_holes(cell, min_area=1)
    return clear_transparent_rgb(cell)


def build_frames(asset_root: Path, output_dir: Path) -> dict[str, object]:
    manifest = load_manifest(asset_root)
    animation_frames = load_animation_frames(asset_root, manifest)
    frames_root = output_dir / "frames"
    if frames_root.exists():
        shutil.rmtree(frames_root)
    frames_root.mkdir(parents=True, exist_ok=True)

    rows = []
    for state, expected_count in ROW_SPECS:
        plan = ROW_PLAN[state]
        indices = plan["indices"]
        if len(indices) != expected_count:
            raise ValueError(f"{state} must have {expected_count} planned frames")

        source_animation = str(plan["animation"])
        source_frames = animation_frames[source_animation]
        offsets = plan.get("offsets", [(0, 0)] * expected_count)
        mirror = bool(plan.get("mirror", False))

        state_dir = frames_root / state
        state_dir.mkdir(parents=True, exist_ok=True)
        frame_records = []
        for column, source_index in enumerate(indices):
            source_path = source_frames[source_index]
            cell = make_cell(source_path, offset=offsets[column], mirror=mirror)
            frame_out = state_dir / f"frame_{column:02d}.png"
            cell.save(frame_out)
            frame_records.append(
                {
                    "column": column,
                    "source_animation": source_animation,
                    "source_frame": source_path.relative_to(asset_root).as_posix(),
                    "offset": list(offsets[column]),
                    "mirror": mirror,
                    "file": str(frame_out),
                }
            )

        rows.append(
            {
                "state": state,
                "frame_count": expected_count,
                "method": "asset-derived",
                "frames": frame_records,
            }
        )

    frames_manifest = {
        "source_asset_root": str(asset_root),
        "cell_width": CELL_WIDTH,
        "cell_height": CELL_HEIGHT,
        "rows": rows,
        "note": "Built only from provided transparent PNG frames; no image generation was used.",
    }
    (frames_root / "frames-manifest.json").write_text(
        json.dumps(frames_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return frames_manifest


def compose_atlas(frames_root: Path, output_png: Path, output_webp: Path) -> None:
    atlas = transparent_image((ATLAS_WIDTH, ATLAS_HEIGHT))
    for row_index, (state, frame_count) in enumerate(ROW_SPECS):
        for column in range(frame_count):
            frame_path = frames_root / state / f"frame_{column:02d}.png"
            with Image.open(frame_path) as opened:
                frame = opened.convert("RGBA")
            atlas.alpha_composite(frame, (column * CELL_WIDTH, row_index * CELL_HEIGHT))

    atlas = clear_transparent_rgb(atlas)
    output_png.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(output_png)
    atlas.save(output_webp, format="WEBP", lossless=True, quality=100, method=6, exact=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--assets",
        default="assets/nailong_beliya",
        help="Path to the provided asset package copied into the project.",
    )
    parser.add_argument(
        "--output-dir",
        default="hatch_runs/nailong_beliya_codex/run",
        help="Run output directory.",
    )
    args = parser.parse_args()

    asset_root = Path(args.assets).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    final_dir = output_dir / "final"
    qa_dir = output_dir / "qa"
    package_dir = output_dir / "package" / "nailong-beliya"

    final_dir.mkdir(parents=True, exist_ok=True)
    qa_dir.mkdir(parents=True, exist_ok=True)

    frames_manifest = build_frames(asset_root, output_dir)
    compose_atlas(
        output_dir / "frames",
        final_dir / "spritesheet.png",
        final_dir / "spritesheet.webp",
    )

    pet_request = {
        "pet_id": "nailong-beliya",
        "display_name": "奶龙贝利亚",
        "description": "A local Codex pet assembled from the provided Nailong/Beliya transparent frames.",
        "source_asset_root": str(asset_root),
        "no_generation_used": True,
    }
    (output_dir / "pet_request.json").write_text(
        json.dumps(pet_request, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (qa_dir / "row-mapping.json").write_text(
        json.dumps(frames_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    if package_dir.exists():
        shutil.rmtree(package_dir)
    package_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(final_dir / "spritesheet.webp", package_dir / "spritesheet.webp")
    (package_dir / "pet.json").write_text(
        json.dumps(
            {
                "id": pet_request["pet_id"],
                "displayName": pet_request["display_name"],
                "description": pet_request["description"],
                "spritesheetPath": "spritesheet.webp",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    print(
        json.dumps(
            {"ok": True, "run_dir": str(output_dir), "package_dir": str(package_dir)},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
