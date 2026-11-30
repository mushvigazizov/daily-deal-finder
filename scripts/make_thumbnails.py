#!/usr/bin/env python3
"""Kiçik (thumbnail) məhsul şəkilləri yaradır: assets/products/thumbs/<id>.webp

Niyə: Kart şəkilləri saytda ~480 px enində göstərilir, amma orijinal şəkillər
1024x1536 və 2 MB-a qədərdir. Thumbnail yükləmə sürətini kəskin azaldır.

Qaydalar:
- Orijinal fayllara TOXUNMUR (Pinterest axını və pin şəkilləri dəyişməz qalır).
- Yalnız çatışmayan və ya köhnəlmiş thumbnail-lər yaradılır (təkrar işlətmək təhlükəsizdir).
- Thumbnail yoxdursa, sayt avtomatik orijinal şəkilə qayıdır.

İstifadə:  python3 scripts/make_thumbnails.py
"""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets" / "products"
DST = SRC / "thumbs"
MAX_WIDTH = 480
QUALITY = 78


def main():
    DST.mkdir(parents=True, exist_ok=True)
    made = skipped = 0
    for src in sorted(SRC.glob("*.webp")):
        out = DST / src.name
        if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
            skipped += 1
            continue
        with Image.open(src) as im:
            im = im.convert("RGBA") if im.mode in ("P", "LA") else im
            if im.width > MAX_WIDTH:
                height = round(im.height * MAX_WIDTH / im.width)
                im = im.resize((MAX_WIDTH, height), Image.LANCZOS)
            im.save(out, "WEBP", quality=QUALITY, method=6)
        made += 1
    print(f"thumbnails: yaradıldı={made}, keçildi={skipped}")


if __name__ == "__main__":
    main()
