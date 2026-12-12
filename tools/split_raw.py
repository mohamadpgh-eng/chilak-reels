"""Resize the newest raw-zips/raw-photos-*.zip (JPG max 1800px, q85) and repack it per car folder into
raw-zips/raw-photos-<date>-partN.zip, each < 6.3 MB (Drive upload limit in Apps Script/connector).
The original big zip is removed. Apps Script (gazette bot project: weeklyRawPhotos) uploads the parts to Drive."""
import glob, io, os, zipfile
from PIL import Image

LIMIT = int(6.3 * 1024 * 1024)
src = sorted(f for f in glob.glob("raw-zips/raw-photos-*.zip") if "-part" not in f)
if not src:
    raise SystemExit("no raw zip")
src = max(src, key=os.path.getmtime)
day = os.path.basename(src)[len("raw-photos-"):-4].split("_")[0]

cars = {}
with zipfile.ZipFile(src) as z:
    for n in z.namelist():
        if n.endswith("/"):
            continue
        data = z.read(n)
        if n.lower().endswith((".jpg", ".jpeg", ".png")):
            im = Image.open(io.BytesIO(data)).convert("RGB")
            im.thumbnail((1800, 1800))
            b = io.BytesIO(); im.save(b, "JPEG", quality=85); data = b.getvalue()
            n = os.path.splitext(n)[0] + ".jpg"
        cars.setdefault(n.split("/")[0], []).append((n, data))

parts, cur, size = [], [], 0
for slug, files in cars.items():
    s = sum(len(d) for _, d in files) + 2048
    if cur and size + s > LIMIT:
        parts.append(cur); cur, size = [], 0
    cur += files; size += s
if cur:
    parts.append(cur)

for i, files in enumerate(parts, 1):
    out = f"raw-zips/raw-photos-{day}-part{i}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
        for n, d in files:
            z.writestr(n, d)
    print(out, os.path.getsize(out))
os.remove(src)
