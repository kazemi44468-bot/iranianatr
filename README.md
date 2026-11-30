# Iranian Atr — Image Archive

This repository is the source archive for the future Iranian Atr fragrance website.

## Image collection
- `assets/images/`: curated fragrance, perfume bottle, ingredient, attar and botanical photography.
- `scripts/download_images.py`: repeatable downloader with image validation.
- `.github/workflows/collect-images.yml`: downloads the collection automatically after the collector is added or manually through GitHub Actions.

Run locally:
```bash
python scripts/download_images.py
```

Image source URLs are recorded in `assets/images/README.md`. This is a visual research archive; before commercial publication, verify the rights and permitted uses of each source image.
