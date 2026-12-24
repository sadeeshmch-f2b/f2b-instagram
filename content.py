"""Chooses what to post on a day, and writes its caption.

Every day has three picture posts. If a picture's topic has nothing suitable
(or the app's data can't be read), it becomes a crop or cattle care tip, so there are always three.
Never shown: people's names, phone numbers, or sellers' descriptions.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = "https://api.f2bconnect.in/api"
CDN = "https://cdn.f2bconnect.in"
TOPICS = [  # Monday … Sunday: morning, midday, evening
    ["crop", "product", "news"],
    ["cattle", "rental", "feature"],
    ["crop", "product", "need"],
    ["news", "rental", "cattle"],
    ["crop", "product", "feature"],
    ["news", "need", "product"],  # a fourth entry, "video", would add a Reel at 19:00; off at the owner's request
    ["cattle", "rental", "feature"],
]
PROMOTE_UNTIL = date(2027, 1, 3)  # up to this day the pictures are listings, to show what the app is for
PROMOTE = ["product", "rental", "need"]
FROM_HOUR = [7, 12, 17, 19]  # the hour (IST) from which each post of the day is due
KINDS = json.loads((HERE / "data/kinds.json").read_text(encoding="utf-8"))  # from the app's translations
CENTRE = "lat=10.79&lng=78.70"  # Tiruchirappalli; lists are sorted newest first anyway

UNITS = {"KG": "கிலோ", "QUINTAL": "குவிண்டால்", "TON": "டன்", "PIECE": "பீஸ்", "DOZEN": "டஜன்", "LITRE": "லிட்டர்",
         "LITER": "லிட்டர்", "BAG": "பை", "BUNCH": "கட்டு", "GRAM": "கிராம்", "BOX": "பெட்டி", "CRATE": "கிரேட்", "PACK": "பாக்"}
RATES = [("day", "நாள்"), ("hour", "மணி நேரம்"), ("acre", "ஏக்கர்"), ("session", "முறை")]

FEATURES = [
    ("3_sell", "உங்கள் விளைச்சலை F2B-யில் விற்கலாம்",
     "பொருளின் படம், விலை, இடம் — சில நிமிடங்களில் பதிவு செய்யுங்கள். வாங்குபவர்கள் உங்களை நேரடியாகத் தொடர்பு கொள்வார்கள்."),
    ("8_cropcare", "20 பயிர்களுக்கான பராமரிப்பு வழிகாட்டி",
     "நோய், பூச்சி, உரம் — பருவ வாரியான குறிப்புகள் தமிழில், இலவசமாக."),
    ("7_calendar", "தினசரி வானிலைக் குறிப்பும் பஞ்சாங்கமும்",
     "இன்றைய வானிலைக்கு ஏற்ற விவசாயக் குறிப்பு, நல்ல நேரம், ராகு காலம் — ஒரே இடத்தில்."),
    ("5_pulse", "தினமும் விவசாயச் செய்திகளும் அனுபவங்களும்",
     "விவசாயிகள் பகிரும் படங்கள், வீடியோக்கள், செய்திகளை F2B-யில் பாருங்கள்."),
]

# News is picked by the headline: a farming word, plus something useful to a farmer (a subsidy, a price,
# a harvest, a training), and nothing about crime, death, protest, distress or politics. The app's news
# feed contains all of those. When in doubt it is left out; a care tip is posted instead.
NEWS_FARM = re.compile(r"விவசாயி|விவசாய|பயிர்|பயிா்|(?<!\S)நெல்(?!\S)|சாகுபடி|வேளாண்|கரும்பு|வாழை|தென்னை|பருத்தி|மஞ்சள்|காய்கறி|வெங்காய|"
                       r"தக்காளி|நிலக்கடலை|மக்காச்சோள|கால்நடை|தோட்டக்கலை|வீட்டுத் தோட்ட")
NEWS_USEFUL = re.compile(r"மானிய|விலை|விளைச்சல்|கொள்முதல்|சாகுபடிக்கு|விதை|சந்தை|விண்ணப்பி|பயிற்சி|அறுவடை|மகசூல்|தொழில்நுட்ப|ரகம்|கண்காட்சி|"
                         r"அளிப்பு|வழங்கல்|விநியோக|விற்பனை|ஏற்றுமதி|காப்பீடு|கடன்")
NEWS_NO = re.compile("|".join((
    "தற்கொலை|சடல|உயிரிழ|இறப்பு|இறந்த|மரண|பலி|கொலை|கைது|வழக்கு|போலீஸ|காவல்|திருட்டு|மோசடி|முறைகேடு|லஞ்ச|மாயம்|பறிப்பு|பாலியல்|விபத்து|மோதல்",
    "சிறை|நீதிமன்ற|தவறான முடிவு|மூளைச்சாவு|உடல் |அபராத|பறிமுதல்|கஞ்சா|போதை|மது",
    "போராட்ட|ஆர்ப்பாட்ட|ஆா்ப்பாட்ட|மறியல்|முற்றுகை|கண்டன|கண்டித்|விமர்சன|விமா்சன|குற்றச்சா|வலியுறுத்த|கோரிக்கை|மனு|புகார்|புகாா்|இழப்பீடு|ஆக்கிரமிப்பு",
    "கவலை|வேதனை|சேத|நிவாரண|வறண்ட|வறட்சி|கருகி|கருகும்|பாதிப்பு|பாதிக்க|நஷ்ட|தட்டுப்பாடு|வேண்டும்|எதிர்ப்பு|எதிா்ப்பு|ரத்து",
    "முதல்வர்|முதல்வா்|பிரதமர்|பிரதமா்|அமைச்சர்|அமைச்சா்|தலைவர்|தலைவா்|கட்சி|கம்யூ|திமுக|அதிமுக|பாஜக|பாமக|காங்கிரஸ்|தவெக|தேர்தல்|தோ்தல்",
    "எம்எல்ஏ|எம்\\.பி|ஆட்சி|ஸ்டாலின்|இபிஎஸ்|பழனிசாமி|விஜய்|மோடி|அன்புமணி|சாதி|மத |அணை|காவிரி|மேக்கேதாட்டு|பொறுப்பேற்க")))

APP_LINE = "🤝 விவசாயிகள், வாங்குபவர்கள், வணிகர்கள் — அனைவரையும் இணைக்கும் ஆப்.\n📲 F2B Connect ஆப்பை Google Play-யில் இலவசமாகப் பதிவிறக்குங்கள். லிங்க் எங்கள் பயோவில்: f2bconnect.in/app"
TAGS = "#f2bconnect #விவசாயம் #விவசாயி #farmers #tamilnadufarmers #agriculture #uzhavan"

# Left out: the photo shows strangers' faces, raw wounds, another animal, or is used by another tip too.
POOR_PHOTO = {"cow0", "buffalo0", "buffalo1", "goat1", "goat2", "sheep0", "sheep1", "sheep2", "onion0", "greengram0", "chilli2"}


@dataclass
class Post:
    topic: str
    ref: str                    # identifies the item, so that it is not posted twice
    label: str                  # small heading on the picture
    title: str
    body: list[str] = field(default_factory=list)
    price: str = ""
    place: str = ""
    image: str = ""             # address or file
    video: str = ""             # set for a Reel; no picture is drawn then
    credit: str = ""
    tags: str = ""


def clean(text: str | None, limit: int = 90) -> str:
    """A title without phone numbers, links, e-mail addresses or line breaks."""
    t = re.sub(r"https?://\S+|www\.\S+|\S+@\S+", " ", text or "")
    t = re.sub(r"[(+]*(?:\d[\s\-.()]*){8,}", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" -–|:,.")
    return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0] + "…"


def rupees(v) -> str:
    n = float(v)
    whole = str(int(n))
    head, tail = whole[:-3], whole[-3:]
    head = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head)
    return "₹" + (f"{head},{tail}" if head else tail) + (f"{n % 1:.2f}"[1:] if n % 1 else "")


def get(path: str, private: bool = False) -> list[dict]:
    headers = {"User-Agent": "f2b-instagram", "X-App-Language": "ta"}
    if private:
        key = os.environ.get("F2B_READ_KEY", "").strip()
        if not key:
            print(f"  {path.split('?')[0]}: F2B_READ_KEY is not set, skipping")
            return []
        headers["X-Social-Key"] = key
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{API}/{path}", headers=headers), timeout=40) as r:
            return json.load(r).get("data") or []
    except (OSError, ValueError) as e:
        print(f"  {path.split('?')[0]}: {e}")
        return []


def media(ref: str | None) -> str:
    return "" if not ref else ref if ref.startswith("http") else f"{CDN}/{ref.lstrip('/')}"


def place_of(x: dict) -> str:
    # The town or district only, never the exact address.
    return clean(x.get("nearestTownTa") or x.get("nearestTown") or x.get("district"), 40)


def kind_of(x: dict) -> str:
    """The app's own Tamil name for the listing's sub-category."""
    return KINDS.get(x.get("subCategory") or "", "")


def listing_title(x: dict, name: str) -> str:
    # A title that is only the category's English name ("Rice") gets the app's word, not a machine translation.
    if kind_of(x) and (x.get(name) or "").strip().upper().replace(" ", "_") == x["subCategory"]:
        return kind_of(x)
    return clean((x.get("translation") or {}).get("title") or x.get(name))


def products(day: date):
    for x in get(f"listings/nearby?{CENTRE}&sort=NEWEST&size=100", private=True):
        title = listing_title(x, "title")
        if x.get("status") != "LIVE" or x.get("listingType") not in (None, "SALE") or not x.get("imageUrls") or not title:
            continue
        # Regulated inputs need a licensed dealer; keep them off a promotion page.
        if x.get("category") in ("CROP_PROTECTION", "FERTILIZER"):
            continue
        unit = (x.get("unit") or "").upper()
        price = f"{rupees(x['price'])} / {UNITS.get(unit, unit.lower())}".rstrip(" /") if x.get("price") else ""
        yield Post("product", f"P-{x['id'][:8]}", "விற்பனைக்கு", title, ["விற்பவரிடம் நேரடியாகப் பேசுங்கள் — இடைத்தரகர் இல்லை."],
                   price, place_of(x), media(x["imageUrls"][0]), tags="#farmfresh #directfromfarm")


def rentals(day: date):
    for x in get(f"rental-machinery/nearby?{CENTRE}&sort=NEWEST&size=100", private=True):
        title = listing_title(x, "machineryName")
        if x.get("status") != "LIVE" or not x.get("imageUrls") or not title:
            continue
        rates = x.get("rentalRates") or {}
        price = next((f"{rupees(rates[k])} / {n}" for k, n in RATES if rates.get(k)), "")
        body = ["ஓட்டுநருடன் கிடைக்கும்."] if x.get("operatorAvailable") else []
        yield Post("rental", f"R-{x['id'][:8]}", "வாடகைக்கு", title, body + ["உரிமையாளரை ஆப்பில் நேரடியாகத் தொடர்பு கொள்ளுங்கள்."],
                   price, place_of(x), media(x["imageUrls"][0]), tags="#tractor #farmmachinery")


def needs(day: date):
    for x in get(f"requirement/nearby?{CENTRE}&sort=NEWEST&size=100", private=True):
        title = listing_title(x, "title")
        late = x.get("neededBy") and x["neededBy"] < day.isoformat()
        if x.get("status") != "LIVE" or not title or late:
            continue
        body = [f"வகை: {kind_of(x)}"] if kind_of(x) and kind_of(x) not in title else []
        if x.get("quantity"):
            unit = (x.get("unit") or "").upper()
            body.append(f"தேவையான அளவு: {float(x['quantity']):g} {UNITS.get(unit, unit.lower())}".strip())
        yield Post("need", f"N-{x['id'][:8]}", "வாங்க விரும்புகிறார்", title, body + ["உங்களிடம் இருக்கிறதா? F2B ஆப்பில் பதில் அனுப்புங்கள்."],
                   "", place_of(x), media((x.get("imageUrls") or [None])[0]), tags="#buyer #wanted")


def videos(day: date):
    for page in range(3):
        for x in get(f"feed?feedType=VIDEO&page={page}&size=50", private=True):
            url = media(x.get("videoUrl"))
            # Only videos uploaded in the app itself: not ones copied from Facebook or YouTube.
            own = x.get("sourceType") == "USER" and not x.get("platform") and not x.get("sourceUrl")
            title = clean(x.get("title") or x.get("description"), 120)
            if own and x.get("status") == "APPROVED" and url.startswith(CDN) and url.split("?")[0].endswith(".mp4") \
                    and 3 <= (x.get("durationSeconds") or 30) <= 180 and title:
                yield Post("video", f"V-{x['id'][:8]}", "வீடியோ", title, video=url, tags="#reels #farming")


def news(day: date):
    for page in range(3):
        for x in get(f"agri-news?language=ta&page={page}&size=50"):
            title = clean(x.get("title"), 160)
            fresh = x.get("publishedAt") and (day - date.fromisoformat(x["publishedAt"][:10])).days <= 4
            if fresh and x.get("languageCode") == "ta" and NEWS_FARM.search(title) \
                    and NEWS_USEFUL.search(title) and not NEWS_NO.search(title):
                # The paper's photo is theirs, so the picture has only the headline and the source.
                source = re.sub(r"\s*\(.*?\)|\s*-\s*Agriculture", "", x.get("source") or "").strip()
                yield Post("news", f"S-{x['id'][:8]}", "விவசாயச் செய்தி", title, [f"செய்தி: {source}"], tags="#agrinews #விவசாயசெய்திகள்")


def care(kind: str, day: date):
    tips = json.loads((HERE / "data/care.json").read_text(encoding="utf-8"))[kind]
    # The first tip of every crop or animal, then the second of each, …: neighbours differ.
    for t in sorted(tips, key=lambda t: t["n"]):
        if f"{t['key']}{t['n']}" in POOR_PHOTO:
            continue
        body = [f"அறிகுறி: {t['symptoms']}", f"{'இயற்கை முறை' if kind == 'crop' else 'முதலுதவி'}: {t['help']}"]
        if kind == "cattle":
            body.append("உடனே கால்நடை மருத்துவரை அணுகவும்." + (" இது மனிதர்களுக்கும் பரவலாம்." if t["spreads"] else ""))
        yield Post(kind, f"{'C' if kind == 'crop' else 'A'}-{t['key']}{t['n']}",
                   "பயிர் பராமரிப்பு" if kind == "crop" else "கால்நடை பராமரிப்பு", f"{t['who']}: {t['name']}", body,
                   image=t["photo"], credit=f"Photo: {t['credit']} (Wikimedia Commons), cropped",
                   tags="#cropcare #பயிர்பாதுகாப்பு" if kind == "crop" else "#livestock #கால்நடை")


def features(day: date):
    for name, title, text in FEATURES:
        yield Post("feature", f"F-{name}", "F2B Connect ஆப்", title, [text], image=str(HERE / "features" / f"{name}.jpg"), tags="#agriapp #playstore")


def topics(day: date) -> list[str]:
    usual = TOPICS[day.weekday()]
    return PROMOTE + usual[3:] if day <= PROMOTE_UNTIL else usual


def choose(day: date, used: str = "", topic: str | None = None, slot: int = 0) -> Post | None:
    """The day's post number `slot` (from 0). `used` is the text of recent captions, newest first.

    Listings, news and videos are posted once. Tips and app features come round again, the one posted
    longest ago first. None only if it is a video's turn and there is no new one.
    """
    makers = {"product": products, "rental": rentals, "need": needs, "video": videos, "news": news, "feature": features,
              "crop": lambda d: care("crop", d), "cattle": lambda d: care("cattle", d)}
    first = topic or topics(day)[slot]
    fallback = "cattle" if (day.toordinal() + slot) % 3 == 0 else "crop"
    order = [first] if first == "video" else [first, fallback]
    if not topic and first in PROMOTE and day <= PROMOTE_UNTIL:
        order = [first, "product", "rental", fallback]
    for name in order:
        items = makers[name](day)
        if name in ("crop", "cattle", "feature"):
            items = list(items)
            new = [p for p in items if f"[{p.ref}]" not in used]
            return new[0] if new else max(items, key=lambda p: used.index(f"[{p.ref}]"))
        for p in items:
            if f"[{p.ref}]" not in used:
                return p
        print(f"  nothing new for {name}")
    return None


def marker(day: date, slot: int = 0) -> str:
    """Written in each caption; this is how each of the day's posts is recognised later."""
    return f"F2B {day:%d.%m.%Y}-{slot + 1}"


ICON = {"product": "🧺", "rental": "🚜", "need": "📝", "video": "🎬", "news": "📰", "crop": "🌱", "cattle": "🐄", "feature": "📱"}


def caption(p: Post, day: date, slot: int = 0) -> str:
    lines = [f"{ICON[p.topic]} {p.label}: {p.title}", ""]
    if p.price:
        lines.append(f"💰 {p.price}")
    if p.place:
        lines.append(f"📍 {p.place}")
    lines += p.body
    if p.topic in ("crop", "cattle"):
        lines.append("முழு விவரம் F2B ஆப்பில், \"மேலும்\" பகுதியில். (TNAU / ICAR தகவல்களின் அடிப்படையில்)" if p.topic == "crop"
                     else "முழு விவரம் F2B ஆப்பில், \"மேலும்\" பகுதியில்.")
    lines += ["", APP_LINE, "", f"{TAGS} {p.tags}".strip()]
    if p.credit:
        lines += ["", p.credit]
    lines += ["", f"{marker(day, slot)} [{p.ref}]"]
    return "\n".join(lines)
