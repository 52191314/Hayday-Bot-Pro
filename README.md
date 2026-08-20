# Hay Day Visual Bot & Asset Patching Engine

Visual automation, OCR template matching, and client-side asset modding toolkit for Hay Day.

---

## Architecture & Directory Structure

```text
hayday-visual-bot/
├── assets/
│   ├── templates/     # UI & item template images (shop, sickle, crops, animals, hud)
│   ├── tessdata/      # Custom Tesseract OCR models & configs (farm, sayi, numbers)
│   └── icons/         # Icon assets
├── asset_patcher/     # Script pipeline to patch/render FLA assets & textures
│   ├── black_tag_assets.py
│   ├── extract_fla_cow_assets.py
│   ├── generate_asset_tag_config.py
│   ├── make_all_animals_invisible_injection.py
│   ├── make_black_tags_and_invisible_trees.py
│   ├── make_cow_animals_and_feed_injection.py
│   ├── make_cow_fla_injection.py
│   ├── render_black_tag_assets.py
│   └── replace_grass.py
├── emulator/          # MEmu & Android root injection / LSPosed hooks
│   ├── lsposed_hayday_promon_aes/
│   └── magisk_memu_boot/
└── apk/               # Clean & split Hay Day APK packages
```

---

## Features
- **Visual Automation**: Template matching for roadside shop, harvesting sickles, crop detection, and HUD elements.
- **OCR Engine**: Tesseract models calibrated for in-game fonts, counts, and digits.
- **Asset Patcher**: Replaces textures with high-contrast tags (e.g. black tags, simplified trees/grass, invisible entities) to streamline visual processing.
