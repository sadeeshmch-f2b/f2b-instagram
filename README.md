# Daily Instagram posts for @f2bconnect

A GitHub Actions job (`.github/workflows/instagram.yml`) makes three picture posts every day, and a Reel on Saturday. Up to 3 January 2027 (`PROMOTE_UNTIL`) the
pictures are a product, a rental and a buyer's need every day; after that:

| from (IST) | Mon | Tue | Wed | Thu | Fri | Sat | Sun |
|---|---|---|---|---|---|---|---|
| 7:00 | crop care | cattle care | crop care | news | crop care | news | cattle care |
| 12:00 | product | rental | product | rental | product | buyer's need | rental |
| 17:00 | news | app feature | buyer's need | cattle care | app feature | product | app feature |
| 19:00 | | | | | | video (Reel) | |

If a picture's topic has nothing suitable, a crop or cattle care tip is posted instead. A listing, news
item or video is not repeated while it is among the latest 100 posts; tips and app features come round
again, the one posted longest ago first. A post that was missed is made later the same day.

- `content.py`: topics, news word filter, captions. People's names and phone numbers are never used.
- `make_image.py`: the picture
- `post.py`: Meta's API. `python3 post.py samples 2026-12-28 7` makes a week of samples in `out/`.
- `data/care.json`: tips exported from the app's Crop Care and Cattle Care

## Settings (repository → Settings → Secrets and variables → Actions)

- Secret `INSTAGRAM_TOKEN`: the access token from Meta's page for the app "F2B Connect Poster".
- Secret `F2B_READ_KEY`: lets the job read listings and videos. Without it those posts are care tips.
- Variable `INSTAGRAM_LIVE`: `yes` turns the daily post on; anything else turns it off.

Never put a token in a file here.

By hand: Actions → instagram → **Run workflow**. `check` posts nothing; `post` posts the next
one that is due today, if any. If a run fails, GitHub emails the repository's owner.

Fonts: Noto Sans Tamil and Roboto Flex, SIL Open Font License 1.1 (https://openfontlicense.org).
Care photos: Wikimedia Commons; author and licence are in `data/care.json` and in each caption.

## Phone numbers in sellers' pictures

`hide_phone.py` reads each listing photo with Tesseract and paints over phone numbers and e-mail addresses.
A listing whose photo has none is used first; a covered advert only if there is no other among the next few,
and then without our price line. A photo that can't be covered fully is skipped.
