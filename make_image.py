"""Draws a post: 1080 × 1350 JPEG, made by headless Chrome (it shapes Tamil text properly)."""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import urllib.request
from html import escape
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops, ImageOps

from content import HERE, Post
from hide_phone import hide

W, H = 1080, 1350
WHO = "விவசாயிகள் • வாங்குபவர்கள் • வணிகர்கள் அனைவருக்கும்"
MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = f"""
@font-face {{ font-family: 'NotoTamil'; src: url('{(HERE / "fonts/NotoSansTamil-VF.ttf").as_uri()}'); font-weight: 100 900; }}
@font-face {{ font-family: 'Roboto'; src: url('{(HERE / "fonts/RobotoFlex-Regular.ttf").as_uri()}'); font-weight: 100 1000; }}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ width: {W}px; height: {H}px; position: relative; overflow: hidden; color: #17351d; background: #FBF8EE;
       font-family: 'Roboto', 'NotoTamil', sans-serif; -webkit-font-smoothing: antialiased; }}
.photo {{ position: absolute; left: 0; top: 0; width: {W}px; height: 640px; object-fit: cover; }}
.label {{ position: absolute; left: 56px; top: 640px; transform: translateY(-50%); background: #F5B70A; color: #2b2100; font-size: 38px;
         font-weight: 800; padding: 12px 34px 16px; border-radius: 16px; }}
.text {{ position: absolute; left: 56px; right: 56px; top: 692px; height: 440px; display: flex; flex-direction: column; justify-content: center; gap: 18px; }}
.title {{ font-weight: 900; line-height: 1.28; color: #14491f; }}
.price {{ font-size: 62px; font-weight: 900; color: #B3370B; line-height: 1.1; }}
.place {{ font-size: 40px; font-weight: 700; color: #3c5a42; }}
.body {{ font-size: 33px; font-weight: 500; line-height: 1.5; color: #29422e; }}
.body b {{ color: #B3370B; font-weight: 800; }}
.foot {{ position: absolute; left: 0; right: 0; bottom: 0; height: 150px; background: #1C5A2A; color: #fff; display: flex; align-items: center;
        padding: 0 56px; gap: 22px; font-size: 36px; font-weight: 800; }}
.who {{ position: absolute; left: 0; right: 0; bottom: 150px; height: 58px; background: #DDF0C8; color: #14491f; font-size: 29px; font-weight: 800;
       display: flex; align-items: center; justify-content: center; white-space: nowrap; }}
.foot img {{ width: 110px; border-radius: 24px; }}
.foot small {{ display: block; font-size: 27px; font-weight: 600; color: #D9EFC9; }}
.foot i {{ margin-left: auto; font-style: normal; font-size: 30px; line-height: 1.3; font-weight: 800; color: #2b2100; background: #F5B70A;
          padding: 12px 26px 14px; border-radius: 18px; text-align: center; }}
.logo {{ position: absolute; right: 40px; top: 40px; width: 150px; border-radius: 34px; border: 5px solid #fff; box-shadow: 0 6px 24px rgba(0,0,0,.35); }}
.plain {{ background: #1C5A2A; }}
.plain .label {{ top: 150px; }}
.plain .text {{ top: 220px; height: 890px; gap: 40px; }}
.plain .title {{ color: #fff; }}
.plain .body, .plain .place {{ color: #D9EFC9; font-size: 40px; }}
.plain .body b {{ color: #FFD54F; }}
.plain .foot {{ background: #123F1C; }}
.feature .photo {{ height: auto; }}
"""


def fetch(src: str, folder: Path) -> Path:
    """The photo, turned upright and saved as a file. Raises if it can't be read."""
    if src.startswith("http"):
        with urllib.request.urlopen(urllib.request.Request(src, headers={"User-Agent": "f2b-instagram"}), timeout=60) as r:
            data = r.read()
    else:
        data = Path(src).read_bytes()
    out = folder / "photo.jpg"
    ImageOps.exif_transpose(Image.open(BytesIO(data))).convert("RGB").save(out, quality=94)
    return out


def short(text: str, limit: int = 120) -> str:
    """Whole clauses only, so the letters stay readable on a phone; the caption has the full text."""
    if len(text) <= limit:
        return text
    kept = ""
    for part in re.findall(r"[^.;]+[.;]?", text):
        if kept and len(kept + part) > limit:
            break
        kept += part
    return kept.strip().rstrip(";")


def html(p: Post, photo: Path | None) -> str:
    icon = (HERE / "icon.png").as_uri()  # the app's icon on Google Play
    foot = (f'<div class="who">{WHO}</div><div class="foot"><img src="{icon}"><div>F2B Connect<small>@f2bconnect</small></div>'
            '<i>Google Play-யில் இலவசமாகப்<br>பதிவிறக்குங்கள்</i></div>')
    head = f'<!doctype html><html lang="ta"><head><meta charset="utf-8"><style>{CSS}</style></head>'
    pic = f'<img class="photo" src="{photo.as_uri()}">' if photo else ""
    if p.topic == "feature":  # the app-store picture already has its own heading
        return f'{head}<body class="feature">{pic}{foot}</body></html>'
    n = len(p.title)
    size = (66 if n < 28 else 56 if n < 50 else 46 if n < 90 else 40) + (0 if photo else 22)
    if p.topic in ("crop", "cattle"):
        size = min(size, 50)
    rows = []
    for line in p.body:
        name, sep, rest = line.partition(": ")
        rows.append(f"<b>{escape(name)}:</b> {escape(short(rest))}" if sep else escape(line))
    return f"""{head}<body class="{'' if photo else 'plain'}">{pic}<img class="logo" src="{icon}"><div class="label">{escape(p.label)}</div>
<div class="text"><div class="title" style="font-size:{size}px">{escape(p.title)}</div>
{f'<div class="price">{escape(p.price)}</div>' if p.price else ''}{f'<div class="place">{escape(p.place)}</div>' if p.place else ''}
<div class="body">{'<br>'.join(rows)}</div></div>{foot}
<script>
// Long texts: make the letters smaller until everything fits.
document.fonts.ready.then(() => {{
  const t = document.querySelector('.text'), b = document.querySelector('.body');
  for (let s = parseFloat(getComputedStyle(b).fontSize); t.scrollHeight > t.clientHeight && s > 22; s--) b.style.fontSize = s + 'px';
}});
</script></body></html>"""


def chrome() -> str:
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if shutil.which(name):
            return name
    return MAC_CHROME


def draw(page: Path, folder: Path) -> Image.Image:
    png = folder / "post.png"
    png.unlink(missing_ok=True)
    subprocess.run([
        chrome(), "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars", "--force-device-scale-factor=1",
        f"--user-data-dir={folder / 'chrome'}", "--allow-file-access-from-files", "--virtual-time-budget=4000",
        "--run-all-compositor-stages-before-draw", f"--window-size={W},{H}", f"--screenshot={png}", page.as_uri(),
    ], check=True, capture_output=True, timeout=120)
    im = Image.open(png).convert("RGB")
    if im.size != (W, H):
        raise RuntimeError(f"Chrome made a {im.size} picture, expected {(W, H)}")
    return im


def make(p: Post, out: Path) -> int:
    """Draws the post. Returns how many phone numbers or addresses were covered in a seller's photo."""
    out.parent.mkdir(parents=True, exist_ok=True)
    folder, covered = Path(tempfile.mkdtemp()), 0
    try:
        page = folder / "post.html"
        photo = fetch(p.image, folder) if p.image else None
        if photo and p.topic in ("product", "rental", "need"):
            im, covered = hide(Image.open(photo))
            if covered:
                im.save(photo, quality=94)
                p.price = ""  # an advert states its own packs and prices; ours could contradict it
        page.write_text(html(p, photo), encoding="utf-8")
        # Chrome sometimes leaves part of a picture unpainted: accept it only when two in a row match.
        last = draw(page, folder)
        for _ in range(5):
            im = draw(page, folder)
            if ImageChops.difference(im, last).getbbox() is None:
                break
            last = im
        else:
            raise RuntimeError("Chrome kept drawing the picture differently.")
        im.save(out, quality=92, subsampling=0)  # Instagram's API takes JPEG only
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return covered
