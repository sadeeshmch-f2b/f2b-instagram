import unittest
from datetime import date
from unittest.mock import patch

import content as c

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
            self.assertNotEqual(self.pick("video", [{**VIDEO, **change}]).topic, "video")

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


if __name__ == "__main__":
    unittest.main()
