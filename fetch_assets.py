"""Download character pose images (URLs separated by |), remove background, save to assets/char/NN.png."""
import os, io, urllib.request
from PIL import Image
from rembg import remove, new_session
os.makedirs("assets/char", exist_ok=True)
ses = new_session("isnet-general-use")
for i, u in enumerate([x.strip() for x in os.environ["URLS"].split("|") if x.strip()]):
  im = Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())).convert("RGB")
  cut = remove(im, session=ses).convert("RGBA")
  cut = cut.crop(cut.getbbox())
  cut.save(f"assets/char/{i:02d}.png"); print("saved", i, cut.size)
  
