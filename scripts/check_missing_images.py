
"""Check which JPEG crop images are missing from static/images.

Lists expected files (the ones referenced in the UI) and reports missing entries.
"""
import os

ROOT = os.path.join(os.path.dirname(__file__), '..')
IMG_DIR = os.path.join(ROOT, 'static', 'images')

expected = [
    'rice','maize','chickpea','kidneybeans','mungbean','mothbeans',
    'lentil','blackgram','cotton','grapes','watermelon','mango',
    'banana','orange','coffee'
]

missing = []
for name in expected:
    p = os.path.join(IMG_DIR, f"{name}.jpg")
    if not os.path.isfile(p):
        missing.append(f"{name}.jpg")

if missing:
    print('Missing JPEG files:')
    for m in missing:
        print(' -', m)
else:
    print('All expected JPEGs are present in static/images')
