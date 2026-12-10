"""Download raw Wikimedia Commons photos (CC0/PD/CC BY, landscape, exterior) for the cars in CARS and zip them.
Output: raw-zips/raw-photos-<date>.zip  (folders inside: <slug>/<slug>_rawN.jpg + credits.txt)"""
import json, re, os, time, zipfile, datetime, urllib.request, urllib.parse
UA = {"User-Agent": "ChilakReelsBot/1.0 (mohamad.pgh@gmail.com)"}
CARS = json.loads(os.environ.get("CARS_JSON") or "{}") or {
    "toyota-rav4": ["Toyota RAV4 XA50", "rav4"], "toyota-corolla-cross": ["Toyota Corolla Cross", "corolla cross"],
    "toyota-camry": ["Toyota Camry XV70", "camry"], "toyota-land-cruiser-prado": ["Toyota Land Cruiser Prado 250", "land cruiser"],
    "toyota-highlander": ["Toyota Highlander XU70", "highlander"], "toyota-yaris-cross": ["Toyota Yaris Cross", "yaris cross"],
    "hyundai-tucson": ["Hyundai Tucson NX4", "tucson"], "kia-sportage": ["Kia Sportage NQ5", "sportage"],
    "lexus-nx": ["Lexus NX AZ20", "lexus nx"], "volvo-fh-truck": ["Volvo FH tractor unit", "volvo fh"]}
PER = int(os.environ.get("PER_CAR", "3"))
BAD = ("interior", "engine", "dashboard", "badge", "logo", "emblem", "wheel", "seat", "toy", "model car", "diecast", "lego", "crash", "police", "taxi", "trunk", "detail")
def get(u, tries=4):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read()
        except Exception as e:
            if k == tries - 1: raise
            time.sleep(10 * (k + 1))
day = datetime.datetime.now().strftime("%Y-%m-%d_%H%M"); os.makedirs("raw-zips", exist_ok=True)
zp = f"raw-zips/raw-photos-{day}.zip"; n_all = 0
with zipfile.ZipFile(zp, "w", zipfile.ZIP_STORED) as z:
    for slug, (q, must) in CARS.items():
        api = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search",
              "gsrnamespace": 6, "gsrlimit": 50, "gsrsearch": q + " filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 2000})
        try: pages = json.loads(get(api))["query"]["pages"].values()
        except Exception as e: print(slug, "search failed", e); continue
        n, cred = 0, []
        for p in sorted(pages, key=lambda p: p.get("index", 99)):
            t = p["title"].lower().replace("_", " "); ii = (p.get("imageinfo") or [{}])[0]; md = ii.get("extmetadata", {})
            lic = md.get("LicenseShortName", {}).get("value", "")
            if must not in t or any(re.search(rf"\b{b}\b", t) for b in BAD): continue
            if ii.get("width", 0) < 1600 or ii["width"] < ii["height"] * 1.2: continue
            if not re.search(r"CC0|Public domain|CC BY(?!-NC)", lic, re.I): continue
            try: data = get(ii.get("thumburl") or ii["url"])
            except Exception as e: print("dl failed", e); continue
            n += 1; z.writestr(f"{slug}/{slug}_raw{n}.jpg", data)
            artist = re.sub("<[^>]+>", "", md.get("Artist", {}).get("value", "")).strip()[:80]
            cred.append(f"{slug}_raw{n}.jpg — {p['title']} — {artist} ({lic})"); time.sleep(1)
            if n >= PER: break
        if cred: z.writestr(f"{slug}/credits.txt", "\n".join(cred))
        print(slug, n); n_all += n; time.sleep(2)
print("zip:", zp, "photos:", n_all)
