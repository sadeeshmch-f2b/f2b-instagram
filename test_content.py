import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

import content as c
import post

DAY = date(2026, 12, 28)
ITEM = {"id": "1a2b3c4d-0000", "status": "LIVE", "listingType": "SALE", "title": "நாட்டுத் தக்காளி call 98765 43210", "farmerName": "Secret Name",
        "description": "secret text", "price": 125000, "unit": "KG", "imageUrls": ["listings/a.jpg"], "district": "Salem", "category": "VEGETABLE"}
VIDEO = {"id": "9f9f9f9f-1", "status": "APPROVED", "sourceType": "USER", "title": "நடவு", "farmerName": "Secret Name", "videoUrl": "feed/videos/a.mp4"}
NEWS = {"id": "7e7e7e7e-1", "languageCode": "ta", "publishedAt": "2026-12-27T10:00:00Z", "source": "Dinamani (தினமணி)"}


class Content(unittest.TestCase):
    def pick(self, topic, items, used=""):
        with patch.object(c, "get", lambda path, private=False: items):
            return c.choose(DAY, used, topic)

    def test_no_name_phone_or_description(self):
        for topic, item in (("product", ITEM), ("rental", {**ITEM, "machineryName": ITEM["title"], "rentalRates": {"day": 900}}), ("need", ITEM), ("video", VIDEO)):
            text = c.caption(self.pick(topic, [item]), DAY)
            self.assertTrue(text.startswith(c.ICON[topic]))
            for secret in ("Secret", "secret", "98765", "43210"):
                self.assertNotIn(secret, text)

    def test_phone_formats(self):
        for s in ("9876543210", "+91 98765-43210", "98765 43210", "(98765) 43210", "9 8 7 6 5 4 3 2 1 0"):
            self.assertEqual(c.clean(f"ஆடு {s} உள்ளது"), "ஆடு உள்ளது")
        self.assertEqual(c.clean("தக்காளி 25 கிலோ 2026"), "தக்காளி 25 கிலோ 2026")

    def test_rupees(self):
        self.assertEqual([c.rupees(x) for x in (45, 1500, 125000, 12345678, 12.5)], ["₹45", "₹1,500", "₹1,25,000", "₹1,23,45,678", "₹12.50"])

    def test_not_repeated_and_unsuitable(self):
        self.assertIn(self.pick("product", [ITEM], "[P-1a2b3c4d]").topic, ("crop", "cattle"))
        for change in ({"status": "SOLD"}, {"imageUrls": []}, {"category": "CROP_PROTECTION"}, {"listingType": "RENTAL"}):
            self.assertNotEqual(self.pick("product", [{**ITEM, **change}]).topic, "product")
        for change in ({"platform": "FACEBOOK"}, {"sourceType": "AUTO_SYNC"}, {"status": "PENDING"}, {"durationSeconds": 900}):
            self.assertIsNone(self.pick("video", [{**VIDEO, **change}]))

    def test_news(self):
        good = ["நெல் கொள்முதல் விலை உயர்வு", "கரும்பு சாகுபடிக்கு மானியம்"]
        bad = ["விவசாயி தற்கொலை", "விவசாயிகள் போராட்டம்", "விவசாயிகளுக்கு நிதி: முதல்வர் அறிவிப்பு", "கடையில் திருட்டு", "மழை நிலவரம்", "நெல்லையில் விலை உயர்வு", "விவசாயிகளுக்கு மானியம்: அமைச்சர் பேச்சு",
               "மக்காச்சோளம் சேதம், விலை கேட்டு விவசாயிகள் வேதனை"]
        for t in good:
            self.assertEqual(self.pick("news", [{**NEWS, "title": t}]).topic, "news", t)
        for t in bad:
            self.assertNotEqual(self.pick("news", [{**NEWS, "title": t}]).topic, "news", t)
        self.assertNotEqual(self.pick("news", [{**NEWS, "title": good[0], "publishedAt": "2026-12-01T10:00:00Z"}]).topic, "news")

    def test_caption_limits(self):
        for topic in ("crop", "cattle", "feature"):
            used = ""
            for _ in range(60):
                p = c.choose(DAY, used, topic)
                text = c.caption(p, DAY)
                used += f"[{p.ref}]"
                self.assertLess(len(text), 2200)
                self.assertLessEqual(text.count("#"), 30)
                self.assertIn(c.marker(DAY), text)

    def test_tips_come_round_oldest_first(self):
        for topic in ("crop", "cattle", "feature"):
            total = len(list(c.features(DAY) if topic == "feature" else c.care(topic, DAY)))
            used, refs = "", []
            for _ in range(2 * total):
                refs.append(c.choose(DAY, used, topic).ref)
                used = f"[{refs[-1]}]" + used
            self.assertEqual(len(set(refs[:total])), total)
            self.assertEqual(refs[:total], refs[total:])

    def test_three_pictures_every_day_without_the_app(self):
        with patch.object(c, "get", lambda path, private=False: []):
            for d in range(14):  # a promotion week and a usual one
                day, used, seen = DAY + timedelta(days=d), "", []
                for slot in range(len(c.topics(day))):
                    p = c.choose(day, used, slot=slot)
                    if p:
                        seen.append(p.ref)
                        used = f"[{p.ref}]" + used
                self.assertEqual((len(seen), len(set(seen))), (3, 3))

    def test_promotion_until_3_january(self):
        rows = {"listings": [ITEM], "rental-m": [{**ITEM, "id": "22222222", "machineryName": "Tractor"}], "requirem": [{**ITEM, "id": "33333333"}]}
        with patch.object(c, "get", lambda path, private=False: rows.get(path[:8], [])):
            for day in (date(2026, 12, 24), date(2027, 1, 3)):
                self.assertEqual([c.choose(day, "", slot=s).topic for s in range(3)], ["product", "rental", "need"])
            self.assertEqual(c.choose(date(2026, 12, 24), "[N-33333333]", slot=2).topic, "product")  # no new need
            self.assertEqual(c.choose(date(2027, 1, 4), "", slot=0).topic, "crop")

    def test_due(self):
        def done(*slots):
            return [{"caption": c.marker(DAY, s)} for s in slots]
        at = lambda h: datetime(2026, 12, 28, h, 37)
        self.assertEqual(post.due([], at(0)), [])       # a late run after midnight posts nothing
        self.assertEqual(post.due([], at(7)), [0])
        self.assertEqual(post.due(done(0), at(8)), [])
        self.assertEqual(post.due(done(0), at(12)), [1])
        self.assertEqual(post.due(done(0), at(18)), [1, 2])  # midday was missed: caught up
        self.assertEqual(post.due(done(0, 1, 2), at(20)), [])
        self.assertEqual(post.due([], datetime(2027, 1, 2, 20, 0)), [0, 1, 2, 3])  # Saturday has a Reel too

    def test_app_is_named_in_every_caption(self):
        text = c.caption(c.choose(DAY, "", "crop"), DAY)
        for word in ("Google Play", "விவசாயிகள்", "வாங்குபவர்கள்", "வணிகர்கள்"):
            self.assertIn(word, text)


if __name__ == "__main__":
    unittest.main()
