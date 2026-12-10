#!/usr/bin/env python3
"""Generate lightweight WebP previews and update README.md & wallpapers.json."""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageOps

ROOT_DIR = Path(__file__).resolve().parent.parent
WALLPAPERS_DIR = ROOT_DIR / "wallpapers"
PREVIEWS_DIR = ROOT_DIR / "previews"
DATA_FILE = ROOT_DIR / "wallpapers.json"
README_FILE = ROOT_DIR / "README.md"

SUPPORTED_EXTS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".avif",
    ".gif",
}

PREVIEW_MAX_WIDTH = 640
PREVIEW_MAX_HEIGHT = 640
PREVIEW_QUALITY = 78
GALLERY_COLUMNS = 3

GALLERY_START = "<!-- WALLPAPER_GALLERY_START -->"
GALLERY_END = "<!-- WALLPAPER_GALLERY_END -->"


def format_size(num_bytes: int) -> str:
    """Return a human-readable file size string."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def url_path(rel_path: Path) -> str:
    """Convert a relative Path to a URL-safe POSIX path."""
    return quote(rel_path.as_posix(), safe="/")


def get_dimensions_magick(src: Path) -> tuple[int, int]:
    """Fallback dimension lookup via ImageMagick identify."""
    res = subprocess.run(
        ["magick", "identify", "-format", "%w %h", f"{src}[0]"],
        capture_output=True,
        text=True,
        check=True,
    )
    w_str, h_str = res.stdout.strip().split()[:2]
    return int(w_str), int(h_str)


def build_preview_pillow(src: Path, dst: Path) -> tuple[int, int]:
    """Read dimensions and write a compressed WebP preview using Pillow."""
    with Image.open(src) as img:
        img = ImageOps.exif_transpose(img)
        orig_w, orig_h = img.size
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
        preview = img.copy()
        preview.thumbnail(
            (PREVIEW_MAX_WIDTH, PREVIEW_MAX_HEIGHT),
            Image.Resampling.LANCZOS,
        )
        dst.parent.mkdir(parents=True, exist_ok=True)
        preview.save(dst, format="WEBP", quality=PREVIEW_QUALITY, method=6)
        return orig_w, orig_h


def build_preview_magick(src: Path, dst: Path) -> tuple[int, int]:
    """Fallback preview generator using ImageMagick."""
    orig_w, orig_h = get_dimensions_magick(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "magick",
            f"{src}[0]",
            "-auto-orient",
            "-resize",
            f"{PREVIEW_MAX_WIDTH}x{PREVIEW_MAX_HEIGHT}>",
            "-quality",
            str(PREVIEW_QUALITY),
            str(dst),
        ],
        check=True,
    )
    return orig_w, orig_h


def get_dimensions(src: Path) -> tuple[int, int]:
    """Get image dimensions without rewriting an up-to-date preview."""
    try:
        with Image.open(src) as img:
            img = ImageOps.exif_transpose(img)
            return img.size
    except Exception:
        if shutil.which("magick"):
            return get_dimensions_magick(src)
        return (0, 0)


def generate_preview(src: Path, dst: Path, force: bool = False) -> tuple[int, int]:
    """Generate a lightweight WebP preview if missing or outdated."""
    needs_build = (
        force
        or not dst.exists()
        or dst.stat().st_mtime < src.stat().st_mtime
    )
    if not needs_build:
        return get_dimensions(src)

    try:
        return build_preview_pillow(src, dst)
    except Exception:
        if shutil.which("magick"):
            return build_preview_magick(src, dst)
        raise


def iter_wallpapers() -> list[Path]:
    """Return sorted list of wallpaper files inside wallpapers/."""
    if not WALLPAPERS_DIR.exists():
        return []
    files: list[Path] = []
    for path in WALLPAPERS_DIR.rglob("*"):
        if not path.is_file():
            continue
        if any(part.startswith(".") for part in path.relative_to(WALLPAPERS_DIR).parts):
            continue
        if path.suffix.lower() in SUPPORTED_EXTS:
            files.append(path)
    return sorted(files, key=lambda p: p.relative_to(WALLPAPERS_DIR).as_posix().lower())


def clean_stale_previews(expected_previews: set[Path]) -> int:
    """Delete preview files that no longer correspond to a wallpaper."""
    removed = 0
    if not PREVIEWS_DIR.exists():
        return removed
    for path in sorted(PREVIEWS_DIR.rglob("*"), reverse=True):
        if path.is_file():
            if path.name == ".gitkeep":
                continue
            if path.resolve() not in expected_previews:
                path.unlink()
                removed += 1
        elif path.is_dir():
            try:
                path.rmdir()
            except OSError:
                pass
    return removed


def render_readme_gallery(entries: list[dict]) -> str:
    """Build Markdown/HTML gallery block for README.md."""
    if not entries:
        return (
            "_No wallpapers added yet. Drop your images into `wallpapers/` "
            "(or subfolders like `wallpapers/minimal/`) and push to generate fast previews automatically!_"
        )

    lines = [
        f"**{len(entries)} wallpaper{'s' if len(entries) != 1 else ''}** — "
        "click any preview to open or download the full-resolution image.\n",
        "<table>",
    ]
    for i in range(0, len(entries), GALLERY_COLUMNS):
        row = entries[i : i + GALLERY_COLUMNS]
        lines.append("  <tr>")
        for item in row:
            name_esc = html.escape(item["name"])
            cat_esc = html.escape(item["category"])
            dims = (
                f"{item['width']}×{item['height']}"
                if item["width"] and item["height"]
                else "Original"
            )
            wp_url = url_path(Path(item["path"]))
            pv_url = url_path(Path(item["preview"]))
            lines.append(
                "    <td align=\"center\" valign=\"top\" width=\"33%\">\n"
                f"      <a href=\"{wp_url}\">\n"
                f"        <img src=\"{pv_url}\" alt=\"{name_esc}\" width=\"260\" loading=\"lazy\" />\n"
                "      </a><br />\n"
                f"      <strong>{name_esc}</strong><br />\n"
                f"      <sub>{cat_esc} • {dims} • {item['size_human']}</sub><br />\n"
                f"      <a href=\"{wp_url}\">Full Res ({html.escape(item['format'])})</a>\n"
                "    </td>"
            )
        for _ in range(GALLERY_COLUMNS - len(row)):
            lines.append("    <td width=\"33%\"></td>")
        lines.append("  </tr>")
    lines.append("</table>")
    return "\n".join(lines)


def update_readme(gallery_block: str) -> None:
    """Replace the gallery section inside README.md."""
    if not README_FILE.exists():
        return
    content = README_FILE.read_text(encoding="utf-8")
    if GALLERY_START not in content or GALLERY_END not in content:
        return
    before, rest = content.split(GALLERY_START, 1)
    _, after = rest.split(GALLERY_END, 1)
    updated = f"{before}{GALLERY_START}\n{gallery_block}\n{GALLERY_END}{after}"
    README_FILE.write_text(updated, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate fast wallpaper previews.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate all previews even if already up to date.",
    )
    args = parser.parse_args()

    WALLPAPERS_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)

    wallpapers = iter_wallpapers()
    entries: list[dict] = []
    expected_previews: set[Path] = set()

    for src in wallpapers:
        rel = src.relative_to(WALLPAPERS_DIR)
        preview_rel = rel.with_suffix(".webp")
        dst = PREVIEWS_DIR / preview_rel
        expected_previews.add(dst.resolve())

        width, height = generate_preview(src, dst, force=args.force)
        size_bytes = src.stat().st_size
        category = rel.parts[0] if len(rel.parts) > 1 else "General"
        display_name = rel.stem.replace("-", " ").replace("_", " ").strip() or rel.stem

        entries.append(
            {
                "name": display_name,
                "filename": rel.name,
                "category": category,
                "path": (Path("wallpapers") / rel).as_posix(),
                "preview": (Path("previews") / preview_rel).as_posix(),
                "width": width,
                "height": height,
                "size_bytes": size_bytes,
                "size_human": format_size(size_bytes),
                "preview_bytes": dst.stat().st_size if dst.exists() else 0,
                "format": src.suffix.lstrip(".").upper(),
            }
        )

    removed = clean_stale_previews(expected_previews)
    categories = sorted({item["category"] for item in entries}, key=str.lower)

    payload = {
        "title": "BB Wallpaper Shop",
        "count": len(entries),
        "categories": categories,
        "wallpapers": entries,
    }
    DATA_FILE.write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )

    gallery_block = render_readme_gallery(entries)
    update_readme(gallery_block)

    print(
        f"Processed {len(entries)} wallpaper(s), removed {removed} stale preview(s)."
    )


if __name__ == "__main__":
    main()
