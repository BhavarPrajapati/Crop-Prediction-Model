"""Generate simple sample JPEG images for a few crops.

Creates static/images/{rice,maize,chickpea,kidneybeans}.jpg with plain colored backgrounds
and the crop name centered. Requires Pillow.
"""
from PIL import Image, ImageDraw, ImageFont
import os

OUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'static', 'images')
os.makedirs(OUT_DIR, exist_ok=True)

samples = [
    ('rice', (248,245,230), (43,107,47)),
    ('maize', (255,249,236), (176,111,0)),
    ('chickpea', (255,248,242), (122,75,28)),
    ('kidneybeans', (255,245,245), (139,0,0)),
]

W, H = 900, 600
for name, bg, fg in samples:
    img = Image.new('RGB', (W, H), color=bg)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype('DejaVuSans-Bold.ttf', 80)
    except Exception:
        font = ImageFont.load_default()
    text = name.replace('_', ' ').title()
    try:
        bbox = draw.textbbox((0, 0), text, font=font)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
    except Exception:
        try:
            w, h = font.getsize(text)
        except Exception:
            w, h = (len(text) * 10, 20)
    draw.text(((W-w)/2, (H-h)/2), text, fill=fg, font=font)
    out_path = os.path.join(OUT_DIR, f"{name}.jpg")
    img.save(out_path, quality=85)
    print('Saved', out_path)
