# BB Wallpaper Shop

Personal wallpaper collection with automatic, fast-loading WebP previews.

> **Live Web Gallery:** Once GitHub Pages is enabled, browse at `https://ayub580.github.io/bb-wallpaper-shop/`

## How to Add Wallpapers

### Option 1: Upload directly on GitHub (easiest)
1. Open the [`wallpapers/`](wallpapers/) folder on GitHub (or create a subfolder like `wallpapers/minimal/` or `wallpapers/anime/` to organize by category).
2. Click **Add file -> Upload files**, drop your wallpapers, and commit to `main`.
3. GitHub Actions automatically generates lightweight previews in `previews/` and updates this gallery!

### Option 2: Push from your computer
1. Copy your images into `wallpapers/` (or a category subfolder like `wallpapers/nature/`).
2. Optional: run `./update.sh` locally to preview the generated thumbnails right away (otherwise GitHub Actions will do it for you on push).
3. Commit and push:
   ```bash
   git add wallpapers
   git commit -m "Add new wallpapers"
   git push
   ```

---

## Gallery

<!-- WALLPAPER_GALLERY_START -->
_No wallpapers added yet. Drop your images into `wallpapers/` (or subfolders like `wallpapers/minimal/`) and push to generate fast previews automatically!_
<!-- WALLPAPER_GALLERY_END -->
